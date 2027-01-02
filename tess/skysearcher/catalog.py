"""TESS yıldız setini seçer ve ışık eğrilerini indirir.

TESS yıllardır yüz binlerce yıldıza baktı ama çoğunda Dünya boyutunda bir gezegen, orada olsa bile
görülemezdi: yıldız sönüktür, büyüktür ya da çok kısa süre izlenmiştir. Bu yüzden önce hesap yapılır,
sonra veri indirilir. Bir yıldız, yaşanabilir bölgesinin iç kenarında 1,6 Dünya yarıçapında bir gezegen
olsaydı en az üç transiti ve en az 7 sinyal/gürültüsü olacaksa taranır.

Üç grup ayrılır:
  quiet  : bilinen sinyali olmayan, rastgele seçilmiş yıldızlar. Yanlış alarm bunlarda ölçülür,
           yapay transitler de bunlara eklenir.
  planet : arama aralığında gerçek, küçük gezegeni olan yıldızlar.
  decoy  : gezegen gibi görünen sahte sinyalli yıldızlar (çoğu birbirini örten çift yıldız).
"""
import io
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import requests

TAP = "https://exoplanetarchive.ipac.caltech.edu/TAP/sync"
MAST = "https://archive.stsci.edu/missions/tess"
S3 = "https://stpubdata.s3.amazonaws.com/tess/public/tid"  # aynı dosyaların herkese açık, hızlı kopyası
FULL_FRAME = "https://stpubdata.s3.amazonaws.com/mast/hlsp/tess-spoc"  # tam kare görüntülerden çıkarılan eğriler
FULL_FRAME_SECTORS = range(27, 82)  # aramanın kullandıkları. Öncekiler 30 dakikada bir ölçer, sonrakiler hızlı kopyada yok
LATE_FULL_FRAME = "https://archive.stsci.edu/hlsps/tess-spoc"  # 82-86. sektörlerin eğrileri yalnızca arşivin kendisinde (heldout.py)

# Yıldızın aldığı ışık, Dünya = 1. HABITABLE: Kopparapu ve ark. (2013) iyimser sınırlarına yakın.
# SEARCH: aranan aralık. Dışta yıldız parametrelerindeki hata için pay var. İçte yaşanabilir bölgeden sıcak ama yakın
# yörüngeler de aranır (karşılaştırma: Venüs 1,9, Merkür 6,7). EXAM: sınavın gezegenli yıldızları bu aralığa göre seçildi.
# Arama genişlese de bu değişmez, yoksa görülmüş ve görülmemiş yıldızlar karışır.
HABITABLE = (0.22, 1.5)
SEARCH = (0.15, 6.0)
EXAM = (0.15, 2.5)

SUN_RADIUS_IN_EARTHS = 109.076
AU_IN_SUN_RADII = 215.032
LARGEST_PLANET, NEEDED_SNR, NEEDED_TRANSITS = 1.6, 7.0, 3  # yıldız seçme ölçütü
DAYS_PER_SECTOR = 24.0  # 27 günlük sektörden elenen ölçümler çıkınca kalan
CDPP_HOURS = (0.5, 1, 1.5, 2, 2.5, 3, 3.5, 4.5, 5, 6, 7.5, 9, 10.5, 12.5, 15)

# Kenar kararması, TESS bandı, doğrusal olmayan dört katsayılı yasa (Claret 2017). NASA'nın TESS boru
# hattının soğuk cüceler için kullandığı değerlerin sıcaklığa göre ortancası.
LIMB_TEFF = (2900, 3050, 3150, 3250, 3350, 3450, 3550, 3650, 3750, 3850, 3950, 4150)
LIMB = (
    (0.655, 0.659, 0.665, 0.669, 0.672, 0.677, 0.683, 0.681, 0.673, 0.674, 0.658, 0.639),
    (0.340, 0.313, 0.284, 0.261, 0.242, 0.212, 0.196, 0.194, 0.176, 0.121, 0.087, 0.024),
    (-0.312, -0.276, -0.233, -0.202, -0.175, -0.133, -0.126, -0.131, -0.099, -0.024, 0.038, 0.151),
    (0.079, 0.065, 0.049, 0.037, 0.026, 0.010, 0.009, 0.016, 0.007, -0.013, -0.025, -0.058),
)

LONGEST_WAIT = 30  # sunucu daha uzununu istese de iki deneme arasında en çok bu kadar saniye beklenir

