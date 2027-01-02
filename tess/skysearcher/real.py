"""Ağı NASA'nın gerçek sinyallerinde sınar: doğrulanmış gezegenler ve sahte olduğu gözlemle anlaşılmış adaylar.

    python -m skysearcher.real --prepare   # ışık eğrilerini data/real/raw içine indirir (6.874 dosya, 5 dakika)
    python -m skysearcher.real             # arar, ağa sorar. Sonuç results/real.csv
    python -m skysearcher.real --centroid --out results/real_centroid.csv   # ışığın azaldığı yere de bakar (3 dakika indirme)
    python -m skysearcher.real --reselect  # listeyi NASA'nın güncel tablosundan yeniden kurar

Eğitimdeki çift yıldızlar yapaydır, buradakiler gerçek. İki takım vardır. Soğuk yıldızlar (4500 K altı) taradığımız türdendir ve
yalnızca sınama içindir. Sıcak yıldızlarda çok daha fazla sahte sinyal bilinir, ama ağ öyle yıldızlarla eğitilmedi.
"""
import argparse
import os
from multiprocessing import get_context

import numpy as np
import pandas as pd

from . import native, network
from .cases import DATA, load_raw, load_tables, raw_path
from .catalog import SEARCH, SUN_RADIUS_IN_EARTHS, full_frame, known_signals, observed, period_at, query, star_parameters
from .lightcurve import without
from .vet import RESULTS, centroid, flux_tests, same_signal

REAL = DATA / "real"
COOL = 4500  # K
SECTORS = 10  # sıcak yıldız başına en çok sektör, indirme küçük kalsın diye


def choose():
    """Sınanacak yıldızlar, bilinen sinyalleri ve indirilecek dosyalar."""
    toi = query("select tid,st_teff,st_rad,pl_trandep,pl_orbper from toi where tfopwg_disp in ('FP','FA','CP','KP')")
    toi = toi[toi.pl_orbper > 0.35]
    radius = np.sqrt(toi.pl_trandep * 1e-6) * toi.st_rad * SUN_RADIUS_IN_EARTHS
    cool = (toi.st_teff < COOL) & (toi.st_rad < 0.9)
    hot = toi.st_teff.between(COOL, 7500, inclusive="left") & (toi.st_rad < 2.5) & (radius < 8)
    cool, wanted = set(toi.tid[cool]), set(toi.tid[cool | hot])
    files = observed()
    files = files[files.tic.isin(wanted)].sort_values("code", ascending=False).drop_duplicates(["tic", "sector"])
    # Hiç 2 dakikalık ölçümü olmayan yıldızın da tam kare eğrisi aransın diye geçici bir satır eklenir.
    absent = pd.DataFrame({"start": 0, "sector": -1, "tic": sorted(wanted - set(files.tic)), "code": 0})
    files = full_frame(pd.concat([files, absent[files.columns]]))
    files = files[files.sector > 0].sort_values(["tic", "code", "sector"], ascending=[True, False, True])
    files = files[files.tic.isin(cool) | (files.groupby("tic").cumcount() < SECTORS)].sort_values(["tic", "sector"])
    stars = star_parameters(files)
    stars["sectors"], stars["cool"] = stars.tic.map(files.groupby("tic").size()), stars.tic.isin(cool)
    stars["noise_2h"] = 1000.0  # aramada kullanılmaz
    stars["period_min"], stars["period_max"] = period_at(SEARCH[1], stars), period_at(SEARCH[0], stars)
    signals = known_signals(stars).drop(columns=["in_search", "expected_transits", "expected_snr"])
    return stars.sort_values("tic"), signals, files[files.tic.isin(stars.tic)]


