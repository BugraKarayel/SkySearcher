"""Yıldızları tarar ve adayları listeler.

    python -m skysearcher.scan 150428135 271971130   # TOI-700 ve TOI-715
    python -m skysearcher.scan --group planet        # sınavdaki bütün gezegenli yıldızlar
    python -m skysearcher.scan --all                 # listedeki bütün yıldızlar
    python -m skysearcher.scan --all --limit 0 --data data/new --out results/new_candidates.csv   # ikinci taramanın yıldızları

Numara, TESS'in yıldız kataloğundaki TIC numarasıdır. Sonuç results/candidates.csv dosyasına da yazılır. `binary` ve
`noise` derin öğrenme ağının cevaplarıdır (`network.py`), `accepted` ise ağa göre gezegene benzeyip benzemediği.
C++ çekirdeği derlenmişse (python -m skysearcher.build) o kullanılır ve yıldızlar işlemcinin bütün
çekirdeklerine paylaştırılır. Derlenmemişse aynı işi Python sürümü yapar.
"""
import argparse
import os
import time
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path

import pandas as pd

from . import native, network
from .cases import DATA, load_raw, load_tables, raw_path
from .catalog import HABITABLE, insolation_at
from .light import light
from .lightcurve import clean
from .network import SCORE_LIMIT


def describe(candidate, star):
    received = insolation_at(candidate.period, star)
    return {
        "tic": int(star["tic"]),
        "period": round(candidate.period, 5),
        "t0": round(candidate.t0, 4),
        "hours": round(candidate.duration * 24, 2),
        "radius": round(candidate.radius, 2),
        "insolation": round(received, 2),
        "habitable": HABITABLE[0] <= received <= HABITABLE[1],
        "snr": round(candidate.snr, 2),
        "score": round(candidate.score, 2),
        "binary": round(candidate.binary, 2),
        "noise": round(candidate.noise, 2),
        "accepted": bool(network.accepted(candidate)),
    }


def search_one(star, data=DATA):
    """Bir yıldızın bütün adayları, ham eğriden başlayarak."""
    raw = load_raw(star["tic"], data)
    tidy, find = (native.clean, native.light) if native.LIBRARY.exists() else (clean, light)
    lc = tidy(raw)
    return network.judged(lc, star, find(lc, star))


def search_many(stars, workers=None, data=DATA):
    """Yıldızları çekirdeklere paylaştırır, sonuçları aynı sırayla verir.

    İş parçacığı (thread) yeterlidir, çünkü C++ çalışırken Python kilidi (GIL) bırakılır.
    """
    if not native.LIBRARY.exists():
        workers = 1  # Python sürümü kilidi bırakmaz, paralel çalışması hız kazandırmaz
    with ThreadPoolExecutor(workers or os.cpu_count()) as pool:
        yield from zip(stars, pool.map(partial(search_one, data=data), stars))


def main():
    parser = argparse.ArgumentParser(description="Yıldızlarda gezegen adayı arar.")
    parser.add_argument("tics", nargs="*", type=int)
    parser.add_argument("--group", choices=("quiet", "planet", "decoy"), help="sınavdaki bir grubun tamamı")
    parser.add_argument("--all", action="store_true", help="listedeki bütün yıldızlar")
    parser.add_argument("--limit", type=float, default=SCORE_LIMIT, help="listeye girecek en düşük puan")
    parser.add_argument("--workers", type=int, help="kullanılacak çekirdek sayısı (varsayılan: hepsi)")
    parser.add_argument("--data", type=Path, default=DATA, help="başka bir yıldız setinin klasörü, örneğin data/new")
    parser.add_argument("--out", default="results/candidates.csv")
    args = parser.parse_args()

    stars, _ = load_tables(args.data)
    wanted = stars.scan if args.all else stars.tic.isin(args.tics) | (stars.group == (args.group or "-"))
    for tic in set(args.tics) - set(stars.tic):
        print(f"{tic}: yıldız listesinde yok, atlandı")
    stars = stars[wanted & stars.tic.map(lambda tic: raw_path(tic, args.data).exists())].to_dict("records")
    rows, start = [], time.time()
    for star, candidates in search_many(stars, args.workers, args.data):
        rows += [describe(c, star) for c in candidates if c.score > args.limit]
    seconds = time.time() - start
    table = pd.DataFrame(rows)
    Path(args.out).parent.mkdir(exist_ok=True)
    table.to_csv(args.out, index=False)
    print(f"{len(stars)} yıldız {seconds:.0f} saniyede tarandı, {len(table)} aday var: {args.out}")
    if 0 < len(table) <= 40:
        print(table.to_string(index=False))


if __name__ == "__main__":
    main()
