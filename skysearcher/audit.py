"""Setin ve ölçütün kendisini denetler. Sayılar NASA kataloğuyla karşılaştırılır.

    python -m skysearcher.audit
"""
import json
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from .cases import DATA, KINDS, SEED, inject, load_raw, load_tables
from .lightcurve import clean, noise_3h


def fold(lc, period, t0):
    return (lc.time - t0 + period / 2) % period - period / 2


def measured_depth(lc, period, t0, duration):
    """Katlanmış eğride transitin ortasıyla iki yanı arasındaki fark ve hatası (ppm)."""
    phase = np.abs(fold(lc, period, t0))
    inside, around = phase < 0.35 * duration, (phase > duration) & (phase < 3 * duration)
    if inside.sum() < 3 or around.sum() < 3:
        return np.nan, np.nan
    depth = lc.flux[around].mean() - lc.flux[inside].mean()
    return 1e6 * depth, 1e6 * lc.flux[around].std() / np.sqrt(inside.sum())


def check_star(job):
    star, signals = job
    kepid = star["kepid"]
    raw = load_raw(kepid)
    lc = clean(raw)
    row = dict(kepid=kepid, group=star["group"], points=len(lc.time),
               noise=1e6 * noise_3h(lc.flux), catalog_noise=star["noise_3h"])
    known = []
    for s in signals.itertuples():
        depth, error = measured_depth(lc, s.koi_period, s.koi_time0bk, s.koi_duration / 24)
        known.append(dict(name=s.kepoi_name, group=star["group"], in_search=s.in_search, disposition=s.koi_disposition,
                          catalog=s.koi_depth, measured=depth, error=error))
    if star["group"] == "quiet":
        rng = np.random.default_rng([SEED, kepid, KINDS.index("injected"), 0])  # sınavdakiyle aynı gezegen
        injected, s = inject(raw, star, rng)
        hidden = 1 - injected.flux / raw.flux
        after = clean(injected)
        common, i, j = np.intersect1d(lc.time, after.time, return_indices=True)
        truth = hidden[np.searchsorted(raw.time, common)]
        inside = truth > 0
        kept = np.sum((lc.flux[i] - after.flux[j])[inside]) / truth.sum()
        row |= dict(radius=s.radius, insolation=s.insolation, period=s.period, snr=s.snr, kept=kept)
    return row, known


def main():
    stars, signals = load_tables()
    jobs = [(s, signals[signals.kepid == s["kepid"]]) for s in stars.to_dict("records")]
    with ProcessPoolExecutor() as pool:
        rows, known = zip(*pool.map(check_star, jobs, chunksize=4))
    rows, known = pd.DataFrame(rows), pd.DataFrame(sum(known, []))
    out = DATA.parent / "results"
    out.mkdir(exist_ok=True)
    rows.to_csv(out / "audit_stars.csv", index=False)
    known.to_csv(out / "audit_signals.csv", index=False)

    quiet = rows[rows.group == "quiet"]
    clear = known[(known.group == "planet") & (known.measured / known.error > 5)]
    planets = known[(known.group == "planet") & known.in_search]
    report = {
        "yildiz": len(rows),
        "gurultu_orani_ortanca": float((quiet.noise / quiet.catalog_noise).median()),
        "gurultu_korelasyonu": float(np.corrcoef(np.log(quiet.noise), np.log(quiet.catalog_noise))[0, 1]),
        "gercek_gezegen_derinlik_orani_ortanca": float((clear.measured / clear.catalog).median()),
        "gercek_gezegen_sayisi": len(planets),
        "gercek_gezegen_3sigma_ustu": int((planets.measured / planets.error > 3).sum()),
        "gurultusu_katalogun_iki_katini_asan_yildiz": int((quiet.noise > 2 * quiet.catalog_noise).sum()),
        "temizlikten_sonra_kalan_transit_ortanca": float(quiet.kept.median()),
        "eklenen_snr_ceyrekleri": [float(x) for x in quiet.snr.quantile([0.1, 0.25, 0.5, 0.75, 0.9])],
        "eklenen_snr_7_ustu": float((quiet.snr > 7).mean()),
        "eklenen_periyot_araligi": [float(quiet.period.min()), float(quiet.period.max())],
    }
    (out / "audit.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
