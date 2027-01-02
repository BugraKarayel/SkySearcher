"""Bulunan sinyalleri yaşanabilirlik şartlarına göre değerlendirir.

    python -m skysearcher.habitability             # sonuç results/habitability.csv
    python -m skysearcher.habitability --prepare   # kütleleri ve yıldızların parlamalarını yeniden ölçer (data/habitability)

Arama yalnızca ışığa ve yarıçapa bakar. Burada, bilinen gezegen ve adaylarla incelemeyi geçen sinyallere öteki şartlar da sorulur. Hiçbir sinyal
elenmez ve aramanın puanı değişmez: bir gezegenin yaşanabilir olması, sinyalin gerçek olduğunu göstermez.

  light       : alınan ışık (Dünya = 1). `inner`, `outer`: bu sıcaklıktaki yıldızda sıvı suyun iyimser sınırları. `p_light`, `p_cautious`: ölçüm
                hatalarıyla birlikte, ışığın iyimser ve temkinli sınırların içinde olma olasılığı.
  p_rocky     : kayalık olabilecek boyda olma olasılığı: yarıçap 1,6 Dünya'nın altında. Daha büyüklerin çoğu kayalık değildir. Kütlesi ölçülmüşse
                yarıçap yerine yoğunluğa bakılır: aynı boydaki kayalık bir gezegenin kütlesinin en az dörtte üçü.
  p_both      : ışığın iyimser sınırlar içinde VE gezegenin kayalık olabilecek boyda olma olasılığı. Tablo buna göre sıralanır.
  mass        : `mass_measured` doğruysa ölçülmüş kütle, değilse kayalık bir gezegenin bu yarıçaptaki kütlesi (tahmin).
  retention   : gezegenin çekiminin, yıldızın ömür boyu X ve morötesi ışınımına karşı payı (ARM, Pass ve ark. 2025). Sıfır, Mars'ın yeridir. Eksi
                değerde atmosfer büyük olasılıkla kaçmıştır. `atmosphere` bunun sözle karşılığıdır. İkisi de tahmindir, ölçüm değil.
  flares      : yıldızın 10^34 erg'den güçlü parlamaları, günde. 0,4'ü geçerse ozon tabakası yok olabilir. `flare_days`: bakılan süre.
  eccentricity: katalogdaki dış merkezlik, yalnızca üst sınırı biliniyorsa boş. Sıfır, ölçülmeden dairesel varsayılmış da olabilir.
                `eccentricity_min`: transit, dairesel bir yörünge için fazla uzunsa gereken en küçük dış merkezlik.
  unknown     : bu verilerle hiç bilinemeyenler.
  verdict     : ilk takılan şart (`judge`).
"""
import argparse
import os
import re
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

import numpy as np
import pandas as pd

from .cases import DATA, load_tables
from .catalog import SUN_RADIUS_IN_EARTHS, file_url, get, insolation_at, query, transit_hours
from .hosts import HOSTS
from .lightcurve import BAD_QUALITY, EXPOSURE_DAYS, robust_sigma
from .vet import NEW, RESULTS

FOLDER = DATA / "habitability"

# Sıvı suyun sınırları, Kopparapu ve ark. 2014 (arXiv:1404.5292), Tablo 1: S = c0 + c1 T + ... + c4 T^4, T = sıcaklık - 5780 K.
ZONE_TEFF = (2600, 7200)
RECENT_VENUS = (1.776, 2.136e-4, 2.533e-8, -1.332e-11, -3.097e-15)  # iyimser iç sınır
RUNAWAY = (1.107, 1.332e-4, 1.58e-8, -8.308e-12, -1.931e-15)  # temkinli iç sınır, 1 Dünya kütlesi
MAXIMUM = (0.356, 6.171e-5, 1.698e-9, -3.198e-12, -5.575e-16)  # temkinli dış sınır
EARLY_MARS = (0.32, 5.547e-5, 1.526e-9, -2.874e-12, -5.011e-16)  # iyimser dış sınır

ROCKY_RADIUS = 1.6  # Rogers 2015 (arXiv:1407.4457)
MASS_POWER = 3.57  # kayalık gezegenin kütlesi, yarıçapının bu kuvvetiyle büyür (Parviainen ve ark. 2024)
SMALLEST_MASS = 0.027  # bundan hafif gezegen atmosferini sıvı su oluşamadan yitirir (Arnscheidt ve ark. 2019)
TEFF_ERROR, RADIUS_ERROR, MASS_ERROR = 122.0, 0.04, 0.03  # yıldızın: TESS kataloğu (arXiv:1905.10694), Mann ve ark. (arXiv:1501.01635)
ROCKY_MASS_ERROR = 0.25  # kayalık gezegenin yarıçaptan tahmin edilen kütlesindeki göreli hata (varsayım)