_local = threading.local()


def waiting(error, turn):
    """Yeniden denemeden önce beklenecek süre: 1, 2, 4, 8... saniye. Sunucu Retry-After ile bir süre isterse o."""
    asked = "" if error.response is None else error.response.headers.get("Retry-After", "")
    return min(int(asked) if asked.isdecimal() else 2**turn, LONGEST_WAIT)


def not_found(error):
    """Arşiv dosyanın olmadığını mı söyledi? Öteki hatalar geçicidir, yeniden denemeye değer."""
    return isinstance(error, requests.HTTPError) and error.response is not None and error.response.status_code == 404


def get(url, headers=None, tries=5):
    """İndirir. Her iş parçacığı kendi bağlantısını açık tutar, kopan indirme giderek uzayan aralarla yeniden denenir."""
    for turn in range(tries):
        try:
            if getattr(_local, "session", None) is None:
                _local.session = requests.Session()
            reply = _local.session.get(url, headers=headers, timeout=120)
            reply.raise_for_status()
            return reply.content
        except requests.RequestException as error:
            _local.session = None
            if not_found(error) or turn == tries - 1:
                raise
            time.sleep(waiting(error, turn))


def query(sql):
    reply = requests.get(TAP, params={"query": sql, "format": "csv"}, timeout=300)
    reply.raise_for_status()
    return pd.read_csv(io.BytesIO(reply.content), low_memory=False)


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


def transit_hours(period, star):
    """Rastgele bir yörünge eğikliğinde ortalama transit süresi: merkezden geçenin pi/4 katı."""
    distance = (star["mass"] * (period / 365.25) ** 2) ** (1 / 3) * AU_IN_SUN_RADII
    return 24 * np.pi / 4 * period / np.pi * star["radius"] / distance


def file_url(tic, sector, start, code):
    """Işık eğrisi dosyasının adresi. `start` ve `code` sıfırsa dosya tam kare görüntülerden gelir (TESS-SPOC)."""
    name = f"{int(tic):016d}"
    digits = [name[i : i + 4] for i in range(0, 16, 4)]
    if not start:
        file = f"hlsp_tess-spoc_tess_phot_{name}-s{int(sector):04d}_tess_v1_lc.fits"
        archive = LATE_FULL_FRAME if int(sector) >= FULL_FRAME_SECTORS.stop else FULL_FRAME
        return "/".join([archive, f"s{int(sector):04d}", "target", *digits, file])
    folder = "/".join([f"s{int(sector):04d}", *digits])
    return f"{S3}/{folder}/tess{int(start):013d}-s{int(sector):04d}-{name}-{int(code):04d}-s_lc.fits"


def observed():
    """2 dakikalık ölçümü olan bütün (yıldız, sektör) çiftleri. Arşivin indirme listelerinden okunur."""
    page = get(f"{MAST}/download_scripts/sector/").decode()
    scripts = sorted(set(re.findall(r'href="(tesscurl_sector_(?!1751)\d+_lc\.sh)"', page)))
    pattern = re.compile(r"-o tess(\d+)-s(\d+)-(\d+)-(\d+)-s_lc\.fits")
    rows = []
    with ThreadPoolExecutor(4) as pool:
        for text in pool.map(lambda name: get(f"{MAST}/download_scripts/sector/{name}").decode(), scripts):
            rows += pattern.findall(text)
    return pd.DataFrame(rows, columns=["start", "sector", "tic", "code"]).astype(np.int64)


