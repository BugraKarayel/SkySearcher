"""Büyük taramanın adaylarını inceler: python -m skysearcher.vet

1. Kataloglar. Aday, NASA'nın bilinen gezegenleri, bilinen sahteleri ve Kepler'in kendi taramasının
   sinyalleriyle (TCE) karşılaştırılır. Aynı anda tutulan başka bir yıldız varsa ışığı bulaşmış olabilir.
2. Işık eğrisi. Tek ve çift sıralı transitler aynı derinlikte mi? Sinyal tek bir çukura mı dayanıyor?
   Temizlik ayarı değişince kayboluyor mu? Transitler veri boşluklarının kenarında mı?
3. Yanlış alarm olasılığı. Yıldızın kendi eğrisi yüzlerce kez karıştırılıp yeniden taranır.
4. Teleskop. Aynı anlarda çevredeki yıldızlar da kararıyorsa çukur gökyüzünden gelmiyordur.
5. Pikseller. Kaybolan ışık görüntüde hedefin üstünde mi, yoksa yandaki bir yıldızda mı? (pixels.py)
"""
import argparse
import os
from concurrent.futures import ProcessPoolExecutor

for _name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS"):
    os.environ.setdefault(_name, "1")

import numpy as np
import pandas as pd

from . import native
from .cases import DATA, SEED, load_raw, scramble
from .catalog import insolation_at, query
from .detectors import transit_duration
from .evaluate import Candidate, compare
from .lightcurve import EXPOSURE_DAYS, _flatten, robust_sigma
from .pixels import source
from .scan import SCORE_LIMIT
from .survey import RESULTS, flip_mended, read_rows, survey_stars


def raw_path(kepid):
    return DATA / "raw" / f"{int(kepid):09d}.npz"


def known_table(path=RESULTS / "known.csv"):
    """KOI ve TCE katalogları tek tabloda. Zaman BKJD, süre gün."""
    if path.exists():
        return pd.read_csv(path)
    parts, listed = [], set()
    for table in ("cumulative", "q1_q17_dr25_koi"):  # aynı sinyalde güncel olan "cumulative" geçerlidir
        koi = query(f"select kepid,kepoi_name,kepler_name,koi_disposition,koi_period,koi_time0bk,koi_duration,koi_depth,"
                    f"koi_prad,koi_fpflag_nt,koi_fpflag_ss,koi_fpflag_co,koi_fpflag_ec from {table}")
        koi = koi[~koi.kepoi_name.isin(listed)]
        listed |= set(koi.kepoi_name)
        if koi.empty:
            continue
        flags = [f"koi_fpflag_{f}" for f in ("nt", "ss", "co", "ec")]
        parts.append(pd.DataFrame({
            "kepid": koi.kepid, "name": koi.kepler_name.fillna(koi.kepoi_name), "kind": koi.koi_disposition,
            "period": koi.koi_period, "t0": koi.koi_time0bk, "duration": koi.koi_duration / 24, "depth": koi.koi_depth,
            "radius": koi.koi_prad, "source": table,
            "flags": koi[flags].fillna(0).astype(int).astype(str).agg("".join, axis=1),
        }))
    for table in ("q1_q17_dr25_tce", "q1_q17_dr24_tce", "q1_q16_tce", "q1_q12_tce"):
        tce = query(f"select kepid,tce_plnt_num,tce_period,tce_time0bk,tce_duration,tce_depth from {table}")
        parts.append(pd.DataFrame({
            "kepid": tce.kepid, "name": tce.kepid.astype(str) + "-" + tce.tce_plnt_num.astype(str), "kind": "TCE",
            "period": tce.tce_period, "t0": tce.tce_time0bk, "duration": tce.tce_duration / 24, "depth": tce.tce_depth,
            "source": table,
        }))
    known = pd.concat(parts, ignore_index=True).dropna(subset=["period", "t0", "duration"])
    known = known.merge(known_positions(), on="kepid", how="left")
    known.to_csv(path, index=False)
    return known


def known_positions(path=RESULTS / "positions.csv"):
    """Kepler'in gözlediği bütün yıldızların gökyüzündeki yeri (derece)."""
    if not path.exists():
        query("select kepid,ra,dec from q1_q17_dr25_ks").to_csv(path, index=False)
    return pd.read_csv(path)


