"""Yıldızları tarar ve adayları listeler.

    python -m skysearcher.scan 8120608 6497146   # Kepler-186 ve Kepler-438
    python -m skysearcher.scan --group planet    # setteki bütün gezegenli yıldızlar

Sette olmayan bir soğuk yıldızın da Kepler numarası (kepid) verilebilir. Eğrisi yoksa indirilir. Eğrisi inmeyen
yıldız bir satırla bildirilir, ötekiler yine taranır ve program 1 koduyla biter.
C++ çekirdeği derlenmişse (python -m skysearcher.build) o kullanılır ve yıldızlar işlemcinin
bütün çekirdeklerine paylaştırılır. Derlenmemişse aynı işi Python sürümü yapar.
"""
import argparse
import os
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import requests

from . import native
from .cases import load_raw, load_tables
from .catalog import HABITABLE, SEARCH, cool_stars, insolation_at, period_at
from .light import light
from .lightcurve import clean

SCORE_LIMIT = 9.2  # dev yıldızlarında gezegensiz eğrilerin %1'inin geçebildiği puan


def describe(candidate, star):
    light_received = insolation_at(candidate.period, star)
    warm = HABITABLE[0] <= light_received <= HABITABLE[1]
    size = "Dünya boyutunda" if 0.8 <= candidate.radius <= 1.25 else f"{candidate.radius:.1f} Dünya yarıçapı"
    return {
        "kepid": int(star["kepid"]),
        "periyot (gün)": round(candidate.period, 3),
        "yarıçap": round(candidate.radius, 2),
        "ışık (Dünya=1)": round(light_received, 2),
        "puan": round(candidate.score, 1),
        "sonuç": f"{size}, {'yaşanabilir bölgede' if warm else 'yaşanabilir bölge dışında'}",
    }


def search_one(star):
    """Bir yıldızın bütün adayları, ham eğriden başlayarak. Eğri alınamazsa aday listesi yerine hatanın kendisi döner."""
    try:
        raw = load_raw(star["kepid"])
    except Exception as error:  # ağ hatası, bozuk dosya veya ölçümsüz yıldız ötekileri durdurmasın
        return error
    return native.scan(raw, star) if native.LIBRARY.exists() else light(clean(raw), star)


def search_many(stars, workers=None):
    """Yıldızları çekirdeklere paylaştırır, sonuçları aynı sırayla verir.

    İş parçacığı (thread) yeterlidir, çünkü C++ çalışırken Python kilidi (GIL) bırakılır.
    """
    if not native.LIBRARY.exists():
        workers = 1  # Python sürümü kilidi bırakmaz, paralel çalışması hız kazandırmaz
    with ThreadPoolExecutor(workers or os.cpu_count()) as pool:
        yield from zip(stars, pool.map(search_one, stars))


def main():
    parser = argparse.ArgumentParser(description="Yıldızlarda gezegen adayı arar.")
    parser.add_argument("kepids", nargs="*", type=int)
    parser.add_argument("--group", choices=("quiet", "planet", "decoy"), help="setteki bir grubun tamamı")
    parser.add_argument("--workers", type=int, help="kullanılacak çekirdek sayısı (varsayılan: hepsi)")
    args = parser.parse_args()

    stars, _ = load_tables()
    wanted = set(args.kepids) | set(stars.kepid[stars.group == args.group])
    missing, failed = wanted - set(stars.kepid), False
    if missing:
        try:
            extra = cool_stars()
        except requests.RequestException as error:
            print(f"Sette olmayan yıldızların bilgileri alınamadı: {repr(error)[:120]}")
            extra, failed = stars[:0], True
        extra = extra[extra.kepid.isin(missing)].copy()
        extra["period_min"], extra["period_max"] = period_at(SEARCH[1], extra), period_at(SEARCH[0], extra)
        stars = pd.concat([stars, extra])
        for kepid in missing - set(extra.kepid):
            print(f"{kepid}: " + ("taranmadı" if failed else "Kepler'in soğuk yıldız listesinde yok, atlandı"))
    rows = []
    for star, candidates in search_many(stars[stars.kepid.isin(wanted)].to_dict("records"), args.workers):
        if isinstance(candidates, Exception):
            print(f"{star['kepid']}: eğrisi alınamadı, taranmadı: {repr(candidates)[:120]}")
            failed = True
            continue
        found = [c for c in candidates if c.score > SCORE_LIMIT]
        rows += [describe(c, star) for c in found]
        if not found:
            print(f"{star['kepid']}: aday yok")
    if rows:
        print(pd.DataFrame(rows).to_string(index=False))
    raise SystemExit(failed)


if __name__ == "__main__":
    main()