# Yıldızın ömür boyu X ve morötesi ışınımı, Dünya'nın aldığı = 1, 1 AU uzaklıkta. Pass ve ark. 2025 (arXiv:2504.01182), Tablo 1, düzeltilmiş.
XUV_MASS = (0.10, 0.12, 0.15, 0.20, 0.25, 0.30)
XUV = (0.11, 0.21, 0.31, 0.41, 0.43, 0.38)
XUV_EXCESS = 3.1  # aynı çalışmada küçük yıldızların, Zahnle ve Catling'in (2017) L^0,4 yasasını aşma oranı
RETENTION_ERROR = 0.3  # aynı çalışmadan
EARTH_ESCAPE = 11.186  # km/s

FLARE_ENERGY, FLARE_TEFF = 1e34, 9000.0  # erg, K: Günther ve ark. 2020 (arXiv:1901.00443)
FLARE_LIMIT = 0.4  # günde. Aynı çalışma, çarpma olasılığı yüksek alınırsa sınırı 0,1 veriyor
FLARE_MINUTES = 6.0  # parlama en az bu süre 3 sigmanın üstünde kalmalı
FLARE_WINDOW = 0.35  # gün. Yıldızın yavaş değişimi bu uzunlukta kayan ortancayla çıkarılır
IMPULSIVE = 512  # "ani sıçrama" bayrağı. Parlamanın kendisi de böyle işaretlenebilir, bu yüzden burada atılmaz
BAND = np.linspace(600e-9, 1000e-9, 81)  # TESS'in gördüğü dalga boyları, düz bir geçirgenlikle

ECCENTRICITY_LIMIT = 0.6  # Bolmont ve ark. 2016 (arXiv:1604.06091), Güneş benzeri yıldız için
DRAWS = 4000
WHOLE, TOGETHER = 0.001, 0.05  # aynı gezegenin iki satırında periyotların oranı tam sayıdan, transit anları (gün) birbirinden en çok bu kadar ayrılır


def zone(limit, teff):
    """Verilen sınırdaki ışık (Dünya = 1). Formül 2600-7200 K arasında geçerli, dışındaki sıcaklık en yakın uca çekilir."""
    return np.polynomial.polynomial.polyval(np.clip(teff, *ZONE_TEFF) - 5780, limit)


def rocky_mass(radius):
    """Kayalık bir gezegenin kütlesi (Dünya = 1), küçük yıldızların gezegenlerinden."""
    return 0.98 * radius**MASS_POWER


def retention(mass, radius, star, light):
    """Atmosferi tutma payı (ARM) ve yıldızdan gelen belirsizliği. Kaçış hızının dördüncü kuvveti, toplam ışınımla karşılaştırılır."""
    luminosity = star["radius"] ** 2 * (star["teff"] / 5772) ** 4
    if star["mass"] <= XUV_MASS[-1]:
        xuv, spread = np.interp(star["mass"], XUV_MASS, XUV), 0.0
    else:  # ölçüm yok: eski yasa ile küçük yıldızlarda görülen fazlalık arasındaki orta değer
        xuv, spread = luminosity**0.4 * np.sqrt(XUV_EXCESS), np.log10(XUV_EXCESS) / 2
    escape = EARTH_ESCAPE * np.sqrt(mass / radius)
    return 4 * np.log10(escape) - np.log10(xuv * light / luminosity) - 3.16, spread  # 1/a² = ışık / ışıma gücü


def smallest_eccentricity(hours, period, star, planet_radius):
    """Transit, dairesel yörüngede yıldızın ortasından geçenden uzunsa bunun için gereken en küçük dış merkezlik.

    Süre en çok sqrt((1 + e) / (1 - e)) kat uzar. Süreden bir ölçüm aralığı düşülür, ölçülen sürenin adımı bu kadar kaba.
    """
    longest = transit_hours(period, star) * 4 / np.pi * (1 + planet_radius / SUN_RADIUS_IN_EARTHS / star["radius"])
    ratio = max(1.0, (hours - 24 * EXPOSURE_DAYS) / longest)
    return (ratio**2 - 1) / (ratio**2 + 1)


