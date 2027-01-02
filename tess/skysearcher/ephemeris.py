"""Zayıf sinyallerin periyodunu ve geçiş anını hatalarıyla ölçer, gelecekteki geçişleri listeler.

    python -m skysearcher.ephemeris                                # bugünden sonraki 30 günün geçişleri
    python -m skysearcher.ephemeris --tic 189017508 --from 2027-07-01 --days 60
    python -m skysearcher.ephemeris --lat 37 --lon 30.5            # yalnızca bu yerden gece ve 30 derecenin üstünde görülenler
    python -m skysearcher.ephemeris --refit                        # ölçümü yeniler, sonuç results/ephemerides.csv
    python -m skysearcher.ephemeris --check                        # bilinen ve yapay gezegenlerde sınar, sonuç results/ephemeris_check.csv ve
                                                                   # results/ephemeris_injected.csv

Listedeki sinyaller DOĞRULANMAMIŞTIR: incelemeyi "zayıf yeni sinyal" olarak geçtiler, çoğu gürültü olabilir. Tahmin, sinyal gerçekse geçişin ne zaman
olacağını söyler, geçişin olacağını söylemez. Tahmin ve yer süzgeci için internet veya ışık eğrisi gerekmez. --refit eksik eğrileri indirir.

Ölçüm: yıldızın bilinen öteki sinyalleri atılır (`hosts.py`). Geçiş, kenarları bir ölçüm adımı kadar eğik bir kutudur, süresi taramanın bulduğudur.
Periyot ve an birlikte denenir, derinlik her denemede yeniden uydurulur. Hatalar bu olasılık yüzeyinin dağılımıdır.

results/ephemerides.csv:
  period, t0   : periyot (gün) ve geçişin ortası (BTJD = BJD_TDB - 2457000). `t0`, gözlemlerin ortasına yakındır: iki hata orada az bağlıdır.
  period_error, t0_error, covariance : 1 sigma hatalar (gün) ve ortak değişimleri (gün²). n geçiş sonraki anın hatası:
                 sqrt(t0_error² + n² period_error² + 2 n covariance)
  depth        : kutunun dibindeki derinlik (ppm). Eğik kenarları da ortalamaya katan vetted.csv'deki değerden biraz büyük çıkar.
  transits, last : ölçülen geçiş sayısı ve ölçülen son geçiş (BTJD).
  rival_period : verinin başka yerinde en iyi ikinci periyot. `rival_gap`: seçilenden ne kadar kötü (ki-kare farkı).
  note         : boş değilse hatalara güvenme, gerçek belirsizlik daha büyüktür (`doubts`):
    "periyot belirsiz"     rival_gap 9'dan (3 sigma) küçük. Hatalar yalnızca `period` doğruysa geçerli, geçişlerin bir bölümü hiç olmayabilir.
    "birden çok an uyuyor" seçilen periyodun yakınında ayrı bir tepe daha var.
    "aralık dar"           olasılık, denenen aralığın kenarına taşıyor.
    "az geçiş"             dörtten az geçiş ölçüldü.
"""
import argparse
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from astropy import units
from astropy.constants import c as LIGHT_SPEED
from astropy.coordinates import AltAz, EarthLocation, SkyCoord, get_body_barycentric, get_sun
from astropy.time import Time
from astropy.utils import iers
from astropy.utils.exceptions import AstropyWarning
from numba import njit
from scipy.ndimage import label

from . import native, network
from .cases import DATA, load_raw, load_tables, raw_path, transit_model
from .catalog import query
from .hosts import masked, refine
from .light import _snr, cumulative, regular_grid
from .lightcurve import EXPOSURE_DAYS, LightCurve, without
from .vet import NEW, RESULTS, same_signal

TABLE = RESULTS / "ephemerides.csv"
SETS = ((DATA, RESULTS / "vetted.csv"), (DATA / "new", RESULTS / "new_vetted.csv"))
STEPS = 121  # periyotta ve anda denenen değer sayısı
CLOSE = 9.0  # ki-kare farkı, 3 sigma
RIVALS = (1 / 3.2, 10.0)  # öteki periyotlar bu katlar arasında aranır
FEW = 4
ALTITUDE, NIGHT = 30.0, -12.0  # derece: yıldızın en az, Güneş'in en çok yüksekliği
REFERENCE = 4600.0  # BTJD, Temmuz 2027: bilinen gezegenlerde tahminlerin karşılaştırıldığı an
BTJD = 2457000.0


