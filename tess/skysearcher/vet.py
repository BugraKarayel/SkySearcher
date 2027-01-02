"""Adayları inceler: bilinenleri ayırır, kalanları sınavdan geçirir.

    python -m skysearcher.scan --all --limit 0   # önce tarama. Zayıf sinyaller teleskop kaynaklı anları bulmak için gerekir
    python -m skysearcher.vet                    # sonra inceleme, sonuç results/vetted.csv
    python -m skysearcher.vet --data data/new --input results/new_candidates.csv --out results/new_checked.csv   # ikinci tarama

Eşiği geçen ve ağın gezegene benzettiği sinyaller incelenir. Bilinen gezegen ve adaylar, ağ elemiş olsa da listede kalır.

Her aday için şunlara bakılır:
  known      : NASA'nın aday (TOI) ve gezegen listelerinde aynı sinyal var mı? `pipeline`: NASA'nın boru
               hattı (SPOC) bu sinyali daha önce işaretlemiş mi?
  neighbour  : en çok üç piksel ötedeki listemizdeki bir yıldızın bilinen sinyali mi? Işıkları aynı piksellere düşer.
  chance     : yıldızın kendi parçaları karıştırılınca bu kanıta (puan - noise) ne sıklıkta ulaşılıyor (ağı da geçerek)? Bilinen öteki gezegenlerin
               transitleri önce atılır, yoksa karışınca kendileri yüksek puan üretir. Yalnızca öteki sınavları
               geçen adaylar için hesaplanır: önce 100, bunu da geçenler için 1000 karıştırma.
  transits   : verisi olan transit sayısı. `own`: bunlardan, aynı yıldızın bilinen başka bir gezegeninin
               transitiyle çakışmayanlar. `alone`: başka yıldızlarda da olağandan çok çukur görülen anlara
               veya teleskobun titrediği bilinen günlere (SHAKY) düşmeyenler. O anlarda kaynak yıldız değil teleskoptur.
  strongest  : en güçlü transit çıkarılınca kalan sinyal/gürültü.
  odd_even   : tek ve çift numaralı transitlerin derinlik farkı (sigma). Çift yıldızda büyük olur.
  secondary  : yörüngenin geri kalanındaki en derin çukurun sinyal/gürültüsü. Bu ve önceki iki ölçü ile derinlik, yeni bir sinyalde bilinen öteki
               gezegenlerin transitleri atılmış eğriden alınır, yoksa güçlü bir gezegen kardeşini çift yıldız gibi gösterir. Periyotları
               aynıysa atılmaz: aday, ötekinin ikinci tutulması olabilir.
  siblings   : yıldızın bilinen öteki gezegenlerinin sayısı. Varsa ağın çift yıldız sınırı gevşetilir.
  binary, noise : derin öğrenme ağının cevapları (`network.py`). Bilinen öteki gezegenlerin transitleri önce atılır.
  at_edges   : veri boşluğunun kenarına düşen transitlerin oranı.
  verdict    : bu ölçülerden çıkan sonuç, nedeniyle birlikte (`judge` işlevi).
  offset     : ışığın azaldığı yer yıldızdan kaç açı saniyesi uzakta? `offset_sigma`: bu uzaklığın
               ölçüm hatasına oranı. TESS'in bir pikseli 21 açı saniyesidir, yani kararan yıldız komşu olabilir.
  elsewhere  : o yer, çukuru yapabilecek parlaklıktaki bir komşuya mı yıldızın kendisine mi uyuyor (`neighbours.py`)? Ağın çift yıldız
               cevabına eklenir ve toplam aynı sınırla karşılaştırılır. Yıldız Gaia'da bulunamadıysa boş kalır: bakılamadı demektir.
"""
import argparse
import io
import os
import re
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from . import native, neighbours, network
from .cases import DATA, load_raw, load_tables, scramble
from .catalog import MAST, file_url, get, query
from .evaluate import Candidate
from .lightcurve import BAD_QUALITY, EXPOSURE_DAYS, robust_sigma, without

