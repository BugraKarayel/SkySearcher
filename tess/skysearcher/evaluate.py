"""Ölçüt: bir arama yöntemini aynı sınavdan geçirir ve puanlar.

Yöntem, `detector(lc, star)` biçiminde bir fonksiyondur ve bir `Candidate` listesi döndürür.
`star` sözlüğünde yıldızın yarıçapı, kütlesi ve aranacak periyot aralığı
(`period_min`, `period_max`) bulunur. Yüksek `score`, daha güvenilir aday demektir.

    python -m skysearcher.evaluate paket.modul:fonksiyon --split dev

Eşik, gezegensiz eğrilerin en çok %1'inin geçebildiği puandır. Kendi sabit sınırlarını uygulayan bir yöntem (`fixed_limits` işareti
olan, örneğin network:search) ikinci bir eşikten geçirilmez, verdiği her aday kabul sayılır. Yanlış alarmı o zaman tam %1 değildir,
sayısı `false_alarms` satırında yazar.
"""
import argparse
import importlib
import json
import os
import subprocess
import sys
import time
from dataclasses import dataclass
from multiprocessing import get_context
from pathlib import Path

for _name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS"):
    os.environ.setdefault(_name, "1")  # her ışık eğrisi tek çekirdekte, süreler karşılaştırılabilsin

import numpy as np
import pandas as pd
import psutil

from .cases import DATA, load_tables, make_case

FALSE_ALARM = 0.01
SEEN = ("limit", "test", "final", "final2", "final3", "final4", "final5", "final6")  # eski sınavların ve sınırların yıldızları


@dataclass
class Candidate:
    score: float
    period: float
    t0: float
    duration: float
    snr: float = np.nan
    radius: float = np.nan  # Dünya yarıçapı
    binary: float = np.nan  # ağın iki cevabı (network.py): artı değer çift yıldıza,
    noise: float = np.nan  # burada da gürültüye gezegenden çok benziyor demektir

    @property
    def hours(self):
        return self.duration * 24


def _observed_transits(lc, period, t0, duration):
    """Işık eğrisinin süresi içinde kalan ve verisi olan transit ortaları."""
    first = np.ceil((lc.time[0] - t0) / period)
    last = np.floor((lc.time[-1] - t0) / period)
    centers = t0 + period * np.arange(first, last + 1)
    near = np.searchsorted(lc.time, centers + duration / 2) - np.searchsorted(lc.time, centers - duration / 2)
    return centers[near > 0]


def compare(lc, found, true, needed=0.8):
    """Bulunan aday doğru gezegen mi? 'match', 'alias' veya 'miss' döndürür.

    Periyotları kıyaslamak yetmez, transitlerin kendisi çakışmalıdır. İki koşul var:
    gerçek transitlerin en az %80'i adayın transitlerine, adayın transitlerinin en az %80'i de
    gerçek transitlere denk gelmeli. Yalnızca biri sağlanırsa aday periyodun katını veya
    kesrini bulmuştur (alias).
    """
    a = _observed_transits(lc, true.period, true.t0, true.duration)
    b = _observed_transits(lc, found.period, found.t0, true.duration)
    if len(a) == 0 or len(b) == 0:
        return "miss"
    close = np.abs(a[:, None] - b[None, :]) < true.duration
    hit_true, hit_found = close.any(1).mean(), close.any(0).mean()
    if hit_true >= needed and hit_found >= needed:
        return "match"
    if max(hit_true, hit_found) >= needed and min(hit_true, hit_found) >= 0.15:
        return "alias"
    return "miss"