RANK = {"CONFIRMED": 0, "CANDIDATE": 1, "FALSE POSITIVE": 2, "TCE": 3}


def same_star(lc, candidate, known):
    """Adayla aynı transitleri anlatan katalog satırı ('match'), yoksa periyodu katı olan ('alias')."""
    best = None
    for row in known[known.kepid == candidate["kepid"]].itertuples():
        verdict = compare(lc, Candidate(0, candidate["period"], candidate["t0"], candidate["duration"]), row)
        if verdict != "miss":
            key = (verdict != "match", RANK[row.kind])
            if best is None or key < best[0]:
                best = key, verdict, row
    return best and best[1:]


def other_stars(candidate, known, ra, dec, last=1591.0):
    """Adayın transitleriyle aynı anda tutulan BAŞKA yıldızlar. Yakın ve derin olan şüphelidir."""
    times = np.arange(candidate["t0"], last, candidate["period"])
    others = known[(known.kepid != candidate["kepid"]) & (known.period > 0.5)]
    period = others.period.to_numpy()[:, None]
    slack = np.minimum(0.5 * (candidate["duration"] + others.duration.to_numpy()), 0.25)[:, None]
    phase = np.abs((times[None, :] - others.t0.to_numpy()[:, None] + period / 2) % period - period / 2)
    hit = ((phase < slack).mean(1) >= 0.9) & (2 * slack[:, 0] / period[:, 0] < 0.25)
    found = others[hit].copy()
    dx = (found.ra - ra) * np.cos(np.radians(dec))
    found["arcmin"] = 60 * np.hypot(dx, found.dec - dec)
    # Rastgele bir (periyot, an) çiftinin çakışma olasılığı: an tutmalı ve periyot gözlem boyunca kaymamalı.
    # Bu uzaklığa kadar şansa beklenen çakışmaların toplamı yüzde birin altındaysa şans sayılmaz.
    everyone = 60 * np.hypot((others.ra - ra) * np.cos(np.radians(dec)), others.dec - dec).to_numpy()
    chance = (2 * slack[:, 0] / period[:, 0]) ** 2 / len(times)
    order = np.argsort(everyone)
    expected = np.cumsum(chance[order])[np.searchsorted(everyone[order], found.arcmin, side="right") - 1]
    return found[expected < 0.01].sort_values("arcmin").drop_duplicates("kepid")


def events(lc, period, t0, duration):
    """Her transitin ortalama derinliği, hatası ve ortası. Yalnızca en az yarısı ölçülmüş olanlar."""
    numbers = np.arange(np.ceil((lc.time[0] - t0) / period), np.floor((lc.time[-1] - t0) / period) + 1)
    rows = []
    for n in numbers:
        a, b = np.searchsorted(lc.time, t0 + n * period + np.array([-0.5, 0.5]) * duration)
        if (b - a) * EXPOSURE_DAYS < 0.5 * duration:
            continue
        weight = 1 / lc.error[a:b] ** 2
        rows.append((n, t0 + n * period, np.sum(weight * (1 - lc.flux[a:b])) / weight.sum(), weight.sum() ** -0.5))
    return pd.DataFrame(rows, columns=["n", "time", "depth", "error"])


def _mean(e):
    if not len(e):
        return np.nan, np.nan
    weight = 1 / e.error**2
    return (weight * e.depth).sum() / weight.sum(), weight.sum() ** -0.5


