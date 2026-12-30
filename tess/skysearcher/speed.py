"""Bu bilgisayarda Python ve C++ sürümlerini karşılaştırır: hız ve sonuçların aynılığı.

    python -m skysearcher.speed              # 24 yıldız
    python -m skysearcher.speed --count 1000 # setin tamamı
"""
import argparse
import os
import time

from . import native
from .cases import load_raw, load_tables
from .light import light
from .lightcurve import clean
from .network import SCORE_LIMIT
from .scan import search_many


def same(first, second):
    """İki aday listesi aynı mı? Yuvarlama payı: periyotta on binde bir, puanda 0,1."""
    return len(first) == len(second) and all(
        abs(a.period / b.period - 1) < 1e-4 and abs(a.score - b.score) < 0.1 for a, b in zip(first, second)
    )


def timed(function, *inputs):
    start = time.perf_counter()
    result = function(*inputs)
    return result, time.perf_counter() - start


def main():
    parser = argparse.ArgumentParser(description="Python ve C++ sürümlerini karşılaştırır.")
    parser.add_argument("--count", type=int, default=24, help="yıldız sayısı")
    args = parser.parse_args()
    stars = load_tables()[0].query("scan")
    stars = stars.iloc[:: max(1, len(stars) // args.count)].head(args.count).to_dict("records")
    list(search_many(stars[:1]))
    light(clean(load_raw(stars[0]["tic"])), stars[0])  # ilk çağrı derleme içerir, ölçüye girmesin

    spent = dict.fromkeys(("okuma", "Python temizlik", "Python arama", "C++ temizlik", "C++ arama"), 0.0)
    different, changed = [], []
    for star in stars:
        raw, spent_reading = timed(load_raw, star["tic"])
        curve, a = timed(clean, raw)
        python, b = timed(light, curve, star)
        curve, c = timed(native.clean, raw)
        compiled, d = timed(native.light, curve, star)
        for key, seconds in zip(spent, (spent_reading, a, b, c, d)):
            spent[key] += seconds
        if not same(python, compiled):
            different.append(star["tic"])
        if not same(*([x for x in found if x.score > SCORE_LIMIT] for found in (python, compiled))):
            changed.append(star["tic"])
    _, together = timed(lambda: list(search_many(stars)))

    n = len(stars)
    for key, seconds in spent.items():
        print(f"{key:16s} {1000 * seconds / n:7.1f} ms/yıldız")
    reading = spent["okuma"]
    python = spent["Python temizlik"] + spent["Python arama"]
    compiled = spent["C++ temizlik"] + spent["C++ arama"]
    print(f"\nTek çekirdek     {python / compiled:.1f} kat hızlı ({(reading + python) / (reading + compiled):.1f} kat, okuma dahil)")
    print(f"{os.cpu_count()} çekirdek       {1000 * together / n:.1f} ms/yıldız, saatte {3600 * n / together:,.0f} yıldız (okuma dahil)")
    print(f"Aynı aday listesi: {n - len(different)}/{n}, farklı olanlar: {different or 'yok'}")
    print(f"Eşiği geçen adaylar aynı: {n - len(changed)}/{n}, farklı olanlar: {changed or 'yok'}")


if __name__ == "__main__":
    main()
