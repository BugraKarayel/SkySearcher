"""Bir sinyali, aramada kullanılmayan ölçümlerde sınar.

    python -m skysearcher.recheck --tic 259902632
    python -m skysearcher.recheck --tic 32032816 --data data/new --input results/new_vetted.csv   # ikinci taramadan

Arama 81. sektöre kadar tam kare görüntüleri de kullanır, sonrasında yalnızca 2 dakikalık ölçümleri. Daha yeni
görüntülerin eğrilerini MIT'nin QLP boru hattı çıkarıp arşive koyar. Sinyal gerçekse geçiş, önceden hesaplanan
anda o ölçümlerde de görünmelidir. Ortak sektörlerde iki ölçüm yan yana yazılır: QLP orada da geçişi göremiyorsa
yeni sektördeki yokluğu zayıf kanıttır. İlk 26 sektörün görüntüleri yarım saatte birdir: kısa bir geçiş onlarda olduğundan biraz sığ görünür.

Yeni ölçümlerin kendi gürültüsü de çukur yapabilir. Bu yüzden aynı ölçümler, aynı periyotla ama rastgele başlangıç anlarıyla da katlanır:
sinyal gerçekse rastgele anların çok azı gerçek an kadar belirgin bir çukur verir.
"""
import argparse
import io
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from .catalog import get
from .cases import DATA, load_raw
from .lightcurve import EXPOSURE_DAYS, LightCurve, clean, split_segments

QLP = "https://archive.stsci.edu/hlsps/qlp"
LAST_SECTOR = 110


def read_qlp(tic, sector):
    """Bir sektörün 10 dakikalık, temizlenmiş QLP eğrisi. O sektörde veri yoksa None."""
    from astropy.io import fits

    name = f"{tic:016d}"
    folder = "/".join(name[i : i + 4] for i in range(0, 16, 4))
    for version in ("v01", "v02"):  # bazı sektörler yeniden işlendi, onların yalnızca ikinci sürümü duruyor
        try:
            content = get(f"{QLP}/s{sector:04d}/{folder}/hlsp_qlp_tess_ffi_s{sector:04d}-{name}_tess_{version}_llc.fits")
            break
        except requests.HTTPError as error:
            if error.response.status_code != 404:
                raise
    else:
        return None
    with fits.open(io.BytesIO(content)) as hdu:
        data = hdu[1].data
        time, flux = (np.asarray(data[n], float) for n in ("TIME", "SAP_FLUX"))
        good = (np.asarray(data["QUALITY"]) == 0) & np.isfinite(time) & np.isfinite(flux)
    if good.sum() < 300:
        return None
    _, at = np.unique((time[good] / EXPOSURE_DAYS).astype(int), return_inverse=True)
    count = np.bincount(at)
    time, flux = np.bincount(at, time[good]) / count, np.bincount(at, flux[good]) / count
    return clean(LightCurve(time, flux / np.median(flux), split_segments(time, np.zeros(len(time)))))


def cadence(lc):
    """Ölçüm aralığı, 10 dakikanın katı olarak. 27. sektörden önceki tam kare görüntüler yarım saatte bir alındı, onlarda 3."""
    return max(1, round(np.median(np.diff(lc.time)) / EXPOSURE_DAYS))


def depth_at(lc, center, hours):
    """Verilen andaki tek geçişin derinliği ve hatası (ppm). Ölçümün yarısı yoksa None."""
    step = cadence(lc)
    inside = np.abs(lc.time - center) <= hours / 48 + step * EXPOSURE_DAYS / 2
    if step * inside.sum() < 0.5 * hours / 24 / EXPOSURE_DAYS:
        return None
    weight = 1 / lc.error[inside] ** 2
    return 1e6 * np.average(1 - lc.flux[inside], weights=weight), 1e6 / np.sqrt(weight.sum())


def folded_depth(time, flux, error, step, period, t0, hours):
    """Bütün geçişlerin ortak derinliği, hatası (ppm) ve ölçülen geçiş sayısı. Bir geçişin yarısı kadar ölçüm yoksa None."""
    inside = np.abs((time - t0 + period / 2) % period - period / 2) <= hours / 48 + step * EXPOSURE_DAYS / 2
    if step[inside].sum() < 0.5 * hours / 24 / EXPOSURE_DAYS:
        return None
    weight = 1 / error[inside] ** 2
    count = len(np.unique(np.round((time[inside] - t0) / period)))
    return 1e6 * np.average(1 - flux[inside], weights=weight), 1e6 / np.sqrt(weight.sum()), count


