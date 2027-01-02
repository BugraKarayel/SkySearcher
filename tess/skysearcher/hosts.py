"""Gezegeni veya adayı bilinen soğuk yıldızlarda daha derin arama.

    python -m skysearcher.hosts --prepare   # ışık eğrilerini data/hosts/raw içine indirir
    python -m skysearcher.hosts             # arar ve inceler, sonuç results/hosts.csv

Bir sistemin gezegenleri aşağı yukarı aynı düzlemde dolanır. Bu yüzden bir gezegeni önünden geçen yıldızda ikinci bir geçiş görme olasılığı
rastgele bir yıldızdakinden çok daha yüksektir. Taramadan (`scan.py`) dört farkı var:

  1. Yıldızlar: taranan listede olmasa bile NASA'nın listelerinde gezegeni veya adayı olan soğuk cüceler.
  2. Bilinen sinyallerin yeri önce yeniden ölçülür (`refine`), sonra transitleri HAM eğriden atılır. Taramada güçlü gezegen aramanın
     içinde siliniyordu: o zamana kadar temizliği, gürültü ölçüsünü ve periyot tablosunun zeminini bozmuş oluyordu.
  3. En yeni sektörler.
  4. Her yıldızın kendi sınırı. Taramanın sınırını bu yıldızların karıştırılmış eğrilerinin %3,8'i geçiyordu, çünkü birkaç gürültülü yıldız
     yanlış alarmların çoğunu veriyor. Burada aday, kendi yıldızının karıştırılmış eğrilerinin en çok %1'inin ulaştığı bir kanıt ister.
"""
import argparse
import os
from multiprocessing import get_context

import numpy as np
import pandas as pd

from . import native, network
from .cases import DATA, load_raw, load_tables, raw_path
from .catalog import insolation_at, transit_hours
from .light import _snr, cumulative, regular_grid
from .lightcurve import EXPOSURE_DAYS, without
from .vet import NEW, RESULTS, UNSEEN, busy_moments, centroid, chance, flux_tests, judge, known_everywhere, pipeline_signals, same_signal

HOSTS = DATA / "hosts"
CLEAR = 7.0  # bu sinyal/gürültünün altındaki bilinen sinyalin yeri yeniden ölçülmez, katalogdaki kullanılır
DRIFT, SHIFT = 0.25, 0.12  # gün. Katalogdaki periyodun gözlemin ucunda, başlangıç anının ise her yerde en çok ne kadar kayabileceği
EVIDENCE = 7.0  # puan - noise. Asıl sınır yıldızın kendisinden gelir: karıştırılmış eğrilerinin en çok %1'i bu kanıta ulaşabilir
LEFT = 4.0  # maskenin hemen dışında bu kadar sigma çukur kalırsa maske genişletilir


def _folded(lc, period, t0, half):
    """Verilen evre aralığındaki toplam çukurun sinyal/gürültüsü."""
    inside = np.abs((lc.time - t0 + period / 2) % period - period / 2) < half
    weight = 1 / lc.error[inside] ** 2
    return float((weight * (1 - lc.flux[inside])).sum() / np.sqrt(weight.sum())) if inside.any() else 0.0