RESULTS = DATA.parent / "results"
RATIOS = (1.0, 2.0, 0.5, 3.0, 1 / 3)


def same_signal(period, t0, hours, other_period, other_t0, start, end):
    """İki sinyal aynı mı? Periyotlar eşit veya basit bir katı olmalı, transitler de gözlem boyunca çakışmalı."""
    if np.isnan(other_period):  # tek transit: yalnızca anı karşılaştırılabilir
        return abs((other_t0 - t0 + period / 2) % period - period / 2) < max(0.1, hours / 24)
    for ratio in RATIOS:
        if abs(period * ratio / other_period - 1) > 0.01:
            continue
        # Seyrek sinyalin her transitine, sık sinyalin bir transiti denk gelmeli.
        (slow, first), (fast, anchor) = sorted(((period, t0), (other_period, other_t0)), reverse=True)
        centers = first + slow * np.arange(np.ceil((start - first) / slow), (end - first) / slow)
        off = np.abs((centers - anchor + fast / 2) % fast - fast / 2)
        if len(off) and np.median(off) < max(0.15, hours / 24):
            return True
    return False


def known_everywhere(signals):
    """Bilinen sinyaller ve NASA'nın listesinde periyodu henüz bilinmeyen, tek transitli adaylar (TOI)."""
    table = query("select tid,toi,pl_tranmid,pl_trandurh,pl_trandep,pl_rade from toi where pl_orbper is null")
    table.columns = ["tic", "name", "t0", "hours", "depth", "planet_radius"]
    table["name"], table["t0"], table["kind"] = "TOI-" + table.name.astype(str), table.t0 - 2457000.0, "candidate"
    return pd.concat([signals, table])


def neighbour_signals(star, stars, signals, reach=63.0):
    """`reach` açı saniyesinden (üç piksel) yakın öteki yıldızların bilinen sinyalleri."""
    east = (stars.ra - star["ra"]) * np.cos(np.radians(star["dec"]))
    near = np.hypot(east, stars.dec - star["dec"]) * 3600 < reach
    return signals[signals.tic.isin(stars.tic[near]) & (signals.tic != star["tic"])]


def pipeline_signals(tics, data=DATA):
    """SPOC'un bu yıldızlarda işaretlediği bütün sinyaller (TCE). Bir kez indirilir, setin tce.csv dosyasında saklanır."""
    path = data / "tce.csv"
    if not path.exists():
        names = re.findall(r'href="(tess[^"]+tcestats\.csv)"', get(f"{MAST}/catalogs/tce/").decode())
        columns = ["ticid", "tce_period", "tce_time0bt", "tce_duration", "tce_depth", "tce_model_snr", "sectors"]
        with ThreadPoolExecutor(4) as pool:
            tables = pool.map(lambda n: pd.read_csv(io.BytesIO(get(f"{MAST}/catalogs/tce/{n}")), comment="#", usecols=columns), names)
            stars = set(load_tables(data)[0].tic)
            pd.concat(t[t.ticid.isin(stars)] for t in tables).to_csv(path, index=False)
    table = pd.read_csv(path)
    return table[table.ticid.isin(tics)]


