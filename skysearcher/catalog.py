"""NASA kataloğundan yıldız setini seçer ve ışık eğrilerini indirir.

Üç grup var:
  quiet  : bilinen gezegen adayı olmayan, rastgele seçilmiş yıldızlar. Yanlış alarm
           bunlarda ölçülür, yapay transitler de bunlara eklenir.
  planet : yaşanabilir bölge yakınında gerçek, küçük gezegeni olan yıldızlar.
  decoy  : ışık eğrisi gezegen gibi görünen ama gezegen olmayan sinyaller
           (çoğu birbirini örten çift yıldız).
"""
import io
import re
import threading
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests

TAP = "https://exoplanetarchive.ipac.caltech.edu/TAP/sync"
MAST = "https://archive.stsci.edu/missions/kepler/lightcurves"

# Yıldızın aldığı ışık, Dünya = 1. HABITABLE: Kopparapu ve ark. (2013) iyimser sınırlarına yakın.
# SEARCH: yıldız parametrelerindeki hatayı karşılamak için biraz daha geniş arama aralığı.
HABITABLE = (0.22, 1.5)
SEARCH = (0.15, 2.5)

STAR_COLUMNS = [
    "kepid", "teff", "radius", "mass", "kepmag", "ntce", "quarters", "dutycycle", "noise_3h",
    "ld1", "ld2", "ld3", "ld4",
]
LONGEST_WAIT = 30  # sunucu daha uzununu istese de iki deneme arasında en çok bu kadar saniye beklenir

_local = threading.local()


def waiting(error, turn):
    """Yeniden denemeden önce beklenecek süre: 1, 2, 4, 8... saniye. Sunucu Retry-After ile bir süre isterse o."""
    asked = "" if error.response is None else error.response.headers.get("Retry-After", "")
    return min(int(asked) if asked.isdecimal() else 2**turn, LONGEST_WAIT)


def get(url, tries=5):
    """İndirir. Her iş parçacığı kendi bağlantısını açık tutar: aynı bağlantıyı kullanmak indirmeyi birkaç kat hızlandırır.

    Kopan indirme giderek uzayan aralarla yeniden denenir. Arşivde olmayan dosya (404) yeniden istenmez.
    """
    for turn in range(tries):
        try:
            if getattr(_local, "session", None) is None:
                _local.session = requests.Session()
            reply = _local.session.get(url, timeout=120)
            reply.raise_for_status()
            return reply.content
        except requests.RequestException as error:
            _local.session = None
            missing = error.response is not None and error.response.status_code == 404
            if missing or turn == tries - 1:
                raise
            time.sleep(waiting(error, turn))


def query(sql):
    reply = requests.get(TAP, params={"query": sql, "format": "csv"}, timeout=300)
    reply.raise_for_status()
    return pd.read_csv(io.BytesIO(reply.content), dtype={"st_quarters": str})


def period_at(insolation, star):
    """Yıldızdan verilen miktarda ışık alan dairesel yörüngenin periyodu (gün).

    Işıma gücü L = R² (T/5772)⁴, uzaklık a = sqrt(L / S), Kepler'in üçüncü yasası P² = a³ / M.
    """
    luminosity = star["radius"] ** 2 * (star["teff"] / 5772) ** 4
    distance = np.sqrt(luminosity / insolation)
    return 365.25 * np.sqrt(distance**3 / star["mass"])


def insolation_at(period, star):
    """`period_at` işleminin tersi: bu periyotta gezegene düşen ışık (Dünya = 1)."""
    return (period_at(1.0, star) / period) ** (4 / 3)


def cool_stars(hottest=4200):
    """Kepler'in gözlediği soğuk cüceler: M tipi ve en soğuk K tipi yıldızlar."""
    stars = query(
        "select kepid,teff,logg,radius,mass,kepmag,nkoi,ntce,st_quarters,dutycycle,rrmscdpp03p0,"
        "limbdark_coeff1,limbdark_coeff2,limbdark_coeff3,limbdark_coeff4 "
        f"from q1_q17_dr25_ks where teff<{hottest} and logg>4.3"
    )
    stars["quarters"] = stars.st_quarters.str.count("1")
    return stars.rename(
        columns={"rrmscdpp03p0": "noise_3h", **{f"limbdark_coeff{i}": f"ld{i}" for i in (1, 2, 3, 4)}}
    )


def known_signals(stars):
    """Verilen yıldızların katalogdaki sinyalleri. `in_search`: periyodu arama aralığında mı?"""
    koi = query(
        "select kepid,kepoi_name,kepler_name,koi_disposition,koi_pdisposition,koi_score,koi_period,"
        "koi_time0bk,koi_duration,koi_depth,koi_prad,koi_insol,koi_fpflag_nt,koi_fpflag_ss,"
        "koi_fpflag_co,koi_fpflag_ec from q1_q17_dr25_koi"
    )
    koi = koi[koi.kepid.isin(stars.index)].copy()
    host = stars.loc[koi.kepid].set_index(koi.index)
    koi["in_search"] = koi.koi_period.between(period_at(SEARCH[1], host), period_at(SEARCH[0], host))
    return koi