def assess(star, period, hours, radius, radius_error, mass=np.nan, mass_error=np.nan, eccentricity=np.nan):
    """Bir gezegenin ölçülebilen ve tahmin edilebilen bütün şartları. Hatalar, yıldızın ve gezegenin değerleri oynatılarak hesaba katılır."""
    draw = np.random.default_rng(0).standard_normal((5, DRAWS))
    teff = star["teff"] + TEFF_ERROR * draw[0]
    host = dict(teff=teff, radius=star["radius"] * (1 + RADIUS_ERROR * draw[1]), mass=star["mass"] * (1 + MASS_ERROR * draw[2]))
    lights, radii = insolation_at(period, host), radius * np.maximum(0.05, 1 + radius_error * draw[3] + RADIUS_ERROR * draw[1])
    warm = (lights < zone(RECENT_VENUS, teff)) & (lights > zone(EARLY_MARS, teff))
    cautious = (lights < zone(RUNAWAY, teff)) & (lights > zone(MAXIMUM, teff))
    light, measured = insolation_at(period, star), np.isfinite(mass)
    rocky = (radii < ROCKY_RADIUS) & (rocky_mass(radii) > SMALLEST_MASS)
    if measured:
        masses = mass * (1 + (mass_error if np.isfinite(mass_error) else ROCKY_MASS_ERROR) * draw[4])
        rocky = masses > np.maximum(SMALLEST_MASS, (1 - ROCKY_MASS_ERROR) * rocky_mass(radii))
    row = dict(
        light=light, inner=zone(RECENT_VENUS, star["teff"]), outer=zone(EARLY_MARS, star["teff"]), p_light=warm.mean(), p_cautious=cautious.mean(),
        p_rocky=rocky.mean(), p_both=(warm & rocky).mean(), mass=mass if measured else rocky_mass(radius), mass_measured=measured,
        retention=np.nan, atmosphere="bilinmiyor", eccentricity=eccentricity, eccentricity_min=smallest_eccentricity(hours, period, star, radius),
    )
    if measured or radius < ROCKY_RADIUS:  # kütlesi ölçülmemiş, büyük olasılıkla kayalık olmayan gezegende kütle tahmin edilemez
        value, spread = retention(row["mass"], radius, star, light)
        relative = mass_error if measured and np.isfinite(mass_error) else ROCKY_MASS_ERROR
        # Pay, kütle / yarıçap oranının karesiyle büyür. Kütle yarıçaptan tahmin edildiyse yarıçapın hatası ona da geçer
        power = 2 if measured else 2 * (MASS_POWER - 1)
        size = power * np.hypot(radius_error, RADIUS_ERROR) / np.log(10)
        error = np.linalg.norm([RETENTION_ERROR, spread, 2 * np.log10(1 + relative), size])
        row["retention"], row["atmosphere"] = value, "tutabilir" if value > error else "kaçmış olabilir" if value < -error else "belirsiz"
    else:
        row["mass"] = np.nan
    row["unknown"] = "gerçek atmosfer, su" if measured else "kütle, gerçek atmosfer, su"
    return row


def judge(row):
    """İlk takılan şart. Atmosfer tahmini kimseyi elemez, çünkü kuram henüz sınanmadı."""
    checks = (
        (row["light"] > row["inner"], "fazla sıcak"),
        (row["light"] < row["outer"], "fazla soğuk"),
        (row["p_rocky"] < 0.5, "büyük olasılıkla kayalık değil"),
        (np.nanmax([0, row["eccentricity"], row["eccentricity_min"]]) > ECCENTRICITY_LIMIT, "yörüngesi fazla basık"),
        (row["flares"] > FLARE_LIMIT, "yıldızı çok parlıyor"),
        (row["p_cautious"] < 0.5, "ışığı ve boyu uygun, iyimser sınırlarda"),
    )
    return next((reason for failed, reason in checks if failed), "ışığı ve boyu uygun")


def _planck(teff):
    return 1 / (BAND**5 * np.expm1(1.438777e-2 / (BAND * teff)))


def flare_scale(star):
    """Bir saniye boyunca yıldızın ışığını iki katına çıkaran parlamanın toplam enerjisi (erg)."""
    area = np.pi * (star["radius"] * 6.957e10) ** 2 * _planck(star["teff"]).sum() / _planck(FLARE_TEFF).sum()
    return 5.670374e-5 * FLARE_TEFF**4 * area


