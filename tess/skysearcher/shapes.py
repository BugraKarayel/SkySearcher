"""Gerçek çift yıldızların tutulma biçimleri: ağın eğitimi ve sınavı için.

    python -m skysearcher.shapes     # data/shapes.npz dosyasını yeniden kurar (liste depoda hazır geliyor)

Yapay çift yıldızla eğitilen ağ yalnızca o yapaylığı öğrenebilir (arXiv:2610.42009). Bu yüzden örneklerin bir bölümünün biçimi
gökyüzünden alınır: TESS'in çift yıldız kataloğundaki (arXiv:2110.13382) ayrık çiftlerin 2 dakikalık ölçümleri üst üste konur ve
iki tutulmanın ortalama biçimi saklanır. Yıldızlar üç bölüme ayrılır: `a` eğitim, `b` ayar, `c` sınav.

Katalogda gezegenler de var. Tek, sığ (%3,5'ten az) ve ikinci tutulması olmayan sinyaller bu yüzden alınmaz.
"""
import io
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from .cases import DATA
from .catalog import MAST, file_url, get, observed
from .detectors import transit_duration
from .lightcurve import BAD_QUALITY

CATALOG = MAST.replace("missions/tess", "hlsps/tess-ebs") + "/hlsp_tess-ebs_tess_lcf-ffi_s0001-s0026_tess_v1.0_cat.csv"
FILE = DATA / "shapes.npz"
POINTS = 81
X = np.linspace(-1.2, 1.2, POINTS)  # tutulmanın ortasına uzaklık, tutulmanın toplam süresi cinsinden
FILES = 3  # yıldız başına en çok bu kadar sektör


def _fold(time, flux, t0, period, width):
    """Ortalama biçim ve hatası. Her tutulma, iki yanındaki ışığa çekilen doğruya bölünür."""
    number = np.round((time - t0) / period)
    x = (time - t0 - number * period) / width
    places, dips = [], []
    for n in np.unique(number[np.abs(x) < 1.25]):
        here = (number == n) & (np.abs(x) < 1.25)
        out = here & (np.abs(x) > 0.62)
        if out.sum() < 8 or (here & (np.abs(x) < 0.5)).sum() < 8 or not x[out].min() < 0 < x[out].max():
            continue
        places.append(x[here])
        dips.append(1 - flux[here] / np.polyval(np.polyfit(x[out], flux[out], 1), x[here]))
    if not places:
        return None
    at = np.round((np.concatenate(places) + 1.2) / 2.4 * (POINTS - 1)).astype(int)
    inside = (at >= 0) & (at < POINTS)
    bins = pd.Series(np.concatenate(dips)[inside]).groupby(at[inside])
    middle = bins.median()
    if len(middle) < 0.9 * POINTS:
        return None
    return np.interp(np.arange(POINTS), middle.index, middle), float((bins.std() / np.sqrt(bins.size())).median()), len(places)


def _depth(shape):
    return np.percentile(shape[np.abs(X) < 0.6], 97)


def _centred(shape):
    """Biçimin ortası ve %6 derinlikteki toplam süresi (`X` biriminde)."""
    deep = X[(np.abs(X) < 0.8) & (shape > 0.5)]
    if len(deep) < 4:
        return None
    centre = (deep[0] + deep[-1]) / 2
    moved = np.interp(X + centre, X, shape, left=0, right=0)
    low = np.flatnonzero(moved <= 0.06)
    middle = POINTS // 2
    return centre, X[low[low > middle].min(initial=POINTS - 1)] - X[low[low < middle].max(initial=0)]