def flux_tests(lc, c, others=(), busy=frozenset()):
    """Temizlenmiş eğride tek tek transitlere bakar. `others`: yıldızın bilinen diğer gezegenleri."""
    hours, period, t0 = c["hours"], c["period"], c["t0"]
    number = np.round((lc.time - t0) / period).astype(int)
    phase = lc.time - t0 - number * period
    half = hours / 48
    inside = np.abs(phase) <= half + EXPOSURE_DAYS / 2
    weight = 1 / lc.error**2
    events, at = np.unique(number[inside], return_inverse=True)
    total = np.bincount(at, weight[inside])
    depth = np.bincount(at, (weight * (1 - lc.flux))[inside]) / total
    full = total > 0.3 * np.median(total)
    events, total, depth = events[full], total[full], depth[full]
    mean = np.average(depth, weights=total)
    snr = depth * np.sqrt(total)
    strongest = np.argmax(snr)
    rest = np.arange(len(events)) != strongest
    odd = events % 2 == 1
    odd_even = np.nan
    if 0 < odd.sum() < len(events):
        a, b = (np.average(depth[k], weights=total[k]) for k in (odd, ~odd))
        odd_even = abs(a - b) / np.sqrt(1 / total[odd].sum() + 1 / total[~odd].sum())
    edges = np.flatnonzero(np.diff(lc.time) > 0.3)
    walls = np.r_[lc.time[0], lc.time[edges], lc.time[edges + 1], lc.time[-1]]
    centers = t0 + events * period
    near = np.min(np.abs(centers[:, None] - walls[None, :]), axis=1) < 2 * hours / 24

    own = np.ones(len(events), bool)
    for other in others:
        away = np.abs((centers - other.t0 + other.period / 2) % other.period - other.period / 2)
        own &= away > (hours + other.hours) / 48 + 0.03
    alone = own & np.array([int(t / STEP) not in busy and not any(a < t < b for a, b in SHAKY) for t in centers])

    # Bütün evrelerdeki en derin ikinci çukur
    bins = max(20, int(period * 24 / hours * 2))
    place = ((phase / period + 0.5) * bins).astype(int) % bins
    w, d = np.bincount(place, weight, bins), np.bincount(place, weight * (1 - lc.flux), bins)
    w, d = w + np.roll(w, -1), d + np.roll(d, -1)
    away = np.abs((np.arange(bins) + 1) / bins - 0.5) * period > 1.5 * hours / 24
    usable = away & (w > 0.3 * np.median(w[w > 0]))
    return dict(
        transits=len(events), own=int(own.sum()), alone=int(alone.sum()), depth=1e6 * mean, odd_even=odd_even, at_edges=near.mean(),
        strongest=np.sum((depth * total)[rest]) / np.sqrt(total[rest].sum()) if rest.any() else 0,
        secondary=np.max(d[usable] / np.sqrt(w[usable])) if usable.any() else np.nan,
    )


STEP = 0.1  # gün
SHAKY = ((1347.0, 1350.0),)  # 1. sektörde teleskobun yön tutuşunun bozulduğu günler, BTJD (arXiv:1812.05881)


def busy_moments(found, sigma=4.0, data=DATA):
    """Birçok yıldızda aynı anda çukur görülen anlar (saçılan ışık, titreşim). STEP günlük dilimlerin numaraları.

    Bütün yıldızların zayıf sinyalleri kullanılır. Bir dilimde beklenen çukur sayısı, o anda verisi olan
    yıldız sayısıyla orantılıdır.
    """
    watched, dips = Counter(), Counter()
    for tic, rows in found.groupby("tic"):
        lc = load_raw(tic, data)
        watched.update(np.unique((lc.time / STEP).astype(int)).tolist())
        for c in rows.itertuples():
            centers = c.t0 + np.unique(np.round((lc.time - c.t0) / c.period)) * c.period
            seen = np.searchsorted(lc.time, centers + c.hours / 48) > np.searchsorted(lc.time, centers - c.hours / 48)
            dips.update((centers[seen] / STEP).astype(int).tolist())
    rate = dips.total() / watched.total()
    return {i for i, n in dips.items() if n >= 5 and n - rate * watched[i] > sigma * np.sqrt(max(1, rate * watched[i]))}


def chance(lc, star, evidence, rounds, siblings=0):
    """Karıştırılmış eğrilerde bu kanıta (puan - noise) ulaşıp ağı da geçme oranı. Sıfır çıkarsa gerçek oran kabaca 3/rounds'tan küçüktür.

    `lc`, yıldızın bilinen öteki gezegenlerinden arındırılmış olmalı (`without`).
    """
    count = 0
    for i in range(rounds):
        mixed = scramble(lc, np.random.default_rng([int(star["tic"]), i]))
        found = network.judged(mixed, star, native.light(mixed, star))
        count += any(network.accepted(c, siblings, evidence=min(evidence, network.EVIDENCE_LIMIT)) and c.score - c.noise >= evidence for c in found)
    return count / rounds


