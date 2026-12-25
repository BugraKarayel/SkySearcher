"""Büyük tarama: Kepler'in gözlediği bütün soğuk cüceler.

    python -m skysearcher.survey              # indirir ve tarar, yarıda kalırsa kaldığı yerden sürer
    python -m skysearcher.survey --no-download  # yalnızca inmiş eğrileri tarar

Yaklaşık 28 GB trafik, diskte 2 GB yer ister. Her yıldız için dört şey yapılır:
  found    : yıldızın kendi eğrisindeki adaylar.
  scrambled: parçaları karıştırılmış kopyalarda en yüksek puan. Haftalar boyu tekrar eden sinyal
             kalmadığı için buradan çıkan her aday yanlış alarmdır.
  inverted : ters çevrilmiş eğrideki adaylar. Transit çukurdur, ters eğride çukur olmaz. Buradan çıkan
             aday da yanlış alarmdır, üstelik yıldızın kendi periyodik değişimi yerinde kalır.
  injected : eklenen bir yapay gezegenin bulunup bulunmadığı. Taramanın neleri kaçırdığını gösterir.
Sonuç: results/survey.jsonl, her satırda bir yıldız.
"""
import argparse
import json
import os
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from dataclasses import asdict
from pathlib import Path

for _name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS"):
    os.environ.setdefault(_name, "1")

import numpy as np
import pandas as pd

from . import native
from .cases import DATA, KINDS, SEED, inject, load_raw, scramble
from .catalog import SEARCH, cool_stars, period_at
from .evaluate import Candidate, compare
from .lightcurve import LightCurve, noise_3h
from .prepare import _attempt

RESULTS = DATA.parent / "results"
SCRAMBLES = 5
NOTHING = Candidate(-np.inf, np.nan, np.nan, np.nan)


def survey_stars(path=RESULTS / "survey_stars.csv"):
    """Taranacak yıldızlar. Liste bir kez NASA'dan alınır, sonra diskten okunur."""
    if not path.exists():
        stars = cool_stars().sort_values("kepid")
        stars["period_min"], stars["period_max"] = period_at(SEARCH[1], stars), period_at(SEARCH[0], stars)
        path.parent.mkdir(exist_ok=True)
        stars.to_csv(path, index=False)
    return pd.read_csv(path, dtype={"st_quarters": str})


def flip_mended(raw):
    """Eğriyi ters çevirir. Önce parlamalar silinir, yoksa her parlama ters eğride derin bir çukur olur."""
    kept = np.isin(raw.time, native.clean(raw).time)  # clean yukarı sıçrayan noktaları atar
    return LightCurve(raw.time[kept], 2 - raw.flux[kept], raw.segment[kept])


def examine(star, data=DATA):
    """Bir yıldızın bütün ölçümleri. `searchable`: en kısa periyotta üç transit sığacak kadar veri var mı?"""
    raw = load_raw(star["kepid"], data)
    row = {"kepid": int(star["kepid"]), "points": len(raw.time), "span": float(raw.time[-1] - raw.time[0])}
    if row["span"] < 2 * star["period_min"] or len(raw.time) < 1000:
        return row | {"searchable": False}
    lc = native.clean(raw)
    rng = lambda kind, index: np.random.default_rng([SEED, int(star["kepid"]), KINDS.index(kind), index])
    row |= {"searchable": True, "noise": 1e6 * float(noise_3h(lc.flux))}
    row["found"] = [asdict(c) for c in native.light(lc, star)]
    row["scrambled"] = [
        [asdict(c) for c in native.light(scramble(lc, rng("empty", i)), star)] for i in range(1, SCRAMBLES + 1)
    ]
    row["inverted"] = [asdict(c) for c in native.scan(flip_mended(raw), star)]
    if np.isfinite(star["ld1"]) and np.isfinite(star["noise_3h"]):
        try:
            injected, signal = inject(raw, star, rng("injected", 0), needed=0)
        except Exception as error:  # batman bazı kenar kararması katsayılarında çözüm bulamıyor
            return row | {"injection_error": str(error)}
        after = native.clean(injected)
        hits = [c for c in native.light(after, star) if compare(after, c, signal) == "match"]
        best = max(hits, key=lambda c: c.score, default=NOTHING)
        row["injected"] = asdict(signal) | {"score": best.score, "found_radius": best.radius}
    return row


def _safe(star):
    try:
        return examine(star)
    except (ValueError, FileNotFoundError) as error:
        return {"kepid": int(star["kepid"]), "searchable": False, "error": str(error)}


def read_rows(path):
    if not Path(path).exists():
        return []
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines()]


def main():
    parser = argparse.ArgumentParser(description="Bütün soğuk Kepler yıldızlarını tarar.")
    parser.add_argument("--no-download", action="store_true", help="yalnızca inmiş eğrileri tara")
    parser.add_argument("--workers", type=int, default=os.cpu_count())
    args = parser.parse_args()
    native.library()  # derlenmemişse baştan haber versin

    stars, path = survey_stars(), RESULTS / "survey.jsonl"
    done = {row["kepid"] for row in read_rows(path)}
    left = stars[~stars.kepid.isin(done)]
    here = left.kepid.map(lambda k: (DATA / "raw" / f"{k:09d}.npz").exists())
    ready, missing = left[here].to_dict("records"), [] if args.no_download else left[~here].to_dict("records")
    print(f"{len(done)} yıldız hazır, {len(ready)} taranacak, {len(missing)} indirilecek", flush=True)
    failures = []
    with ProcessPoolExecutor(args.workers) as search, ThreadPoolExecutor(4) as fetch:
        jobs = [search.submit(_safe, star) for star in ready]
        waiting = {fetch.submit(_attempt, star["kepid"]): star for star in missing}
        with open(path, "a", encoding="utf-8") as file:
            count = len(done)

            def write(job):
                nonlocal count
                file.write(json.dumps(job.result(), default=float) + "\n")
                file.flush()
                count += 1
                if count % 100 == 0:
                    print(f"{count}/{len(stars)}", flush=True)

            for job in as_completed(jobs):
                write(job)
            later = []
            for download in as_completed(waiting):
                if download.result():
                    failures.append(download.result())
                else:
                    later.append(search.submit(_safe, waiting[download]))
            for job in as_completed(later):
                write(job)
    pd.DataFrame(failures, columns=["kepid", "error"]).to_csv(RESULTS / "survey_missing.csv", index=False)
    print(f"Bitti. İnmeyen yıldız: {len(failures)}")


if __name__ == "__main__":
    main()