def checks(raw, lc, c):
    """Işık eğrisi yoklamaları. Anlamı README'de, eşikler `verdict` içinde."""
    e = events(lc, c["period"], c["t0"], c["duration"])
    out = {"transits": len(e)}
    if len(e) < 3:
        return out
    snr = e.depth / e.error
    depth, error = _mean(e)
    odd, even = _mean(e[e.n % 2 == 1]), _mean(e[e.n % 2 == 0])
    rest = e.drop(snr.idxmax())
    starts = lc.time[np.r_[True, np.diff(lc.segment) != 0]]
    ends = lc.time[np.r_[np.diff(lc.segment) != 0, True]]
    edge = np.minimum(np.abs(e.time.to_numpy()[:, None] - starts).min(1), np.abs(e.time.to_numpy()[:, None] - ends).min(1))
    out |= {
        "depth_ppm": 1e6 * depth, "snr_check": depth / error, "strongest_share": float(snr.max() / (depth / error)),
        "snr_without_best": float(np.divide(*_mean(rest))), "odd_even": abs(odd[0] - even[0]) / np.hypot(odd[1], even[1]),
        "near_gap": float((edge < 1.0).mean()),
    }
    # Temizlik ayarından bağımsızlık: her pencerede ayrı ayrı ölçülen sinyal/gürültü
    for window in (0.8, 1.25, 2.0, 3.0):
        flat = _flatten(raw, window, 4.0, 1.0, (0.3, 0.1))
        flat.error = flat.error * np.median(lc.error) / max(np.median(flat.error), 1e-12)
        found = events(flat, c["period"], c["t0"], c["duration"])
        out[f"snr_{window}"] = float(np.divide(*_mean(found))) if len(found) else np.nan
    return out


def verdict(row):
    """Elenme nedenleri. Boş liste: ışık eğrisi yoklamalarının hepsinden geçti."""
    reasons = []
    if row["transits"] < 3:
        return ["üçten az transit"]
    if row["strongest_share"] > 0.8 or row["snr_without_best"] < 5:
        reasons.append("sinyal tek bir çukura dayanıyor")
    if row["odd_even"] > 3:
        reasons.append("tek ve çift transitler farklı derinlikte")
    # Uzun transit kısa pencerede zaten zayıflar, o yüzden yalnızca transitten 6 kat uzun pencereler sayılır
    windows = [w for w in (0.8, 1.25, 2.0, 3.0) if w > 6 * row["duration"]] or [3.0]
    if min(row[f"snr_{w}"] for w in windows) < 0.6 * row["snr_check"]:
        reasons.append("temizlik ayarı değişince zayıflıyor")
    if row["near_gap"] > 0.5:
        reasons.append("transitlerin çoğu veri boşluğunun kenarında")
    return reasons


def _scrambled_best(job):
    star, first, count = job
    lc = native.clean(load_raw(star["kepid"]))
    best = []
    for i in range(first, first + count):
        found = native.light(scramble(lc, np.random.default_rng([SEED, int(star["kepid"]), 99, i])), star)
        best.append(max((c.score for c in found), default=-np.inf))
    return best


def false_alarm(pool, star, score, most, first=200, enough=8):
    """Yıldızın karıştırılmış eğrilerinin ne kadarı `score` puanını geçiyor? Oran ve deneme sayısı.

    Önce az sayıda denenir. Puanı geçen çıkmadıkça deneme `most` sayısına kadar artırılır, çünkü
    küçük bir olasılığı ölçmek çok deneme ister.
    """
    best, size = [], 25
    while len(best) < most and (len(best) < first or sum(b >= score for b in best) < enough):
        count = first if len(best) < first else min(len(best), most - len(best))
        jobs = [(star, len(best) + i, size) for i in range(0, count, size)]
        best += [b for piece in pool.map(_scrambled_best, jobs) for b in piece]
    return (1 + sum(b >= score for b in best)) / (1 + len(best)), len(best)


def neighbours(row, stars, count=60):
    """Aynı anlarda çevredeki yıldızlar da kararıyor mu? Kararıyorsa çukur teleskoptan geliyor demektir.

    En yakın `count` taranmış yıldızda aynı periyot ve anla ölçülen sinyal/gürültülerin ortancası, kendi
    hatasına bölünmüş halde. Sakin gökyüzünde 0 çevresinde, standart sapması 1 olan bir sayıdır.
    """
    here = stars[stars.kepid == row["kepid"]].iloc[0]
    away = np.hypot((stars.ra - here.ra) * np.cos(np.radians(here.dec)), stars.dec - here.dec)
    values = []
    for kepid in stars.kepid[away.sort_values().index[1:]]:
        if not raw_path(kepid).exists():
            continue
        e = events(native.clean(load_raw(kepid)), row["period"], row["t0"], row["duration"])
        if len(e) >= 2:
            values.append(np.divide(*_mean(e)))
        if len(values) == count:
            break
    return float(np.median(values) / (1.2533 * robust_sigma(np.array(values)) / np.sqrt(len(values))))