def full_frame(files):
    """2 dakikalık ölçümü olmayıp tam kare görüntülerden (TESS-SPOC) eğrisi çıkarılmış (yıldız, sektör) çiftleri.

    TESS 56. sektörden sonra soğuk cücelerin çoğunu artık 2 dakikada bir ölçmüyor, ama görüntülerin tamamı hâlâ
    iniyor. Arşiv her sektörün hedef listesini yayımlar. Listesi olmayan sektörde dosyalar tek tek sorulur.
    """
    tics = set(files.tic)
    measured = {sector: set(part.tic) for sector, part in files.groupby("sector")}

    def exists(row):
        try:
            return bool(get(file_url(*row, 0, 0), {"Range": "bytes=0-0"}))  # yalnızca ilk bayt
        except requests.HTTPError as error:
            if error.response.status_code != 404:
                raise

    def listed(sector):
        name = f"hlsp_tess-spoc_tess_phot_s{sector:04d}_tess_v1_dl-lc.sh"
        missing = tics - measured.get(sector, set())
        try:
            text = get(f"{FULL_FRAME}/download_scripts/{name}")
        except requests.HTTPError as error:
            if error.response.status_code != 404:
                raise
            rows = [(tic, sector) for tic in sorted(missing)]
            with ThreadPoolExecutor(32) as pool:
                return [row for row, found in zip(rows, pool.map(exists, rows)) if found]
        found = missing & {int(tic) for tic in re.findall(rb"phot_(\d{16})-s\d{4}_tess_v1_lc", text)}
        return [(tic, sector) for tic in sorted(found)]

    with ThreadPoolExecutor(4) as pool:
        rows = [row for part in pool.map(listed, FULL_FRAME_SECTORS) for row in part]
    added = pd.DataFrame(rows, columns=["tic", "sector"]).assign(start=0, code=0)
    return pd.concat([files, added[files.columns]]).sort_values(["tic", "sector"]).reset_index(drop=True)


def cool_dwarfs():
    """TESS'in soğuk cüce kataloğu (Muirhead ve ark. 2018), aday hedef listesinin içinde."""
    text = io.BytesIO(get(f"{MAST}/catalogs/xctl/exo_CTL_08.01.csv"))
    chunks = pd.read_csv(text, header=None, usecols=[0, 2], names=["tic", "priority", "lists", "id"], chunksize=2_000_000)
    return np.concatenate([c.tic[c.lists.str.contains("cooldwarfs", na=False)].to_numpy() for c in chunks])


def star_parameters(files):
    """Yıldız bilgileri ışık eğrisi dosyasının başlığında yazar. Dosyanın yalnızca ilk 6 KB'ı istenir."""
    keys = dict(teff="TEFF", logg="LOGG", radius="RADIUS", tessmag="TESSMAG", ra="RA_OBJ", dec="DEC_OBJ")

    def one(row):
        text = get(file_url(row.tic, row.sector, row.start, row.code), {"Range": "bytes=0-5759"}).decode("ascii")
        found = {name: re.search(rf"{key:<8}= +(-?[\d.]+)", text) for name, key in keys.items()}
        return {"tic": row.tic} | {name: float(m[1]) if m else np.nan for name, m in found.items()}

    last = files.sort_values("sector").drop_duplicates("tic", keep="last")
    with ThreadPoolExecutor(64) as pool:
        stars = pd.DataFrame(pool.map(one, last.itertuples()))
    stars["mass"] = 10**stars.logg * (stars.radius * 6.957e10) ** 2 / 6.6743e-8 / 1.98841e33  # g = GM / R²
    for i, column in enumerate(LIMB, 1):
        stars[f"ld{i}"] = np.interp(stars.teff, LIMB_TEFF, column)
    return stars.dropna()


def measured_noise(tics):
    """NASA'nın her yıldız ve sektör için ölçtüğü gürültü (CDPP, ppm). Sektörlerin ortancası alınır."""
    names = re.findall(r'href="(tess\d+-s(\d+)-s(\d+)-\d+_rms-cdpp\.csv)"', get(f"{MAST}/catalogs/cdpp/").decode())
    single = [name for name, first, last in names if first == last]
    with ThreadPoolExecutor(4) as pool:
        tables = list(pool.map(lambda name: pd.read_csv(io.BytesIO(get(f"{MAST}/catalogs/cdpp/{name}")), comment="#"), single))
    table = pd.concat(t.set_axis([c.strip() for c in t.columns], axis=1) for t in tables)
    return table[table.ticid.isin(tics)].groupby("ticid").median()


def expected(stars, noise, radius, insolation):
    """Verilen gezegenin beklenen sinyal/gürültüsü ve transit sayısı."""
    period = period_at(insolation, stars)
    hours = np.clip(transit_hours(period, stars), CDPP_HOURS[0], CDPP_HOURS[-1])
    table = noise.loc[stars.tic, [c for c in noise.columns if c.startswith("rrmscdpp")]].to_numpy()
    sigma = np.array([np.interp(h, CDPP_HOURS, row) for h, row in zip(hours, table)])
    transits = stars.sectors.to_numpy() * DAYS_PER_SECTOR / period
    depth = 1e6 * (radius / SUN_RADIUS_IN_EARTHS / stars.radius) ** 2
    return depth / sigma * np.sqrt(transits), transits