def groups(stars, koi):
    """Yıldızları sakin, gezegenli ve sahte sinyalli diye üç tabloya ayırır."""
    named = set(query("select kepid from keplernames").kepid)
    observed = (stars.quarters >= 12) & (stars.dutycycle > 0.6)
    usable = observed & (stars.noise_3h < 400) & stars.ld1.notna()
    quiet = stars[usable & (stars.nkoi == 0) & ~stars.kepid.isin(named)]

    real = (koi.koi_disposition == "CONFIRMED") | (
        (koi.koi_disposition == "CANDIDATE") & (koi.koi_score > 0.9)
    )
    wanted = koi[real & koi.in_search & (koi.koi_prad < 2.5)]
    planet = stars[stars.kepid.isin(wanted.kepid)]

    # Yalnızca ışık eğrisinden anlaşılabilecek sahteler: transit biçiminde olmayan (nt) veya
    # ikinci tutulması görülen (ss). Komşu yıldızdan bulaşan ışık (co, ec) görüntü ister.
    visible = (koi.koi_disposition == "FALSE POSITIVE") & ((koi.koi_fpflag_nt == 1) | (koi.koi_fpflag_ss == 1))
    has_planet = set(koi[real].kepid)
    decoy = stars[observed & stars.kepid.isin(koi[visible].kepid) & ~stars.kepid.isin(has_planet)]
    return quiet, planet, decoy


def _finish(table, koi):
    table["period_min"] = period_at(SEARCH[1], table)
    table["period_max"] = period_at(SEARCH[0], table)
    signals = koi[koi.kepid.isin(table.kepid)].sort_values("kepoi_name")
    return table[["group", "split", "period_min", "period_max", *STAR_COLUMNS]].reset_index(drop=True), signals


def _split(table, rng, names):
    """Her grubun üçte birini names[0], kalanını names[1] bölümüne ayırır."""
    table["split"] = ""
    for _, rows in table.groupby("group"):
        order = rng.permutation(rows.index)
        table.loc[order, "split"] = np.where(np.arange(len(order)) < round(len(order) / 3), *names)


def select(n_quiet=300, seed=2026):
    """Yıldız ve bilinen sinyal tablolarını döndürür. Aynı tohum her zaman aynı seti verir."""
    stars = cool_stars().sort_values("kepid").set_index("kepid", drop=False)
    koi = known_signals(stars)
    quiet, planet, decoy = groups(stars, koi)
    quiet = quiet.sample(n_quiet, random_state=seed)
    table = pd.concat([quiet.assign(group="quiet"), planet.assign(group="planet"), decoy.assign(group="decoy")])
    # Üçte biri geliştirme (dev), üçte ikisi son sınav (test). test üzerinde ayar yapılmaz.
    _split(table, np.random.default_rng(seed), ("dev", "test"))
    return _finish(table, koi)


def select_fresh(used, n_quiet=200, hottest=5000, seed=2027):
    """İlk sette (`used`) olmayan yıldızlardan ikinci set: ayar için `tune`, sınav için `fresh`.

    Sakin yıldızlar yine 4.200 K altından seçilir ve hepsi `fresh` olur. Soğuk yıldızlardaki sahte
    sinyallerin neredeyse tamamı ilk sette kullanıldığı için sahteler ve gezegenler `hottest`
    sıcaklığına kadar olan yıldızlardan gelir.
    """
    stars = cool_stars(hottest).sort_values("kepid").set_index("kepid", drop=False)
    koi = known_signals(stars)
    stars = stars[~stars.kepid.isin(used)]
    koi = koi[koi.kepid.isin(stars.index)]
    quiet, planet, decoy = groups(stars, koi)
    quiet = quiet[quiet.teff < 4200].sample(n_quiet, random_state=seed)
    table = pd.concat([planet.assign(group="planet"), decoy.assign(group="decoy")])
    _split(table, np.random.default_rng(seed), ("tune", "fresh"))
    return _finish(pd.concat([quiet.assign(group="quiet", split="fresh"), table]), koi)


def select_final(used, seed=2028, hottest=5400):
    """Üçüncü set. İlk ikisinde (`used`) olmayan yıldızlardan ayar için `tune2`, sınav için `final`.

    Soğuk yıldızların (4.200 K altı) hepsi büyük taramada görüldü, ama buradakiler hiçbir ayarda kullanılmadı.
    `final` bölümünün yarısı ise 4.200-4.500 K arasındaki, daha önce hiç indirilmemiş yıldızlardır.
    """
    stars = cool_stars(hottest).sort_values("kepid").set_index("kepid", drop=False)
    koi = known_signals(stars)
    stars = stars[~stars.kepid.isin(used)]
    koi = koi[koi.kepid.isin(stars.index)]
    quiet, planet, decoy = groups(stars, koi)
    cool = quiet[quiet.teff < 4200].sample(400, random_state=seed)
    warm = quiet[quiet.teff.between(4200, 4500)].sample(200, random_state=seed)
    decoy = decoy.sample(160, random_state=seed)
    parts = [
        cool[:200].assign(group="quiet", split="tune2"), decoy[:40].assign(group="decoy", split="tune2"),
        cool[200:].assign(group="quiet", split="final"), warm.assign(group="quiet", split="final"),
        planet.assign(group="planet", split="final"), decoy[40:].assign(group="decoy", split="final"),
    ]
    return _finish(pd.concat(parts), koi)


def download(kepid, root):
    """Bir yıldızın uzun kadans dosyalarını indirir (yaklaşık 7 MB). İnenleri atlar."""
    name = f"{int(kepid):09d}"
    folder = Path(root) / name
    folder.mkdir(parents=True, exist_ok=True)
    if (folder / "done").exists():
        return folder
    url = f"{MAST}/{name[:4]}/{name}/"
    for file in sorted(set(re.findall(rf"kplr{name}-\d+_llc\.fits", get(url).decode()))):
        (folder / file).write_bytes(get(url + file))
    (folder / "done").touch()
    return folder