def _measure(job):
    """Bir çift yıldızın biçimi. Güvenilir değilse None."""
    from astropy.io import fits

    row, urls = job
    times, fluxes = [], []
    for url in urls:
        with fits.open(io.BytesIO(get(url))) as hdu:
            head, data = hdu[0].header, hdu[1].data
            time, flux = np.asarray(data["TIME"], float), np.asarray(data["PDCSAP_FLUX"], float)
            good = ((np.asarray(data["QUALITY"]) & BAD_QUALITY) == 0) & np.isfinite(time) & np.isfinite(flux)
        times.append(time[good])
        fluxes.append(flux[good] / np.median(flux[good]))
    time, flux = np.concatenate(times), np.concatenate(fluxes)
    radius, logg = head.get("RADIUS"), head.get("LOGG")
    widths = [w for w in (row["prim_width_pf"], row["prim_width_2g"]) if 0 < w < 0.4]
    if not (radius and logg and widths):
        return None
    period, width = row["period"], max(widths) * row["period"]
    first = _fold(time, flux, row["bjd0"], period, width)
    if first is None or _depth(first[0]) < 40 * first[1]:
        return None
    reach = np.abs(X[(first[0] > 0.05 * _depth(first[0])) & (np.abs(X) < 0.75)])
    if len(reach) < 5:
        return None
    width *= 2 * reach.max()  # katalogdaki süre kaba, ikinci turda ölçülen kullanılır
    first = _fold(time, flux, row["bjd0"], period, width)
    if first is None:
        return None
    shape, error, count = first
    depth = _depth(shape)
    places = [p for p in (row["sec_pos_pf"], row["sec_pos_2g"]) if p == p]
    gap = (places[0] - (row["prim_pos_pf"] if row["prim_pos_pf"] == row["prim_pos_pf"] else 0)) % 1 if places else 0.5
    gap = gap if 0.15 < gap < 0.85 else 0.5
    other, ratio = np.zeros(POINTS), 0.0
    second = _fold(time, flux, row["bjd0"] + gap * period, period, width)
    if second is not None and _depth(second[0]) > 8 * second[1]:
        ratio, other = _depth(second[0]) / depth, second[0] / _depth(second[0])
    if not 0 < error / depth < 0.03 or count < 3 or depth <= 0.003 or (ratio < 0.05 and depth < 0.035):
        return None
    shape = shape / depth
    if ratio > 1:
        shape, other, ratio, gap = other, shape, 1 / ratio, 1 - gap
    found = _centred(shape)
    if found is None:
        return None
    centre, span = found
    shape = np.interp(X * span + centre, X, shape, left=0, right=0) * (np.abs(X) < 0.56)
    other = np.interp(X * span + centre, X, other, left=0, right=0) * (np.abs(X) < 0.6)  # aynı kayma: aradaki süre korunur
    star = dict(radius=radius, mass=10**logg * (radius * 6.957e10) ** 2 / 6.6743e-8 / 1.98841e33)
    length = width * span / transit_duration(period, star)
    if not 0.15 < length < 2.5 or np.abs(np.diff(shape, 2)).max() > 0.25:
        return None
    return dict(tic=int(row["tess_id"]), first=np.clip(shape, -0.02, 1.1), second=np.clip(other, -0.02, 1.1), ratio=ratio, gap=gap, length=length)


def _safe(job):
    try:
        return _measure(job)
    except (ValueError, KeyError, OSError, np.linalg.LinAlgError):  # bozuk dosya ötekileri engellemesin
        return None


def load(part=None):
    """Biçimler. `length`: süre / o periyotta yıldızın ortasından geçen gezegenin transit süresi."""
    with np.load(FILE) as saved:
        columns = {name: saved[name] for name in saved.files}
    keep = [i for i in range(len(columns["tic"])) if part in (None, str(columns["part"][i]))]
    return [{"x": X} | {name: values[i] for name, values in columns.items()} for i in keep]


def main():
    table = pd.read_csv(io.BytesIO(get(CATALOG)))
    table = table[table.morph_coeff.between(0, 0.6) & table.period.between(0.3, 30) & (table.Tmag < 13)]
    files = observed()
    files = files[files.tic.isin(table.tess_id)].sort_values("code", ascending=False).drop_duplicates(["tic", "sector"])
    urls = {tic: [file_url(tic, r.sector, r.start, r.code) for r in rows.head(FILES).itertuples()] for tic, rows in files.groupby("tic")}
    jobs = [(row, urls[row["tess_id"]]) for row in table.to_dict("records") if row["tess_id"] in urls]
    with ProcessPoolExecutor(8) as pool:
        found = [s for s in pool.map(_safe, jobs, chunksize=4) if s]
    draw = np.random.default_rng(7).random(len(found))
    columns = {name: np.array([s[name] for s in found]) for name in found[0]}
    columns["part"] = np.where(draw < 0.6, "a", np.where(draw < 0.7, "b", "c"))
    small = {name: values.astype(np.float16) if values.dtype == float and values.ndim == 2 else values for name, values in columns.items()}
    np.savez_compressed(FILE, **small)
    print(f"{len(jobs)} çift yıldızdan {len(found)} biçim alındı")


if __name__ == "__main__":
    main()