def known_signals(stars):
    """NASA arşivindeki TESS adayları (TOI) ve transit yapan bilinen gezegenler. Zaman BTJD = BJD - 2457000.

    `kind`: planet, candidate veya false. Aynı yıldızda aynı periyot iki listede de varsa TOI satırı kalır,
    ama doğrulanmış gezegenler listesinde olması onu gezegen yapar.
    """
    toi = query("select tid,toi,tfopwg_disp,pl_orbper,pl_tranmid,pl_trandurh,pl_trandep,pl_rade from toi")
    toi.columns = ["tic", "name", "status", "period", "t0", "hours", "depth", "planet_radius"]
    toi["name"] = "TOI-" + toi.name.astype(str)
    planets = query("select tic_id,pl_name,pl_orbper,pl_tranmid,pl_trandur,pl_trandep,pl_rade from pscomppars where tran_flag=1")
    planets.columns = ["tic", "name", "period", "t0", "hours", "depth", "planet_radius"]
    planets["tic"] = pd.to_numeric(planets.tic.str.replace("TIC ", ""), errors="coerce")
    planets["depth"] *= 1e4  # yüzdeden ppm'e
    planets["status"] = "CP"
    both = pd.concat([toi, planets]).dropna(subset=["tic", "period", "t0"])
    both = both.reset_index(drop=True)
    both = both[both.tic.isin(stars.tic) & (both.period > 0)].astype({"tic": np.int64})
    both["t0"] -= 2457000.0
    kinds = dict(CP="planet", KP="planet", PC="candidate", APC="candidate", FP="false", FA="false")
    both["kind"] = both.status.map(kinds).fillna("candidate")
    repeated = []
    for _, rows in both.groupby("tic"):
        listed = rows[rows.index < len(toi)]
        for i, planet in rows.drop(listed.index).iterrows():
            twin = listed.index[(listed.period / planet.period - 1).abs() < 0.003]
            if len(twin):
                both.loc[twin[0], ["kind", "name"]] = "planet", f"{both.loc[twin[0], 'name']} = {planet['name']}"
                repeated.append(i)
    both = both.drop(index=repeated)
    host = stars.set_index("tic").loc[both.tic].set_index(both.index)
    both["in_search"] = both.period.between(period_at(SEARCH[1], host), period_at(SEARCH[0], host))
    # Kepler'in bulduğu birçok gezegen, TESS'in daha küçük aynasıyla görülemeyecek kadar sığ veya sönüktür.
    both["expected_transits"] = host.sectors * DAYS_PER_SECTOR / both.period
    noise = host.noise_2h * np.sqrt(2 / both.hours.fillna(transit_hours(both.period, host)))
    both["expected_snr"] = both.depth / noise * np.sqrt(both.expected_transits)
    return both.sort_values(["tic", "period"])


def deep_eclipses(tics, depth=2e4):
    """NASA'nın boru hattının, küçük bir gezegen için fazla derin tutulma gördüğü yıldızlar."""
    names = re.findall(r'href="(tess[^"]+tcestats\.csv)"', get(f"{MAST}/catalogs/tce/").decode())
    columns = ["ticid", "tce_depth", "tce_model_snr"]
    with ThreadPoolExecutor(4) as pool:
        tables = pool.map(lambda n: pd.read_csv(io.BytesIO(get(f"{MAST}/catalogs/tce/{n}")), comment="#", usecols=columns), names)
        deep = pd.concat(t[t.ticid.isin(tics) & (t.tce_depth > depth) & (t.tce_model_snr > 15)] for t in tables)
    return set(deep.ticid)