def grade(case, candidates):
    """Bir örneğin sonuç satırı. En yüksek puanlı aday ile doğru adayın puanı ayrı tutulur."""
    best = max(candidates, key=lambda c: c.score, default=Candidate(-np.inf, np.nan, np.nan, np.nan))
    row = dict(tic=case.tic, kind=case.kind, index=case.index, score=best.score, found_period=best.period)
    if not case.signals:
        return [row]
    rows = []
    for signal in case.signals:
        verdicts = [(compare(case.lc, c, signal), c.score) for c in candidates]
        rows.append(
            row
            | dict(
                match_score=max((s for v, s in verdicts if v == "match"), default=-np.inf),
                alias_score=max((s for v, s in verdicts if v == "alias"), default=-np.inf),
                period=signal.period, radius=signal.radius, insolation=signal.insolation,
                depth=signal.depth, duration=signal.duration, snr=signal.snr,
            )
        )
    return rows


def case_list(split, nulls=2, injections=1, binaries=0, near=0, limit=None, data=DATA):
    """`split`: bir veya birkaç bölümün listesi. Sınavdaki örneklerin (tic, tür, index) listesi. `limit`, her gruptan alınacak yıldız sayısı.

    Liste turlara göre sıralıdır: önce her yıldızın ilk örnekleri gelir.
    """
    stars, _ = load_tables(data)
    stars = stars[stars.split.isin([split] if isinstance(split, str) else split)]
    if limit:
        stars = stars.groupby("group").head(limit)
    quiet = stars[stars.group == "quiet"].tic
    jobs = [(int(star.tic), star.group, 0) for star in stars[stars.group != "quiet"].itertuples()]
    for i in range(max(nulls, injections, binaries, near)):
        jobs += [(int(tic), "injected", i) for tic in quiet if i < injections]
        jobs += [(int(tic), "near", i) for tic in quiet if i < near]
        jobs += [(int(tic), "empty", i) for tic in quiet if i < nulls]
        jobs += [(int(tic), kind, i) for kind in ("grazing", "short") for tic in quiet if i < binaries]
    return jobs


def load_detector(name):
    module, function = name.split(":")
    return getattr(importlib.import_module(module), function)


def _work(job):
    name, data, (tic, kind, index) = job
    stars, signals = load_tables(data)
    star = stars[stars.tic == tic].iloc[0].to_dict()
    case = make_case(tic, kind, index, star, signals, data)
    start = time.process_time()
    candidates = load_detector(name)(case.lc, star)
    seconds = time.process_time() - start
    return [row | {"seconds": seconds} for row in grade(case, candidates)]


def run(name, split, nulls=2, injections=1, binaries=0, near=0, limit=None, workers=None, data=DATA, progress=None):
    """Bütün örnekleri işler. `progress` dosyası verilirse yarıda kalan sınav kaldığı yerden sürer."""
    rows, done = [], set()
    jobs = case_list(split, nulls, injections, binaries, near, limit, data)
    if progress and Path(progress).exists():
        rows = [json.loads(line) for line in Path(progress).read_text(encoding="utf-8").splitlines()]
        rows = [row for row in rows if (row["tic"], row["kind"], row["index"]) in set(jobs)]
        done = {(row["tic"], row["kind"], row["index"]) for row in rows}
    left = [(name, str(data), job) for job in jobs if job not in done]
    with get_context("spawn").Pool(workers or os.cpu_count()) as pool:
        for i, result in enumerate(pool.imap_unordered(_work, left), len(done) + 1):
            rows += result
            if progress:
                with open(progress, "a", encoding="utf-8") as file:
                    file.writelines(json.dumps(row, default=float) + "\n" for row in result)
            if i % 50 == 0 or i == len(jobs):
                print(f"  {i}/{len(jobs)}", file=sys.stderr, flush=True)
    return pd.DataFrame(rows).sort_values(["kind", "tic", "index"]).reset_index(drop=True)


def threshold(null_scores, rate=FALSE_ALARM):
    """Gezegensiz eğrilerin en çok `rate` kadarının geçebildiği en düşük puan."""
    ordered = np.sort(np.asarray(null_scores, float))[::-1]
    return ordered[int(np.floor(rate * len(ordered)))]


