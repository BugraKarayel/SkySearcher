"""Seti hazırlar: ışık eğrilerini indirir ve küçük dosyalara çevirir.

    python -m skysearcher.prepare            # data/stars.csv içindeki yıldızları indir
    python -m skysearcher.prepare --reselect # yıldız listesini NASA kataloğundan yeniden kur

Toplam yaklaşık 5,3 GB indirir, diskte yaklaşık 0,36 GB tutar. Yarıda kesilirse
yeniden çalıştırmak kaldığı yerden devam eder. İnmeyen yıldız ötekileri durdurmaz, sonda yazılır
ve program 1 koduyla biter.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

from .cases import DATA, load_raw, load_tables
from .catalog import select, select_final, select_fresh


def _attempt(kepid):
    try:
        load_raw(kepid)
    except Exception as error:  # ağ hatası, bozuk dosya veya ölçümsüz yıldız ötekileri durdurmasın
        return kepid, repr(error)


def main():
    parser = argparse.ArgumentParser(description="Yıldız setini indirir.")
    parser.add_argument("--reselect", action="store_true", help="yıldız listesini yeniden kur")
    args = parser.parse_args()
    DATA.mkdir(exist_ok=True)
    if args.reselect:
        stars, signals = select()
        more_stars, more_signals = select_fresh(set(stars.kepid))
        stars, signals = pd.concat([stars, more_stars]), pd.concat([signals, more_signals])
        more_stars, more_signals = select_final(set(stars.kepid))
        stars, signals = pd.concat([stars, more_stars]), pd.concat([signals, more_signals])
        stars.to_csv(DATA / "stars.csv", index=False, float_format="%.6g")
        signals.to_csv(DATA / "signals.csv", index=False)
    stars, _ = load_tables()
    failures = []
    with ThreadPoolExecutor(4) as pool:  # arşiv en çok dört eşzamanlı bağlantı istiyor
        for i, failure in enumerate(pool.map(_attempt, stars.kepid), 1):
            failures += [failure] if failure else []
            if i % 25 == 0 or i == len(stars):
                print(f"{i}/{len(stars)} yıldız hazır", flush=True)
    for kepid, error in failures:
        print(f"İnmedi: {kepid}: {error}")
    raise SystemExit(bool(failures))


if __name__ == "__main__":
    main()