def unseen(used, curves):
    """QLP eğrilerinin, aramada kullanılan ölçümlerden 6 saatten uzak bölümü: (an, ışık, hata, ölçüm aralığı)."""
    time, flux, error = (np.concatenate([getattr(lc, n) for lc in curves]) for n in ("time", "flux", "error"))
    step = np.concatenate([np.full(len(lc.time), cadence(lc)) for lc in curves])
    after = np.clip(np.searchsorted(used, time), 1, len(used) - 1)
    far = np.minimum(np.abs(time - used[after - 1]), np.abs(time - used[after])) > 0.25
    return time[far], flux[far], error[far], step[far]


def random_starts(points, c, rounds=1000):
    """Rastgele başlangıç anlarının ne kadarı gerçek an kadar belirgin (derinlik / hata) çukur veriyor? Ölçüm yoksa None."""
    real = folded_depth(*points, c.period, c.t0, c.hours)
    if real is None:
        return None
    shifts = np.random.default_rng(int(c.tic)).uniform(0.1, c.period - 0.1, rounds)
    found = [f for f in (folded_depth(*points, c.period, c.t0 + s, c.hours) for s in shifts) if f]
    return real, float(np.mean([depth / error >= real[0] / real[1] for depth, error, _ in found]))


def average(depths):
    if not depths:
        return "ölçüm yok"
    value, error = np.array(depths).T
    return f"{np.average(value, weights=error**-2.0):.0f} ± {np.sum(error**-2.0) ** -0.5:.0f} ppm ({len(depths)} geçiş)"


def main():
    parser = argparse.ArgumentParser(description="Bir sinyali aramada kullanılmayan ölçümlerde sınar.")
    parser.add_argument("--tic", type=int, required=True)
    parser.add_argument("--period", type=float, help="yıldızın birden çok sinyali varsa hangisi (gün, varsayılan: en yüksek puanlı)")
    parser.add_argument("--data", type=Path, default=DATA, help="başka bir yıldız setinin klasörü, örneğin data/new")
    parser.add_argument("--input", default=DATA.parent / "results" / "candidates.csv")
    args = parser.parse_args()
    found = pd.read_csv(args.input)
    found = found[found.tic == args.tic].sort_values("score", ascending=False)
    c = found.iloc[(found.period - args.period).abs().argmin() if args.period else 0]
    used = clean(load_raw(args.tic, args.data, shared=False))
    with ThreadPoolExecutor(4) as pool:
        curves = list(pool.map(lambda s: read_qlp(args.tic, s), range(1, LAST_SECTOR + 1)))

    searched, shared, new = [], [], []
    for k in range(int((used.time[0] - c.t0) // c.period), int((used.time[-1] - c.t0) // c.period) + 2):
        if depth := depth_at(used, c.t0 + k * c.period, c.hours):
            searched.append(depth)
    for sector, lc in enumerate(curves, 1):
        if lc is None:
            continue
        for k in range(int(np.ceil((lc.time[0] - c.t0) / c.period)), int((lc.time[-1] - c.t0) // c.period) + 1):
            center = c.t0 + k * c.period
            depth, before = depth_at(lc, center, c.hours), depth_at(used, center, c.hours)
            if depth is None:
                continue
            (new if before is None else shared).append(depth)
            note = "yeni ölçüm" if before is None else f"aramadaki değer {before[0]:.0f} ± {before[1]:.0f}"
            print(f"sektör {sector:3d}  BTJD {center:.2f}  QLP {depth[0]:6.0f} ± {depth[1]:.0f} ppm  ({note})")
    print(f"\nTIC {args.tic}, periyot {c.period:.3f} gün")
    print(f"Aramada kullanılan ölçümler  {average(searched)}")
    print(f"QLP, aynı geçişler           {average(shared)}")
    print(f"QLP, yeni geçişler           {average(new)}")
    curves = [lc for lc in curves if lc is not None]
    if curves and (test := random_starts(unseen(used.time, curves), c)):
        (depth, error, count), share = test
        print(f"QLP, yeni ölçümler birlikte  {depth:.0f} ± {error:.0f} ppm ({count} geçiş). Rastgele anların %{100 * share:.1f}'i en az bu kadar belirgin")


if __name__ == "__main__":
    main()