def cutoff(null_scores, rate=FALSE_ALARM, fixed=False):
    """Yöntemin eşiği. `fixed`: yöntem kendi sabit sınırlarını uygulamış, verdiği her aday kabul."""
    return -np.inf if fixed else threshold(null_scores, rate)


def _rates(null, injected, rate, fixed):
    cut = cutoff(null.score, rate, fixed)
    return cut, float((injected.match_score > cut).mean())


def summarize(results, rate=FALSE_ALARM, rounds=1000, fixed=False):
    """Sonuç tablosundan özet. Hata payı, yıldızları yeniden örnekleyerek (bootstrap) bulunur. `fixed`: bkz. `cutoff`."""
    kind = {k: v for k, v in results.groupby("kind")}
    null, injected = kind["empty"], kind["injected"]
    cut, recall = _rates(null, injected, rate, fixed)

    stars = injected.tic.unique()
    null_by = null.groupby("tic").score.apply(np.array)
    match_by = injected.groupby("tic").match_score.apply(np.array)
    rng = np.random.default_rng(0)
    draws, alarms = [], []
    for _ in range(rounds):
        pick = rng.choice(stars, len(stars))
        scores = np.concatenate(null_by[pick].values)
        level = cutoff(scores, rate, fixed)
        alarms.append(np.mean(scores > level))
        draws.append(np.mean(np.concatenate(match_by[pick].values) > level))

    found = injected.match_score > cut
    summary = {
        "threshold": None if fixed else float(cut),
        "nulls": len(null),
        "injections": len(injected),
        "recall": recall,
        "recall_95": [float(x) for x in np.percentile(draws, [2.5, 97.5])],
        "recall_earth_size": float(found[injected.radius.between(0.8, 1.25)].mean()),
        "recall_by_snr": {
            f"{lo}-{hi}": [float(found[here].mean()), int(here.sum())]
            for lo, hi in ((0, 5), (5, 7), (7, 10), (10, 15), (15, 1000))
            if (here := injected.snr.between(lo, hi, inclusive="left")).any()
        },
        "alias_rate": float(((injected.alias_score > cut) & ~found).mean()),
        "seconds_median": float(results.drop_duplicates(["tic", "kind", "index"]).seconds.median()),
    }
    if fixed:
        summary["false_alarms"] = [int((null.score > cut).sum()), len(null)]
        summary["false_alarms_95"] = [float(x) for x in np.percentile(alarms, [2.5, 97.5])]
    if "planet" in kind:
        summary["real_planets_found"] = [int((kind["planet"].match_score > cut).sum()), len(kind["planet"])]
    if "near" in kind:
        summary["recall_near"] = [float((kind["near"].match_score > cut).mean()), len(kind["near"])]
    if "decoy" in kind:
        summary["decoys_accepted"] = [int((kind["decoy"].score > cut).sum()), len(kind["decoy"])]
    for name in ("grazing", "short"):
        if name in kind:
            summary[f"{name}_accepted"] = [int((kind[name].score > cut).sum()), len(kind[name])]
    return summary


def _measure(name, count, data):
    """Alt süreçte çalışır: örnekleri sırayla, tek çekirdekte işler ve arama anlarını yazar."""
    detector = load_detector(name)
    memory = psutil.Process().memory_info
    stars, signals = load_tables(data)
    quiet = stars[stars.group == "quiet"].sort_values("tic").head(count + 1)
    for row in quiet.to_dict("records"):
        case = make_case(row["tic"], "empty", 0, row, signals, data)
        before, start = memory().rss, time.time()
        detector(case.lc, row)
        print(json.dumps([start, time.time(), before]), flush=True)