def flares(time, flux, scale):
    """2 dakikalık eğrideki parlamaların enerjileri (erg): en az altı dakika 3 sigmanın üstünde kalan yükselişler."""
    from scipy.ndimage import median_filter

    step = np.median(np.diff(time))
    rest = flux - median_filter(flux, 2 * round(FLARE_WINDOW / 2 / step) + 1, mode="nearest")
    high = np.r_[False, rest > 3 * robust_sigma(rest), False]
    first, last = np.flatnonzero(~high[:-1] & high[1:]), np.flatnonzero(high[:-1] & ~high[1:])
    long = (last - first) * step * 1440 > FLARE_MINUTES - 1
    solid = [time[b - 1] - time[a] < (b - a + 1) * step for a, b in zip(first, last)]  # veri boşluğunun iki yanı tek parlama sayılmaz
    return np.array([rest[a:b].sum() * step * 86400 * scale for a, b, ok in zip(first, last, long & np.array(solid, bool)) if ok])


def read_fast(content):
    """2 dakikalık dosyanın ölçümleri, parlamalar atılmadan."""
    import io

    from astropy.io import fits

    with fits.open(io.BytesIO(content)) as hdu:
        data = hdu[1].data
        time, flux = np.asarray(data["TIME"], float), np.asarray(data["PDCSAP_FLUX"], float)
        good = (np.asarray(data["QUALITY"]) & BAD_QUALITY & ~IMPULSIVE) == 0
    good &= np.isfinite(time) & np.isfinite(flux)
    time, flux = time[good], flux[good]
    return time, flux / np.median(flux) if len(flux) else flux


def _star_flares(job):
    star, rows = job
    scale, found, days = flare_scale(star), [], 0.0
    with ThreadPoolExecutor(8) as pool:
        for content in pool.map(lambda r: get(file_url(r["tic"], r["sector"], r["start"], r["code"])), rows):
            time, flux = read_fast(content)
            if len(time) > 1000:
                found.append(flares(time, flux, scale))
                days += len(time) * np.median(np.diff(time))
    energy = np.concatenate(found) if found else np.empty(0)
    return dict(tic=int(star["tic"]), days=days, strong=int((energy >= FLARE_ENERGY).sum()), strongest=energy.max(initial=0.0))


def outdated(row, known):
    """NASA'nın aday listesindeki (TOI) bu satır, yayımlanmış bir gezegenin eski, tam katı çıkmış periyodu mu?

    Transitler aynı ana düşmüyorsa satır kalır: periyotları birbirinin katına yakın gerçek gezegen çiftleri de var.
    """
    if not re.fullmatch(r"TOI-\d+\.\d+", row.name):  # "TOI-700.01 = TOI-700 c" iki listede de var demektir
        return False
    for s in known[(known.tic == row.tic) & (known.kind == "planet")].itertuples():
        fast, slow = sorted((s.period, row.period))
        whole = round(slow / fast) > 1 and abs(slow / fast - round(slow / fast)) < WHOLE
        published = s.name.split(" = ")[-1]
        if whole and not re.fullmatch(r"TOI-\d+\.\d+", published) and abs((row.t0 - s.t0 + fast / 2) % fast - fast / 2) < TOGETHER:
            return True
    return False


def signals_to_assess():
    """Bilinen gezegen ve adaylar, ardından incelemeyi geçen yeni sinyaller. Aynı sinyal iki listede varsa bir kez alınır."""
    (stars, known), (host_stars, host_known) = load_tables(), load_tables(HOSTS)
    stars = pd.concat([stars, host_stars]).drop_duplicates("tic").set_index("tic", drop=False)
    known = pd.concat([known, host_known]).drop_duplicates(["tic", "name"])
    known = known[(known.kind != "false") & (known.period > 0)].rename(columns={"planet_radius": "radius"}).assign(snr=np.nan)
    known = known[[not outdated(row, known) for row in known.itertuples()]]
    found = pd.concat([pd.read_csv(RESULTS / name) for name in ("hosts.csv", "vetted.csv")])
    found = found[found.verdict == NEW].assign(kind="new", name="")
    table = pd.concat([known, found])[["tic", "name", "kind", "period", "hours", "radius", "snr"]].reset_index(drop=True)
    keep = []
    for row in table.itertuples():
        keep.append(not any(row.tic == table.tic[i] and abs(row.period / table.period[i] - 1) < 0.003 for i in range(row.Index) if keep[i]))
    return stars, table[keep].reset_index(drop=True)