def refine(raw, star, signals):
    """Bilinen sinyallerin (periyot, an, süre) değerlerini eğrinin kendisinden düzeltir.

    Eski bir katalog değerinin hatası yıllar içinde saatlere büyüyebilir, o zaman maske transiti ıskalar ve kalan parça yeni bir sinyal sanılır.
    """
    signals = signals.copy()
    signals["hours"] = np.where(signals.hours > 0, signals.hours, transit_hours(signals.period, star))
    signals["seen"] = np.nan
    lc = native.clean(raw)
    dips, weights = (cumulative(v) for v in regular_grid(lc))
    for i, s in signals.iterrows():
        width = max(2, round(s.hours / 24 / EXPOSURE_DAYS))
        orbits = max(1.0, (lc.time[-1] - lc.time[0]) / 2 / s.period)
        turn = np.round(((lc.time[0] + lc.time[-1]) / 2 - s.t0) / s.period)
        reach = min(0.4 * s.period, DRIFT)
        wide = min(0.4 * s.period, SHIFT + reach)
        step = max(1, width // 4) * EXPOSURE_DAYS
        drift, shift = np.arange(-(reach // step), reach // step + 1) * step, np.arange(-(wide // step), wide // step + 1) * step

        def seen(period, center):  # `center`: gözlemin ortasına yakın transitin anı
            first = (center - s.hours / 48 - lc.time[0]) % period
            return _snr(dips, weights, period / EXPOSURE_DAYS, first / EXPOSURE_DAYS, width)

        middle = s.t0 + s.period * turn
        now = signals.loc[i, "seen"] = seen(s.period, middle)
        best = max((seen(s.period + d / orbits, middle + e), -abs(d), -abs(e), s.period + d / orbits, middle + e) for d in drift for e in shift)
        if best[0] > max(CLEAR, now + 1):
            signals.loc[i, ["period", "t0", "seen"]] = best[3], best[4], best[0]
    return signals


def masked(raw, signals):
    """Bilinen transitleri atılmış, sonra temizlenmiş eğri. Maskenin kenarında çukur kalıyorsa maske genişler (geçiş anı oynayan gezegenler)."""
    signals = signals.copy()
    for _ in range(4):
        rows = list(signals.itertuples())
        left = without(raw, rows)
        lc = native.clean(left)
        wide = [_folded(lc, s.period, s.t0, 0.6 * s.hours / 24 + 0.015 + s.hours / 48) > LEFT for s in rows]
        if not any(wide):
            break
        signals["hours"] += np.array(wide) * 1.5
    return lc, signals


def search(lc, star):
    return network.judged(lc, star, native.light(lc, star))


def load(star, signals):
    """Yıldızın maskelenmiş eğrisi ve düzeltilmiş bilinen sinyalleri."""
    raw = load_raw(star["tic"], HOSTS)
    known = signals[(signals.tic == star["tic"]) & (signals.period > 0)]
    if not len(known):
        return raw, native.clean(raw), known
    return raw, *masked(raw, refine(raw, star, known))


def _examine(job):
    """Bir yıldızı arar, sınırı geçen sinyalleri `vet.py` sınavlarından geçirir."""
    star, signals, nearby, events, files, busy, rounds = job
    _, lc, known = load(star, signals)
    siblings = len({s.name for s in known.itertuples() if s.kind == "planet"})
    names = " | ".join(f"{s.name} ({s.period:.2f} gün)" for s in known.itertuples())
    span, rows = (lc.time[0], lc.time[-1]), []
    for c in search(lc, star):
        if c.score <= network.SCORE_LIMIT:
            continue
        row = dict(
            tic=int(star["tic"]), system=names, scanned=bool(star["scan"]), period=c.period, t0=c.t0, hours=c.hours, radius=c.radius,
            insolation=insolation_at(c.period, star), snr=c.snr, score=c.score, binary=c.binary, noise=c.noise, evidence=c.score - c.noise,
        )
        row |= flux_tests(lc, row, busy=busy) | UNSEEN | dict(chance=np.nan, siblings=siblings, known_kind="", pipeline=0)
        # Geçiş anı oynayan veya katalogdaki anı kaymış bir gezegen maskeden kaçabilir: aynı yıldızda aynı periyot da "bilinen" sayılır
        same = [s for table in (signals, nearby) for s in table.itertuples() if same_signal(c.period, c.t0, c.hours, s.period, s.t0, *span)
                or s.tic == star["tic"] and abs(c.period / s.period - 1) < 0.003]
        row["known"] = next((s.name for s in same if s.tic == star["tic"]), "")
        row["known_kind"] = next((s.kind for s in same if s.tic == star["tic"]), "")
        row["neighbour"] = next((s.name for s in same if s.tic != star["tic"]), "")
        if network.accepted(c, siblings, evidence=EVIDENCE):
            row["pipeline"] = sum(same_signal(c.period, c.t0, c.hours, e.tce_period, e.tce_time0bt, *span) for e in events.itertuples())
            if judge(row, EVIDENCE) == NEW:
                row |= centroid(row, files)
            for count in (rounds, 10 * rounds):
                if judge(row, EVIDENCE) == NEW:
                    row["chance"] = chance(lc, star, row["evidence"], count, siblings)
        rows.append(row | {"verdict": judge(row, EVIDENCE)})
    return rows


def main():
    parser = argparse.ArgumentParser(description="Gezegeni bilinen yıldızlarda derin arama.")
    parser.add_argument("tics", nargs="*", type=int, help="yalnızca bu yıldızlar (TIC numarası, varsayılan: hepsi)")
    parser.add_argument("--prepare", action="store_true", help="ışık eğrilerini indir")
    parser.add_argument("--rounds", type=int, default=100, help="şans olasılığı için karıştırma sayısı. Son kalanlarda 10 katı kullanılır")
    parser.add_argument("--out", default=RESULTS / "hosts.csv")
    args = parser.parse_args()
    stars, signals = load_tables(HOSTS)
    if args.prepare:
        from .prepare import download

        return download(stars, HOSTS)
    stars, signals = stars[stars.tic.isin(args.tics or stars.tic)], known_everywhere(signals)
    files, events = pd.read_csv(HOSTS / "files.csv"), pipeline_signals(stars.tic, HOSTS)
    busy = busy_moments(pd.read_csv(RESULTS / "candidates.csv"))
    around = pd.read_csv(HOSTS / "nearby.csv")
    jobs = [
        (star, signals[signals.tic == star["tic"]], around[around.host == star["tic"]], events[events.ticid == star["tic"]],
         files[files.tic == star["tic"]], busy, args.rounds)
        for star in stars.to_dict("records") if raw_path(star["tic"], HOSTS).exists()
    ]
    with get_context("spawn").Pool(os.cpu_count()) as pool:
        table = pd.DataFrame([row for rows in pool.imap(_examine, jobs) for row in rows])
    table = table.sort_values("evidence", ascending=False)
    table.to_csv(args.out, index=False, float_format="%.7g")
    print(f"{len(jobs)} yıldız arandı")
    print(table.verdict.value_counts().to_string())


if __name__ == "__main__":
    main()