def benchmark(name, count=5, data=DATA):
    """Hız ve bellek. Bellek dışarıdan, milisaniyede bir ölçülür.

    peak_mb, arama sırasında Python ve kütüphaneler dahil bütün sürecin en yüksek belleğidir.
    search_mb, bunun aramanın başında var olandan fazlasıdır. Arama, Python'un önceden ayırıp
    boşalttığı belleği yeniden kullanırsa bu pay görünmez, o yüzden asıl ölçü peak_mb'dir.
    """
    code = f"from skysearcher.evaluate import _measure; _measure({name!r}, {count}, {str(data)!r})"
    child = subprocess.Popen(
        [sys.executable, "-c", code], cwd=Path(__file__).resolve().parent.parent, stdout=subprocess.PIPE, text=True
    )
    watch, samples = psutil.Process(child.pid), []
    while child.poll() is None:
        try:
            samples.append((time.time(), watch.memory_info().rss))
        except psutil.Error:
            break
        time.sleep(0.001)
    output = child.communicate()[0]
    if child.returncode:
        raise RuntimeError(f"{name} hız ölçümünde hata verdi")
    searches = np.array([json.loads(line) for line in output.splitlines()])[1:]  # ilk tur derleme içerir
    when, used = np.array(samples).T
    peaks = [used[(when >= a) & (when <= b)].max(initial=before) for a, b, before in searches]
    seconds = float(np.median(searches[:, 1] - searches[:, 0]))
    return {
        "seconds_per_star": seconds,
        "stars_per_hour_per_core": 3600 / max(seconds, 1e-9),
        "peak_mb": float(max(peaks) / 2**20),
        "search_mb": float(max(peaks - searches[:, 2]) / 2**20),
    }


def seen_note(splits):
    """Daha önce görülmüş bölümler için uyarı, yoksa boş metin."""
    seen = [name for name in splits if name in SEEN]
    return f"Not: {', '.join(seen)} yıldızları daha önce görüldü, bu sonuç bağımsız bir sınav sayılmaz." if seen else ""


def main():
    parser = argparse.ArgumentParser(description="Bir arama yöntemini sınavdan geçirir.")
    parser.add_argument("detector", help="paket.modul:fonksiyon")
    parser.add_argument("--split", nargs="+", choices=("dev", "tune", *SEEN),
                        default=["dev"], help="ayar yaparken yalnızca dev ve tune kullan")
    parser.add_argument("--nulls", type=int, default=2, help="sakin yıldız başına gezegensiz eğri")
    parser.add_argument("--injections", type=int, default=1, help="sakin yıldız başına yapay gezegen")
    parser.add_argument("--binaries", type=int, default=0, help="sakin yıldız başına, her türden yapay çift yıldız")
    parser.add_argument("--near", type=int, default=0, help="sakin yıldız başına, yaşanabilir bölgenin içinde yapay gezegen")
    parser.add_argument("--limit", type=int, help="hızlı deneme: her gruptan en çok bu kadar yıldız")
    parser.add_argument("--workers", type=int, help="aynı anda çalışacak süreç sayısı")
    parser.add_argument("--out", default="results", help="sonuç klasörü")
    parser.add_argument("--fresh", action="store_true", help="yarım kalan sonucu sil, baştan başla (yöntem değiştiyse)")
    args = parser.parse_args()
    fixed = getattr(load_detector(args.detector), "fixed_limits", False)
    if note := seen_note(args.split):
        print(note, file=sys.stderr)

    out = Path(args.out)
    out.mkdir(exist_ok=True)
    stem = f"{args.detector.split(':')[-1]}_{'+'.join(args.split)}"
    progress = out / f"{stem}.jsonl"
    if args.fresh:
        progress.unlink(missing_ok=True)
    results = run(
        args.detector, args.split, args.nulls, args.injections, args.binaries, args.near, args.limit, args.workers, progress=progress
    )
    summary = {"detector": args.detector, "split": "+".join(args.split), "fixed_limits": fixed}
    summary |= summarize(results, fixed=fixed) | benchmark(args.detector)
    results.to_csv(out / f"{stem}.csv", index=False)
    (out / f"{stem}.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