def _sector_offset(content, c, table):
    """Bir sektörde, transit sırasında ışık merkezinin kaymasından sinyalin geldiği yer (açı saniyesi) ve hatası.

    Yanında, yıldızın kendisi ve komşuları kararsaydı aynı ölçümün vereceği yerler ve ışıklarının yıldızınkine oranı: açıklığın kenarındaki
    bir yıldızın ışığının yalnızca bir bölümü toplanır, merkezi de içeri kaymış görünür.
    """
    from astropy.io import fits
    from astropy.wcs import WCS
    from scipy.ndimage import median_filter

    with fits.open(io.BytesIO(content)) as hdu:
        head, data, mask, aperture = hdu[0].header, hdu[1].data, hdu[2].header, (hdu[2].data & 2) > 0  # toplanan pikseller
        crowd = hdu[1].header.get("CROWDSAP") or 1.0
        time = np.asarray(data["TIME"], float)
        good = ((np.asarray(data["QUALITY"]) & BAD_QUALITY) == 0) & np.isfinite(time)
        flux, x, y = (np.asarray(data[n], float) for n in ("SAP_FLUX", "MOM_CENTR1", "MOM_CENTR2"))
        px, py = (np.nan_to_num(np.asarray(data[n], float)) for n in ("POS_CORR1", "POS_CORR2"))
    good &= np.isfinite(flux) & np.isfinite(x) & np.isfinite(y)
    time, flux, x, y = time[good], flux[good], (x - px)[good], (y - py)[good]
    phase = np.abs((time - c["t0"] + c["period"] / 2) % c["period"] - c["period"] / 2) * 24
    inside, around = phase < 0.45 * c["hours"], (phase > 0.75 * c["hours"]) & (phase < 0.75 * c["hours"] + 4)
    hour = max(2, round(1 / 24 / np.median(np.diff(time)))) if len(time) > 1 else 30  # bir saatteki ölçüm sayısı
    if inside.sum() < 0.3 * c["hours"] * hour or around.sum() < 2 * hour:
        return None
    wide = 24 * hour + 1  # bir gün: yıldızın dönmesi ve uzay aracının yavaş kayması çıkarılır, transit kalır
    shift, error = [], []
    for column in (x, y):
        rest = column - median_filter(column, wide)
        shift.append(np.median(rest[inside]) - np.median(rest[around]))
        block = rest[: len(rest) // hour * hour].reshape(-1, hour).mean(1)  # bir saatlik ortalamaların dağılımı
        error.append(robust_sigma(block) * np.sqrt(hour / inside.sum() + hour / around.sum()) * 1.25)
    depth = c["depth"] * 1e-6 * crowd  # açıklığın toplam ışığındaki azalma
    wcs = WCS(mask)
    years = (np.median(time) + 2457000 - 2451545) / 365.25
    motion = np.array([head.get("PMRA") or 0, head.get("PMDEC") or 0]) / 1000  # açı saniyesi/yıl
    dec = head["DEC_OBJ"] + motion[1] * years / 3600
    ra = head["RA_OBJ"] + motion[0] * years / 3600 / np.cos(np.radians(dec))
    corner = mask["CRVAL1P"], mask["CRVAL2P"]
    pixel = np.array([float(v) for v in wcs.all_world2pix(ra, dec, 0)])
    target = pixel + corner
    source = [np.median(v) - s * (1 - depth) / depth for v, s in zip((x, y), shift)]
    scale = wcs.pixel_scale_matrix * 3600  # pikselden gökyüzüne (doğu, kuzey)
    offset = scale @ (np.array(source) - target)
    spread = np.sqrt((scale**2) @ (np.array(error) / depth) ** 2)
    near, light = neighbours.around(c["tic"], 2000 + years, motion, table)
    share, center = neighbours.collected(pixel + np.concatenate([[[0, 0]], np.linalg.solve(scale, near.T).T]), aperture)
    return offset, spread, (center - pixel) @ scale.T, np.concatenate([[1], light]) * share / max(share[0], 1e-12)


UNSEEN = dict(offset=np.nan, offset_error=np.nan, offset_sigma=np.nan, elsewhere=np.nan)  # ölçülemeyen yer kimseyi elemez


def centroid(c, files, table=neighbours.TABLE):
    """Bütün sektörlerin ağırlıklı ortalaması: uzaklık (açı saniyesi), kaç sigma olduğu ve bir komşuya uyup uymadığı."""
    tic = c["tic"]
    rows = files[files.tic == tic]
    with ThreadPoolExecutor(8) as pool:
        found = [r for r in pool.map(lambda r: _sector_offset(get(file_url(tic, r.sector, r.start, r.code)), c, table), rows.itertuples()) if r]
    if not found:
        return UNSEEN
    offset, spread, centers, ratio = (np.array(v) for v in zip(*found))
    spread = np.hypot(spread, 1.0)  # yıldızın konumundaki ve açıklıktaki küçük kaymalar için pay
    weight = 1 / spread**2
    mean, error = (offset * weight).sum(0) / weight.sum(0), np.sqrt(1 / weight.sum(0))
    if len(found) > 2:  # sektörler birbirinden hatalarından fazla ayrılıyorsa hata büyütülür
        error = error * np.sqrt(np.maximum(1, (((offset - mean) / spread) ** 2).sum(0) / (len(found) - 1)))
    distance = np.hypot(*mean)
    return dict(
        offset=distance, offset_error=np.hypot(*error) / np.sqrt(2), offset_sigma=np.hypot(*(mean / error)),
        elsewhere=neighbours.elsewhere(offset, weight, error, centers, ratio, c["depth"] * 1e-6) if neighbours.checked(tic, table) else np.nan,
    )


NEW = "zayıf yeni sinyal"


def judge(c, evidence=network.EVIDENCE_LIMIT):
    """Adayın durumu. İlk takılan sınav yazılır. `evidence`: kanıt sınırı (`hosts.py` kendininkini verir)."""
    if c["known"]:
        return {"planet": "bilinen gezegen", "candidate": "bilinen aday"}.get(c["known_kind"], "bilinen sahte")
    limit = network.BINARY_LIMIT + network.SIBLING * (c["siblings"] > 0)
    checks = (
        (c["neighbour"], "komşu yıldızın bilinen sinyali"),
        (c["own"] < 3, "bilinen gezegenin transitleri"),
        (c["alone"] < 3, "aynı anda başka yıldızlarda da çukur var"),
        (c["binary"] <= limit < c["binary"] + c["elsewhere"], "ışık komşu yıldızdan azalıyor olabilir"),
        (c["odd_even"] > 3, "tek ve çift transitler farklı derinlikte"),
        (c["secondary"] > max(6, 0.6 * c["snr"]), "başka evrelerde de benzer çukur var"),
        (c["binary"] > limit, "ağa göre çift yıldıza benziyor"),
        (c["score"] - c["noise"] <= evidence, "ağa göre gürültüye benziyor"),
        (c["at_edges"] >= 0.5, "transitler veri boşluklarının kenarında"),
        (c["strongest"] < 5, "sinyali tek bir transit taşıyor"),
        (c["chance"] > 0.01, "gürültü de bu puanı verebiliyor"),
    )
    return next((reason for failed, reason in checks if failed), NEW)


def _examine(job):
    c, star, signals, nearby, events, files, rounds, busy, data = job
    raw = load_raw(star["tic"], data)
    lc = native.clean(raw)
    span = lc.time[0], lc.time[-1]
    match = next((s for _, s in signals.iterrows() if same_signal(c["period"], c["t0"], c["hours"], s.period, s.t0, *span)), None)
    others = [s for _, s in signals.iterrows() if s is not match and s.period > 0]
    others = [s for s in others if match is None or s["name"] != match["name"]]
    row = dict(c) | flux_tests(lc, c, others, busy)
    row["known"], row["known_kind"] = ("", "") if match is None else (match["name"], match.kind)
    row["siblings"] = len({s["name"] for s in others if s.kind == "planet"})
    row["neighbour"] = next((s["name"] for _, s in nearby.iterrows() if same_signal(c["period"], c["t0"], c["hours"], s.period, s.t0, *span)), "")
    row["pipeline"] = sum(same_signal(c["period"], c["t0"], c["hours"], e.tce_period, e.tce_time0bt, *span) for e in events.itertuples())
    row |= {k: star[k] for k in ("teff", "tessmag", "sectors")} | {"star_radius": star["radius"]}
    alone = native.clean(without(raw, others)) if others else lc
    if others:
        again = Candidate(c["score"], c["period"], c["t0"], c["hours"] / 24, c["snr"])
        row["binary"], row["noise"] = network.ask(alone, again, star)
    # Periyodu bilinen bir sinyalinkiyle aynı olan aday, onun ikinci tutulması olabilir: o sinyal atılırsa bu görülmez
    eclipse = any(abs(c["period"] / s.period - 1) < 0.003 for s in others)
    if others and match is None and not eclipse and row["own"] >= 3:  # üçten azında geriye ölçülecek transit kalmayabilir, aday zaten elenir
        row |= {k: v for k, v in flux_tests(alone, c).items() if k in ("depth", "odd_even", "strongest", "secondary")}
    row |= UNSEEN | {"chance": np.nan}
    if row["known"] or judge(row) == NEW:  # yavaş adım: yıldızın bütün dosyaları indirilir
        row |= centroid(row, files, data / "neighbours.npz")
    for count in (rounds, 10 * rounds):
        if count and judge(row) == NEW:
            row["chance"] = chance(alone, star, row["score"] - row["noise"], count, row["siblings"])
    return row | {"verdict": judge(row)}


def main():
    parser = argparse.ArgumentParser(description="Adayları inceler.")
    parser.add_argument("--rounds", type=int, default=100, help="şans olasılığı için karıştırma sayısı. Son kalanlarda 10 katı kullanılır")
    parser.add_argument("--limit", type=float, default=network.SCORE_LIMIT, help="incelenecek en düşük puan")
    parser.add_argument("--data", type=Path, default=DATA, help="başka bir yıldız setinin klasörü, örneğin data/new")
    parser.add_argument("--input", default=RESULTS / "candidates.csv")
    parser.add_argument("--out", default=RESULTS / "vetted.csv")
    args = parser.parse_args()
    found = pd.read_csv(args.input)
    busy = busy_moments(found, data=args.data)
    stars, signals = load_tables(args.data)
    stars, signals = stars.set_index("tic", drop=False), known_everywhere(signals)
    # Ağın elediği sinyaller incelenmez. Bilinen bir gezegeni elediyse o yine de listede görünsün diye bilinen sinyali olan yıldızlar kalır.
    wanted = (found.score > args.limit) & (network.accepted(found) | found.tic.isin(signals.tic))
    found = found[wanted].sort_values("score", ascending=False)
    files, events = pd.read_csv(args.data / "files.csv"), pipeline_signals(found.tic, args.data)
    jobs = [
        (c, stars.loc[c["tic"]].to_dict(), signals[signals.tic == c["tic"]],
         neighbour_signals(stars.loc[c["tic"]], stars, signals), events[events.ticid == c["tic"]],
         files[files.tic == c["tic"]], args.rounds, busy, args.data)
        for c in found.to_dict("records")
    ]
    rows = []
    with ProcessPoolExecutor(os.cpu_count()) as pool:
        for i, row in enumerate(pool.map(_examine, jobs), 1):
            rows.append(row)
            if i % 10 == 0 or i == len(jobs):
                print(f"{i}/{len(jobs)} aday incelendi", flush=True)
    table = pd.DataFrame(rows)
    table = table[(table.known != "") | network.accepted(table, table.siblings)]
    table.to_csv(args.out, index=False, float_format="%.7g")
    print(table.verdict.value_counts().to_string())


if __name__ == "__main__":
    main()
