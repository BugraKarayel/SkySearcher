"""Birçok yıldızda aynı anda görülen çukurları bulur ve o anların listesini yazar.

    python -m skysearcher.shared        # data/shared.csv dosyasını yeniden üretir

Bir gezegen yalnızca kendi yıldızını karartır. Aynı anda onlarca yıldız birden kararıyorsa sebep teleskoptur:
saçılan Dünya veya Ay ışığı, titreşim, ısıl değişim. Bu anlar hiçbir yıldızda kullanılmaz (`cases.load_raw`).
Yıldızların hepsine birden bakıldığı için liste, yıldızların yalnız biri taranırken yeniden hesaplanamaz.
"""
import os
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

from . import native
from .cases import DATA, load_raw, load_tables, raw_path
from .lightcurve import EXPOSURE_DAYS

WIDTH = 9  # çukurlar 1,5 saatlik pencerede aranır: tipik transit süresi
DIP = 2.5  # bir yıldızda çukur sayılan derinlik (sigma)
EXCESS = 8.0  # çukur gören yıldız sayısı, rastgele beklenenden bu kadar sigma fazlaysa an ortaktır
FEWEST = 5  # en az bu kadar yıldız
EDGE = 2  # bulunan anın iki yanından da atılan ölçüm sayısı


def dips(lc):
    """Eğrinin her adımında 1,5 saatlik pencerenin çukuru: adım numaraları ve sigma."""
    place = np.round(lc.time / EXPOSURE_DAYS).astype(np.int64)
    first = place[0]
    dip, count = np.zeros(place[-1] - first + 1), np.zeros(place[-1] - first + 1)
    np.add.at(dip, place - first, (1 - lc.flux) / lc.error)
    np.add.at(count, place - first, 1)
    window = np.ones(WIDTH)
    dip, count = np.convolve(dip, window, "same"), np.convolve(count, window, "same")
    enough = np.flatnonzero(count > WIDTH / 2)
    return first + enough, dip[enough] / np.sqrt(count[enough])


def shared_moments(curves):
    """Ortak çukurların başlangıç ve bitiş zamanları. `curves`, yıldızların `dips` sonuçlarıdır."""
    watched, dipped = np.zeros(0), np.zeros(0)
    for place, depth in curves:
        missing = place[-1] + EDGE + 2 - len(watched)
        if missing > 0:
            watched, dipped = np.pad(watched, (0, missing)), np.pad(dipped, (0, missing))
        watched[place] += 1
        dipped[place[depth > DIP]] += 1
    expected = dipped.sum() / watched.sum() * watched
    busy = (dipped >= FEWEST) & (dipped - expected > EXCESS * np.sqrt(np.maximum(expected, 1)))
    busy = np.convolve(busy, np.ones(2 * EDGE + 1), "same") > 0.5
    change = np.flatnonzero(np.diff(np.r_[False, busy, False].astype(int)))
    return pd.DataFrame({"start": (change[::2] - 0.5) * EXPOSURE_DAYS, "end": (change[1::2] - 0.5) * EXPOSURE_DAYS})


def main():
    stars, _ = load_tables()
    tics = [tic for tic in stars.tic[~stars.split.isin(("final5", "final6"))] if raw_path(tic).exists()]
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        found = shared_moments(pool.map(lambda tic: dips(native.clean(load_raw(tic, shared=False))), tics))
    found.to_csv(DATA / "shared.csv", index=False, float_format="%.4f")
    print(f"{len(tics)} yıldızda {len(found)} ortak çukur anı, toplam {(found.end - found.start).sum():.1f} gün")


if __name__ == "__main__":
    main()