def _examine(job):
    """Yıldızın bilinen her sinyalini arar ve bulduğunu ağa sorar. Öteki sinyallerin transitleri önce atılır."""
    star, signals, files = job  # `files` boşsa ışığın azaldığı yere bakılmaz
    raw = load_raw(star["tic"], REAL)
    rows = []
    for signal in signals.itertuples():
        others = [s for s in signals.itertuples() if s.name != signal.name]
        lc = native.clean(without(raw, others)) if others else native.clean(raw)
        row = {"tic": star["tic"], "cool": star["cool"], "name": signal.name, "kind": signal.kind, "period": signal.period}
        row["siblings"] = sum(s.kind == "planet" for s in others)
        near = star | dict(period_min=max(0.35, signal.period / 2.8), period_max=signal.period * 2.2)
        span = lc.time[0], lc.time[-1]
        found = []
        if 0.4 <= signal.period <= (span[1] - span[0]) / 2:
            found = [c for c in native.light(lc, near) if same_signal(c.period, c.t0, c.hours, signal.period, signal.t0, *span)]
        if found:
            c = max(found, key=lambda c: c.score)
            c.binary, c.noise = network.ask(lc, c, star)
            row |= dict(found=c.period, score=c.score, snr=c.snr, radius=c.radius, binary=c.binary, noise=c.noise)
            if len(files):
                place = dict(tic=star["tic"], period=c.period, t0=c.t0, hours=c.hours)
                row |= centroid(place | {"depth": flux_tests(lc, place)["depth"]}, files)
            row["accepted"] = bool(network.accepted(c, row["siblings"], np.nan_to_num(row.get("elsewhere", 0.0))))
        rows.append(row)
    return rows


def interval(count, total):
    """Oranın %95 güven aralığı (Clopper-Pearson)."""
    from scipy.stats import beta

    low = beta.ppf(0.025, count, total - count + 1) if count else 0.0
    high = beta.ppf(0.975, count + 1, total - count) if count < total else 1.0
    return low, high


def main():
    parser = argparse.ArgumentParser(description="Ağı gerçek sinyallerde sınar.")
    parser.add_argument("--reselect", action="store_true", help="listeyi yeniden kur")
    parser.add_argument("--prepare", action="store_true", help="ışık eğrilerini indir")
    parser.add_argument("--centroid", action="store_true", help="ışığın azaldığı yeri de ölç: zincirin sonu, vet.py ile aynı kural")
    parser.add_argument("--out", default=RESULTS / "real.csv")
    args = parser.parse_args()
    if args.reselect:
        REAL.mkdir(parents=True, exist_ok=True)
        for table, name in zip(choose(), ("stars", "signals", "files")):
            table.to_csv(REAL / f"{name}.csv", index=False, float_format="%.9g")
    stars, signals = load_tables(REAL)
    if args.prepare or args.reselect:
        from .prepare import download

        raise SystemExit(bool(download(stars, REAL)))
    files = pd.read_csv(REAL / "files.csv")[: None if args.centroid else 0]
    stars = [star for star in stars.to_dict("records") if raw_path(star["tic"], REAL).exists()]
    jobs = [(star, *(table[table.tic == star["tic"]] for table in (signals, files))) for star in stars]
    with get_context("spawn").Pool(os.cpu_count()) as pool:
        table = pd.DataFrame([row for rows in pool.imap(_examine, jobs, chunksize=4) for row in rows])
    table.to_csv(args.out, index=False, float_format="%.6g")
    seen = table[table.score > network.SCORE_LIMIT]
    for (cool, kind), rows in seen.groupby(["cool", "kind"]):
        dropped, total = int((rows.accepted == False).sum()), len(rows)  # noqa: E712
        low, high = interval(dropped, total)
        name = {"planet": "gezegen", "candidate": "aday", "false": "sahte"}[kind]
        print(f"{'soğuk' if cool else 'sıcak'} yıldız, {name:8s}: aramanın bulduğu {total} sinyalin {dropped} tanesi elendi "
              f"(%{100 * dropped / total:.0f}, güven aralığı %{100 * low:.0f}-{100 * high:.0f})")


if __name__ == "__main__":
    main()