def select(n_quiet=600, seed=2028):
    """Taranacak yıldızlar, bilinen sinyalleri ve indirilecek dosyalar. Aynı tohum aynı seti verir.

    `scan` sütunu doğru olan yıldızlar taranır, `group` sütunu dolu olanlar sınavda kullanılır.
    """
    files = observed()
    files = files[files.tic.isin(cool_dwarfs())]
    stars = star_parameters(files)
    noise = measured_noise(stars.tic)
    stars = stars[stars.tic.isin(noise.index)].copy()
    stars["sectors"] = stars.tic.map(files.groupby("tic").size())
    stars["noise_2h"] = stars.tic.map(noise.rrmscdpp02p0)
    stars["best_snr"], transits = expected(stars, noise, LARGEST_PLANET, HABITABLE[1])
    stars["period_min"], stars["period_max"] = period_at(SEARCH[1], stars), period_at(SEARCH[0], stars)
    signals = known_signals(stars)

    chosen = stars["scan"] = (stars.best_snr > NEEDED_SNR) & (transits >= NEEDED_TRANSITS)
    host = stars.set_index("tic").loc[signals.tic].set_index(signals.index)
    near = signals.period.between(period_at(EXAM[1], host), period_at(EXAM[0], host))
    small = signals[(signals.kind == "planet") & near & (signals.planet_radius < 4)]
    small = small[(small.expected_snr > NEEDED_SNR) & (small.expected_transits >= NEEDED_TRANSITS)]
    planet = stars.tic.isin(small.tic)
    real = set(signals[signals.kind != "false"].tic)
    fake = (set(signals[signals.kind == "false"].tic) | deep_eclipses(stars.tic[chosen])) - real
    decoy = stars.tic.isin(fake) & (transits >= NEEDED_TRANSITS)
    # Son iki sınavın yıldızları: tarama sınırının hemen altında kalan, hiç taranmamış sakin yıldızlar. Aradaki 20 yıldız yedekti.
    spare = ~chosen & (transits >= NEEDED_TRANSITS) & (stars.sectors >= 2) & ~stars.tic.isin(signals.tic)
    spare = stars[spare & ~decoy].nlargest(2020, "best_snr").tic
    finals = {"final5": spare.iloc[:800], "final6": spare.iloc[820:]}
    stars = stars[chosen | planet | decoy | stars.tic.isin(pd.concat(finals))].sort_values("tic").reset_index(drop=True)
    stars["group"], stars["split"] = "", ""
    stars.loc[stars.tic.isin(small.tic), "group"] = "planet"
    stars.loc[stars.tic.isin(fake), "group"] = "decoy"
    clean = stars[stars.scan & ~stars.tic.isin(signals.tic) & (stars.group == "")]
    stars.loc[clean.sample(n_quiet, random_state=seed).index, "group"] = "quiet"

    rng = np.random.default_rng(seed)
    for _, rows in stars[stars.group != ""].groupby("group"):
        order = rng.permutation(rows.index)  # üçte biri ayar (dev), kalanı son sınav (test)
        stars.loc[order, "split"] = np.where(np.arange(len(order)) < round(len(order) / 3), "dev", "test")
    for name, tics in finals.items():
        stars.loc[stars.tic.isin(tics), ["group", "split"]] = "quiet", name
    return stars, signals[signals.tic.isin(stars.tic)], files[files.tic.isin(stars.tic)].sort_values(["tic", "sector"])


def add_final(stars, signals, seed=2029):
    """İkinci sınav. Hiçbir ayarda kullanılmamış sakin yıldızlardan 200'ü `tune`, 800'ü `final` bölümüne girer."""
    free = stars[stars.scan & (stars.group == "") & ~stars.tic.isin(signals.tic)].sample(1000, random_state=seed)
    stars.loc[free.index, "group"] = "quiet"
    stars.loc[free.index, "split"] = np.where(np.arange(len(free)) < 200, "tune", "final")
    return stars


def add_final2(stars, signals, seed=2030):
    """Üçüncü sınav. Kalan sakin yıldızlardan 1000'i eşiği belirler (`limit`), 800'ü sınava girer (`final2`)."""
    free = stars[stars.scan & (stars.group == "") & ~stars.tic.isin(signals.tic)].sample(1800, random_state=seed)
    stars.loc[free.index, "group"] = "quiet"
    stars.loc[free.index, "split"] = np.where(np.arange(len(free)) < 1000, "limit", "final2")
    return stars


def add_final3(stars, signals, seed=2031):
    """Dördüncü sınav. Kalan sakin yıldızlardan 800'ü `final3` bölümüne girer."""
    free = stars[stars.scan & (stars.group == "") & ~stars.tic.isin(signals.tic)].sample(800, random_state=seed)
    stars.loc[free.index, ["group", "split"]] = "quiet", "final3"
    return stars


def add_final4(stars, signals, seed=2032):
    """Beşinci sınav (çift yıldız ağı). Kalan sakin yıldızlardan 800'ü `final4` bölümüne girer."""
    free = stars[stars.scan & (stars.group == "") & ~stars.tic.isin(signals.tic)].sample(800, random_state=seed)
    stars.loc[free.index, ["group", "split"]] = "quiet", "final4"
    return stars