def _surface(time, dip, weight, number, middle, period, hours, shifts, drifts):
    """Her (periyot farkı, an farkı) için derinliği en iyi seçilmiş kutunun ki-kare kazancı, derinliği ve ağırlığı."""
    outer, inner = hours / 48 + EXPOSURE_DAYS / 2, max(hours / 48 - EXPOSURE_DAYS / 2, hours / 240)
    gain, depth, total = (np.zeros((len(drifts), len(shifts))) for _ in range(3))
    for i, drift in enumerate(drifts):
        away = np.abs(time - middle - number * (period + drift) - shifts[:, None])
        box = np.clip((outer - away) / (outer - inner), 0, 1)
        total[i] = np.maximum(box**2 @ weight, 1e-9)
        depth[i] = box @ (weight * dip) / total[i]
        gain[i] = np.where(depth[i] > 0, depth[i] ** 2 * total[i], 0)
    return gain, depth, total


def fit(lc, period, t0, hours):
    """Periyot, an ve derinlik, hatalarıyla. `lc` temizlenmiş, öteki gezegenlerden arındırılmış eğridir."""
    reach = max(1.0, 0.75 * hours) / 24
    number = np.round((lc.time - t0) / period)
    away = np.abs(lc.time - t0 - number * period)
    near = away < hours / 48 + EXPOSURE_DAYS + 2.5 * reach  # periyot ve an birlikte en çok iki `reach` kaydırır
    inside = away[near] < hours / 48 + EXPOSURE_DAYS / 2
    time, number, dip, weight = lc.time[near], number[near], 1 - lc.flux[near], 1 / lc.error[near] ** 2
    center = np.round(np.average(number[inside], weights=weight[inside]))
    number, middle = number - center, t0 + center * period
    far = max(1.0, np.abs(number[inside]).max())
    shifts, drifts = (np.linspace(-r, r, STEPS) for r in (reach, reach / far))
    for turn in range(3):  # ilk tur bütün aralığa bakar, sonrakiler tepeye yaklaşır
        gain, depth, total = _surface(time, dip, weight, number, middle, period, hours, shifts, drifts)
        if turn == 0:
            likely = gain > gain.max() - CLOSE
            lobes = label(likely, np.ones((3, 3)))[1]
            edge = bool(likely[[0, -1]].any() or likely[:, [0, -1]].any())
        chance = np.exp((gain - gain.max()) / 2)
        chance /= chance.sum()
        d, s = chance.sum(1) @ drifts, chance.sum(0) @ shifts
        covariance = float((drifts - d) @ chance @ (shifts - s))
        errors = np.sqrt([chance.sum(1) @ (drifts - d) ** 2, chance.sum(0) @ (shifts - s) ** 2])
        if turn < 2:
            shifts, drifts = (
                np.linspace(max(v[0], m - 6 * e), min(v[-1], m + 6 * e), STEPS) for v, m, e in ((shifts, s, errors[1]), (drifts, d, errors[0]))
            )
    best = np.unravel_index(gain.argmax(), gain.shape)
    seen = np.unique(number[inside])
    return dict(
        period=period + d, period_error=errors[0], t0=middle + s, t0_error=errors[1], covariance=covariance, hours=hours,
        depth=1e6 * depth[best], depth_error=1e6 / np.sqrt(total[best]), snr=np.sqrt(gain.max()), transits=len(seen),
        last=middle + s + seen.max() * (period + d), lobes=lobes, edge=edge,
    )


@njit(cache=True)
def _compare(dips, weights, first, width, anchors, trials, period, gap):
    """Seçilen periyodun ve başka periyotların en iyisi: (sinyal/gürültü)², ikincide periyot da. Birimler ölçüm adımı, `gap`: göreli uzaklık."""
    own, best, found = 0.0, 0.0, 0.0
    for trial in trials:
        near = abs(trial / period - 1) < gap
        for anchor in anchors:
            for shift in (-0.3, 0.0, 0.3):
                snr = _snr(dips, weights, trial, (first + anchor * period + shift * width) % trial, width)
                if near:
                    own = max(own, snr * abs(snr))
                elif snr * abs(snr) > best:
                    best, found = snr * snr, trial
    return own, best, found