def prepare(stars, table):
    """Gezegenlerin ölçülmüş kütlelerini ve yıldızların parlamalarını data/habitability içine yazar."""
    FOLDER.mkdir(exist_ok=True)
    names = "tic_id,pl_name,pl_orbper,pl_rade,pl_radeerr1,pl_radeerr2,pl_bmasse,pl_bmasseerr1,pl_bmasseerr2,pl_bmassprov,pl_orbeccen,pl_orbeccenlim"
    planets = query(f"select {names} from pscomppars where tran_flag=1")
    planets["tic"] = pd.to_numeric(planets.tic_id.str.replace("TIC ", ""), errors="coerce")
    planets = planets[planets.tic.isin(table.tic)].astype({"tic": np.int64})
    error = lambda name: (planets[f"{name}err1"] - planets[f"{name}err2"]) / 2 / planets[name]
    measured = planets.pl_bmassprov.isin(["Mass", "Msini", "Msin(i)/sin(i)"]) & (error("pl_bmasse") > 0)  # yalnızca üst sınırı olan kütle ölçüm sayılmaz
    pd.DataFrame(dict(
        tic=planets.tic, name=planets.pl_name, period=planets.pl_orbper, radius=planets.pl_rade, radius_error=error("pl_rade"),
        mass=planets.pl_bmasse.where(measured), mass_error=error("pl_bmasse").where(measured),
        eccentricity=planets.pl_orbeccen.where(planets.pl_orbeccenlim != 1),  # üst sınır da ölçüm değil
    )).sort_values(["tic", "period"]).to_csv(FOLDER / "planets.csv", index=False, float_format="%.6g")

    files = pd.concat([pd.read_csv(folder / "files.csv") for folder in (DATA, HOSTS)]).drop_duplicates(["tic", "sector"])
    files = files[files.tic.isin(table.tic) & (files.start > 0)]  # tam kare eğrileri kısa parlamalar için fazla seyrek
    jobs = [(stars.loc[tic].to_dict(), rows.to_dict("records")) for tic, rows in files.groupby("tic")]
    with ProcessPoolExecutor(os.cpu_count()) as pool:
        pd.DataFrame(pool.map(_star_flares, jobs)).to_csv(FOLDER / "flares.csv", index=False, float_format="%.6g")


def evaluate(stars, table, planets, active):
    active, rows = active.set_index("tic"), []
    for s in table.itertuples():
        star = stars.loc[s.tic].to_dict()
        twin = planets[(planets.tic == s.tic) & ((planets.period / s.period - 1).abs() < 0.003)]
        extra = twin.iloc[0] if len(twin) else dict.fromkeys(planets.columns, np.nan)
        radius = extra["radius"] if extra["radius"] > 0 else s.radius
        if not radius > 0:
            continue
        # Bilinmeyen yarıçap hatası: yeni sinyalde derinliğin hatasından, katalogdaki adayda %10
        error = extra["radius_error"] if extra["radius_error"] > 0 else 0.5 / s.snr if s.snr > 0 else 0.1
        hours = s.hours if s.hours > 0 else transit_hours(s.period, star)
        quiet = active.loc[s.tic] if s.tic in active.index else dict(days=0.0, strong=0)
        row = dict(tic=s.tic, name=s.name, kind=s.kind, period=s.period, radius=radius, teff=star["teff"])
        row |= assess(star, s.period, hours, radius, error, extra["mass"], extra["mass_error"], extra["eccentricity"])
        row |= dict(flares=quiet["strong"] / quiet["days"] if quiet["days"] else np.nan, flare_days=quiet["days"])
        rows.append(row | {"verdict": judge(row)})
    return pd.DataFrame(rows).sort_values(["p_both", "p_cautious"], ascending=False)


def main():
    parser = argparse.ArgumentParser(description="Sinyalleri yaşanabilirlik şartlarına göre değerlendirir.")
    parser.add_argument("--prepare", action="store_true", help="kütleleri ve parlamaları yeniden ölç")
    parser.add_argument("--out", default=RESULTS / "habitability.csv")
    args = parser.parse_args()
    stars, table = signals_to_assess()
    if args.prepare:
        prepare(stars, table)
    result = evaluate(stars, table, pd.read_csv(FOLDER / "planets.csv"), pd.read_csv(FOLDER / "flares.csv"))
    result.to_csv(args.out, index=False, float_format="%.4g")
    print(pd.crosstab(result.verdict, result.kind).to_string())


if __name__ == "__main__":
    main()