def gather(rows, stars, kind="found", limit=SCORE_LIMIT):
    """Taramadaki adaylar tablosu. kind: found, inverted veya scrambled."""
    table = []
    for row in rows:
        if not row["searchable"]:
            continue
        groups = row[kind] if kind == "scrambled" else [row[kind]]
        for copy, group in enumerate(groups):
            table += [{"kepid": row["kepid"], "copy": copy} | c for c in group if c["score"] > limit]
    table = pd.DataFrame(table)
    host = stars.set_index("kepid").loc[table.kepid].reset_index(drop=True)
    table["insolation"] = insolation_at(table.period, host)
    table["duration_ratio"] = table.duration / transit_duration(table.period, host)
    return table


def _check(job):
    c, star, known, (ra, dec) = job
    raw = load_raw(c["kepid"])
    lc = native.clean(raw)
    row = c | checks(raw, lc, c)
    reasons = verdict(row)
    match = same_star(lc, c, known)
    if match:
        row |= {"relation": match[0], "catalog": match[1].kind, "catalog_name": match[1].name}
    others = other_stars(c, known, ra, dec)
    if len(others):
        near = others.iloc[0]
        row |= {"other_star": f"{near['name']} ({near.kind})", "other_arcmin": near.arcmin}
        reasons.append("başka bir yıldızla aynı anda kararıyor")
    return row | {"reasons": "; ".join(reasons)}


def _check_inverted(job):
    """Ters eğrinin adayı, aynı yoklamalardan. Katalogla eşleşmesi beklenmez."""
    c, star, _, _ = job
    raw = flip_mended(load_raw(c["kepid"]))
    row = c | checks(raw, native.clean(raw), c)
    return row | {"reasons": "; ".join(verdict(row))}


def _look(job):
    """Ağ isteyen ve uzun süren yoklamalar, yalnızca katalogda olmayan ve öncekilerden geçen adaylar için."""
    row, stars = job
    reasons = [row["reasons"]] if row["reasons"] else []
    row["neighbours"] = neighbours(row, stars)
    if row["neighbours"] > 4:
        reasons.append("çevredeki yıldızlar da aynı anda kararıyor")
    where, _, _ = source(row["kepid"], row["period"], row["t0"], row["duration"])
    row |= {f"pixel_{k}": v for k, v in where.items()}
    # Hem 3 sigma (iki serbest sayıda ki-kare farkı 11,8) hem yarım pikselden, 2 yay saniyesinden uzak olmalı.
    if where["target_worse_by"] > 11.8 and where["offset"] > 2:
        reasons.append("kararan yıldız hedef değil")
    return row | {"reasons": "; ".join(reasons)}


def main():
    parser = argparse.ArgumentParser(description="Taramanın adaylarını inceler.")
    parser.add_argument("--scrambles", type=int, default=5000, help="yıldız başına en çok karıştırılmış eğri")
    args = parser.parse_args()
    stars, known = survey_stars(), known_table()
    stars = stars.merge(known_positions(), on="kepid", how="left")
    by_id = {star["kepid"]: star for star in stars.to_dict("records")}
    rows = read_rows(RESULTS / "survey.jsonl")
    with ProcessPoolExecutor() as pool:
        for kind in ("found", "inverted", "scrambled"):  # son ikisi aynı incelemeden geçen yanlış alarmlar
            table = gather(rows, stars, kind).to_dict("records")
            if kind != "scrambled":
                jobs = [(c, by_id[c["kepid"]], known, (by_id[c["kepid"]]["ra"], by_id[c["kepid"]]["dec"])) for c in table]
                table = list(pool.map(_check if kind == "found" else _check_inverted, jobs))
            table = pd.DataFrame(table)
            table.to_csv(RESULTS / f"candidates_{kind}.csv", index=False)
            print(kind, len(table), flush=True)
            if kind == "found":
                found = table
        left = found[(found.catalog.isna() | (found.catalog == "TCE")) & (found.reasons == "")]
        done = list(pool.map(_look, [(row, stars) for row in left.to_dict("records")]))
        for row in done:
            row["false_alarm"], row["scrambles"] = false_alarm(pool, by_id[row["kepid"]], row["score"], args.scrambles)
        pd.DataFrame(done, columns=None if done else left.columns).to_csv(RESULTS / "candidates_new.csv", index=False)


if __name__ == "__main__":
    main()