def rival(lc, e):
    """Veriye neredeyse aynı derecede uyan başka bir periyot var mı? En iyisi ve seçilenden ki-kare farkı.

    Öteki periyotlar en güçlü geçişten (periyodun iki ve üç katı için onun iki komşusundan da) geçmek zorundadır.
    """
    dips, weights = (cumulative(v) for v in regular_grid(lc))
    width, period = max(2, round(e["hours"] / 24 / EXPOSURE_DAYS)), e["period"] / EXPOSURE_DAYS
    first = (e["t0"] - e["hours"] / 48 - lc.time[0]) / EXPOSURE_DAYS
    first -= np.floor(first / period) * period
    at = np.rint(first + period * np.arange((len(dips) - 1 - width - first) // period + 1)).astype(int)
    weight = weights[at + width] - weights[at]
    strongest = np.argmax(np.where(weight > 0, dips[at + width] - dips[at], 0) / np.sqrt(np.maximum(weight, 1e-9)))
    step = 0.5 * width / len(dips)
    trials = period * np.exp(np.arange(*np.log(RIVALS), step))
    gap = 2 * max(width, 6) / len(dips)
    everywhere = _compare(dips, weights, first, width, np.array([float(strongest)]), trials, period, gap)
    multiples = _compare(dips, weights, first, width, strongest + np.arange(3.0), period * np.array([0.5, 1, 2, 3]), period, gap)
    own, (best, found) = max(everywhere[0], multiples[0]), max(everywhere[1:], multiples[1:])
    return dict(rival_period=found * EXPOSURE_DAYS, rival_gap=own - best)


def doubts(e):
    """Hatalara neden güvenilmeyeceği. Boşsa bilinen bir neden yok."""
    checks = (
        (e["rival_gap"] < CLOSE, "periyot belirsiz"),
        (e["lobes"] > 1, "birden çok an uyuyor"),
        (e["edge"], "aralık dar"),
        (e["transits"] < FEW, "az geçiş"),
    )
    return ", ".join(text for failed, text in checks if failed)


def predict(e, number):
    """`number` geçiş sonraki an (BTJD) ve 1 sigma hatası (gün)."""
    variance = e["t0_error"] ** 2 + number**2 * e["period_error"] ** 2 + 2 * number * e["covariance"]
    return e["t0"] + number * e["period"], np.sqrt(np.maximum(variance, 0))


def nearest(e, when):
    """Verilen ana en yakın geçiş."""
    return predict(e, np.round((when - e["t0"]) / e["period"]))


def _is_same(c, s, span):
    """Bilinen `s`, ölçülen sinyalin kendisi mi? Katalogda periyodu gerçeğinin katı olarak duran eski bir kayıt da öyle sayılır."""
    if same_signal(c.period, c.t0, c.hours, s.period, s.t0, *span):
        return True
    ratio, away = s.period / c.period, abs((s.t0 - c.t0 + c.period / 2) % c.period - c.period / 2)
    return ratio > 1.5 and abs(ratio / round(ratio) - 1) < 0.001 and away < max(0.15, c.hours / 24)


def measure(c, star, signals, data):
    """Bir sinyalin `fit` ve `rival` sonucu. Yıldızın aynı sinyal olmayan bütün bilinen sinyalleri önce atılır."""
    raw = load_raw(star["tic"], data)
    span = raw.time[0], raw.time[-1]
    known = signals[(signals.tic == star["tic"]) & (signals.period > 0)]
    same = {s.name for s in known.itertuples(index=False) if _is_same(c, s, span)}
    others = known[~known.name.isin(same)]
    lc = masked(raw, refine(raw, star, others))[0] if len(others) else native.clean(raw)
    e = fit(lc, c.period, c.t0, c.hours)
    e |= rival(lc, e)
    return e | {"note": doubts(e)}


def _measure_all(wanted):
    """Seçilen sinyallerin ölçümü: (incelemedeki satır, yıldız, sonuç). Eksik eğriler indirilir."""
    from .prepare import download

    for data, path in SETS:
        found = pd.read_csv(path)
        found = found[wanted(found)]
        stars, signals = load_tables(data)
        stars = stars[stars.tic.isin(found.tic)]
        if not all(raw_path(tic, data).exists() for tic in stars.tic):
            download(stars, data)
        stars = stars.set_index("tic", drop=False)
        for c in found.itertuples():
            yield c, stars.loc[c.tic].to_dict(), measure(c, stars.loc[c.tic].to_dict(), signals, data)


def refit(path=TABLE):
    columns = ["period", "period_error", "t0", "t0_error", "covariance", "hours", "depth", "depth_error", "snr", "transits", "last",
               "rival_period", "rival_gap", "note"]
    rows = [
        {k: star[k] for k in ("tic", "ra", "dec", "tessmag")} | {"score": c.score} | {k: e[k] for k in columns}
        for c, star, e in _measure_all(lambda found: found.verdict == NEW)
    ]
    table = pd.DataFrame(rows).sort_values("score", ascending=False)
    table.to_csv(path, index=False, float_format="%.10g")
    late = np.array([24 * nearest(e, REFERENCE)[1] for e in table.to_dict("records")])
    print(f"{len(table)} sinyal ölçüldü: {path}")
    print(f"Temmuz 2027'de 1 sigma zamanlama hatası: ortanca {np.median(late):.2f} saat, en az {late.min():.2f}, en çok {late.max():.2f}")
    print(f"{(table.note != '').sum()} sinyalde bu hatalara güvenilmez:")
    print(table.note[table.note != ""].value_counts().to_string())


def _report(name, pull):
    """`pull`: gerçek değerden fark / yazılan hata. Hatalar doğruysa karekök ortalaması 1 olur ve %68'i 1'in, %95'i 2'nin altında kalır."""
    size = pull.abs()
    print(f"{name}: {len(pull)} gezegen, fark / hata {np.sqrt((pull**2).mean()):.2f} (karekök ortalama), 1 sigma içinde {(size < 1).sum()}, "
          f"2 sigma içinde {(size < 2).sum()}, en uzağı {size.max():.1f} sigma")


def check(path=RESULTS / "ephemeris_check.csv", worst=0.5):
    """Bilinen gezegenlerin Temmuz 2027 tahminini NASA'nın `ps` tablosuyla karşılaştırır.

    Bir gezegenin birçok yayınından o tarihteki hatası en küçük olan alınır. O hata `worst` saatten büyükse gezegen kullanılmaz. Yayınların bir
    bölümü aynı TESS ölçümlerini kullanır, yani bu tam bağımsız bir sınama değildir.
    """
    nasa = query("select tic_id,pl_name,pl_orbper,pl_orbpererr1,pl_tranmid,pl_tranmiderr1 from ps where tran_flag=1 and "
                 "pl_tranmiderr1 is not null and pl_orbpererr1 is not null and tic_id is not null")
    nasa.columns = ["tic", "name", "period", "period_error", "t0", "t0_error"]
    nasa["tic"], nasa["t0"], nasa["covariance"] = pd.to_numeric(nasa.tic.str[4:], errors="coerce"), nasa.t0 - BTJD, 0.0
    nasa["late"] = 24 * nearest(nasa, REFERENCE)[1]
    nasa, rows = nasa[nasa.late < worst].sort_values("late"), []
    for c, star, e in _measure_all(lambda found: (found.known_kind == "planet") & found.tic.isin(nasa.tic)):
        match = nasa[(nasa.tic == c.tic) & ((nasa.period / c.period - 1).abs() < 0.002)]
        if not len(match):
            continue
        n = match.iloc[0]
        center, error = nearest(e, REFERENCE)

        def off(when):
            return 24 * ((when - n.t0 + n.period / 2) % n.period - n.period / 2)

        rows.append(dict(
            tic=c.tic, name=n["name"], period=e["period"], score=c.score, transits=e["transits"], error_hours=24 * error, nasa_error_hours=n.late,
            difference_hours=off(center), unrefined_hours=off(c.t0 + np.round((REFERENCE - c.t0) / c.period) * c.period),
            pull=off(center) / np.hypot(24 * error, n.late), rival_gap=e["rival_gap"], note=e["note"],
        ))
    table = pd.DataFrame(rows)
    table.to_csv(path, index=False, float_format="%.5g")
    print(f"{len(table)} bilinen gezegen: {path}")
    _report("hepsi", table.pull)
    new, old = table.difference_hours.abs().median(), table.unrefined_hours.abs().median()
    print(f"NASA'dan fark, ortanca: {new:.3f} saat (taramanın yazdığı değerlerle {old:.3f})")
    print(f"Uyarı alan: {(table.note != '').sum()}")


def check_injected(path=RESULTS / "ephemeris_injected.csv", each=4, seed=5):
    """Bilinen gezegenler güçlü, listedeki sinyaller zayıftır. Bu yüzden aynı yıldızların ham eğrilerine benzer yapay geçişler de eklenir.

    Ölçüm gerçek değerlerden değil, değişmemiş aramanın bulduğu yerden başlar. Yoksa zayıf sinyalde fark olduğundan küçük çıkar: an yalnızca
    başlangıcın yakınında aranıyor. Puan sınırını geçmeyenler atlanır. Arama yanlış periyodu (örneğin iki katını) seçtiyse `pull` boş kalır.
    """
    rng, rows = np.random.default_rng(seed), []
    for data, table in SETS:
        found = pd.read_csv(table)
        stars, signals = load_tables(data)
        stars = stars.set_index("tic", drop=False)
        for c in found[found.verdict == NEW].itertuples():
            star, known = stars.loc[c.tic].to_dict(), signals[(signals.tic == c.tic) & (signals.period > 0)]
            raw = without(load_raw(c.tic, data), known.itertuples())
            for _ in range(each):
                period, radius = c.period * rng.uniform(0.7, 1.4), c.radius * rng.uniform(0.9, 1.4)
                t0 = raw.time[0] + rng.uniform(0, period)
                model, _ = transit_model(raw.time, star, period, t0, radius, rng.uniform(0, 0.7))
                lc = native.clean(LightCurve(raw.time, raw.flux * model, raw.segment))
                s = next((s for s in network.judged(lc, star, native.light(lc, star)) if s.score > network.SCORE_LIMIT
                          and same_signal(s.period, s.t0, s.hours, period, t0, lc.time[0], lc.time[-1])), None)
                if s is None:
                    continue
                e = fit(lc, s.period, s.t0, s.hours)
                e |= rival(lc, e)
                center, error = nearest(e, REFERENCE)
                right = abs(s.period / period - 1) < 0.01
                off = (center - t0 + period / 2) % period - period / 2 if right else np.nan
                rows.append(dict(
                    tic=c.tic, true_period=period, period=e["period"], radius=radius, score=s.score, snr=e["snr"], transits=e["transits"],
                    error_hours=24 * error, difference_hours=24 * off, pull=off / error, rival_gap=e["rival_gap"], note=doubts(e),
                ))
    table = pd.DataFrame(rows)
    table.to_csv(path, index=False, float_format="%.5g")
    wrong, weak, sure = table.pull.isna(), table.snr < 10, table.note == ""
    print(f"\nAramanın bulduğu yapay gezegen: {len(table)}, sonuç {path}")
    print(f"Yanlış periyotla bulunan: {wrong.sum()}, uyarı alanı {(wrong & ~sure).sum()}")
    for name, chosen in (("sinyal/gürültü 10'un altında, uyarısız", weak & sure), ("10'un altında, uyarılı", weak & ~sure),
                         ("10 ve üstü, uyarısız", ~weak & sure), ("10 ve üstü, uyarılı", ~weak & ~sure)):
        _report(name, table.pull[chosen & ~wrong])


def to_utc(btjd, ra, dec):
    """Güneş sisteminin ağırlık merkezindeki an (BTJD, TDB) için ışığın Dünya'nın merkezine vardığı UTC anı.

    Dünya yıldıza yakın yandayken ışık bize 8,3 dakikaya kadar erken, uzak yandayken geç varır. Gözlemcinin Dünya üzerindeki yeri bunu en çok
    0,02 saniye değiştirir. TDB ile UTC arasındaki fark artık saniyelerle birlikte yaklaşık 69 saniyedir.
    """
    barycenter = Time(BTJD, np.asarray(btjd, float), format="jd", scale="tdb")
    star = SkyCoord(ra, dec, unit="deg").cartesian
    arrival = barycenter
    for _ in range(3):
        arrival = barycenter - get_body_barycentric("earth", arrival, ephemeris="builtin").dot(star) / LIGHT_SPEED
    return arrival.utc


def altitudes(when, ra, dec, lat, lon):
    """Verilen yerde yıldızın ve Güneş'in yüksekliği (derece). Dünya'nın dönüş tablosu indirilmez, ileri tarihte etkisi bir yay dakikasından azdır."""
    with (warnings.catch_warnings(), iers.conf.set_temp("auto_download", False), iers.conf.set_temp("auto_max_age", None),
          iers.conf.set_temp("iers_degraded_accuracy", "ignore")):
        warnings.simplefilter("ignore", AstropyWarning)
        frame = AltAz(obstime=when, location=EarthLocation.from_geodetic(lon, lat))
        return SkyCoord(ra, dec, unit="deg").transform_to(frame).alt.deg, get_sun(when).transform_to(frame).alt.deg


def forecast(table, start, days, site=None):
    """Aralıktaki geçişler, zaman sırasıyla. `site`: (enlem, boylam). Verilirse geçişin ortası gece ve ALTITUDE derecenin üstünde olmalı.

    `whole`: geçişin başı ve sonu da bu koşulu sağlıyor.
    """
    start = Time(start, scale="utc")
    first, rows = start.tdb.jd - BTJD, []
    for e in table.to_dict("records"):
        # Işık yolu birkaç dakika ekler veya çıkarır: aralık biraz geniş alınır, sonra UTC'ye göre kesilir
        numbers = np.arange(np.ceil((first - 0.01 - e["t0"]) / e["period"]), (first + days + 0.01 - e["t0"]) / e["period"])
        if not len(numbers):
            continue
        center, error = predict(e, numbers)
        utc = to_utc(center, e["ra"], e["dec"])
        since = (utc - start).to_value(units.day)
        keep, extra = (since >= 0) & (since < days), {}
        half = e["hours"] / 48 * units.day
        if site:
            star, sun = (np.array(v) for v in zip(*(altitudes(utc + k * half, e["ra"], e["dec"], *site) for k in (-1, 0, 1))))
            good = (star > ALTITUDE) & (sun < NIGHT)
            keep &= good[1]
            extra = dict(altitude=star[1][keep].round(), whole=good.all(0)[keep])
        shown = utc + 30 * units.s  # yazılırken saniyeler atılıyor, böylece en yakın dakikaya yuvarlanır
        rows.append(pd.DataFrame(dict(
            tic=int(e["tic"]), utc_middle=shown[keep].strftime("%Y-%m-%d %H:%M"), error_minutes=1440 * error[keep],
            utc_start=(shown - half)[keep].strftime("%m-%d %H:%M"), utc_end=(shown + half)[keep].strftime("%m-%d %H:%M"), hours=e["hours"],
            depth=e["depth"], tessmag=e["tessmag"], bjd_tdb=BTJD + center[keep], **extra, note=e["note"],
        )))
    found = pd.concat([r for r in rows if len(r)]) if any(len(r) for r in rows) else pd.DataFrame()
    return found.sort_values("bjd_tdb", ignore_index=True) if len(found) else found


def _date(text):
    try:
        return Time(text, scale="utc")
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text} bir tarih değil, örnek: 2027-07-01")


def main():
    parser = argparse.ArgumentParser(description="Zayıf sinyallerin gelecekteki geçişleri, zaman hatasıyla.")
    parser.add_argument("--tic", type=int, help="yalnızca bu yıldız")
    parser.add_argument("--from", dest="start", type=_date, help="ilk gün, UTC (YYYY-AA-GG, varsayılan: şimdi)")
    parser.add_argument("--days", type=float, default=30)
    parser.add_argument("--lat", type=float, help="gözlem yerinin enlemi (derece, kuzey artı)")
    parser.add_argument("--lon", type=float, help="boylamı (derece, doğu artı)")
    parser.add_argument("--out", type=Path, help="geçişleri bu CSV dosyasına da yaz")
    parser.add_argument("--refit", action="store_true", help="periyotları ışık eğrilerinden yeniden ölç")
    parser.add_argument("--check", action="store_true", help="ölçümü bilinen ve yapay gezegenlerde sına")
    args = parser.parse_args()
    if args.refit or args.check:
        if args.refit:
            refit()
        if args.check:
            check()
            check_injected()
        return
    if (args.lat is None) != (args.lon is None):
        parser.error("--lat ve --lon birlikte verilmeli")
    table = pd.read_csv(TABLE).fillna({"note": ""})
    table = table[table.tic == args.tic] if args.tic else table
    if not len(table):
        parser.error(f"TIC {args.tic} {TABLE.name} içinde yok: yalnızca incelemeyi geçen zayıf sinyaller var")
    found = forecast(table, args.start or Time.now(), args.days, None if args.lat is None else (args.lat, args.lon))
    print("Bu sinyaller DOĞRULANMADI: tahmin, sinyal gerçekse geçişin ne zaman olacağını söyler.")
    print("Anlar Dünya'da UTC'dir, ışığın Güneş sisteminin ağırlık merkezine göre gecikmesi hesaba katıldı. bjd_tdb sütunu o merkezdeki andır.")
    print("error_minutes: 1 sigma, ± dakika. depth: ppm. note doluysa hata olduğundan küçük görünür.\n")
    print(found.to_string(index=False, float_format=lambda v: f"{v:.5f}" if v > BTJD else f"{v:.1f}") if len(found) else "Bu aralıkta geçiş yok")
    if args.out:
        found.to_csv(args.out, index=False, float_format="%.10g")


if __name__ == "__main__":
    main()
