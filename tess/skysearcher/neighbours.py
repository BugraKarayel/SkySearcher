"""Çukuru yıldızın kendisi mi, yoksa aynı piksellere ışığı düşen bir komşusu mu yapıyor?

TESS'in bir pikseli 21 açı saniyesidir. Üç piksel çevredeki yıldızların ışığı ölçüme karışır ve içlerinden biri çift yıldızsa tutulması
yıldızımızda küçük bir gezegen gibi görünür. Komşuların yeri ve parlaklığı Gaia DR3'ten bilinir (`data/neighbours.npz`). `vet.py` transit
sırasında ışığın azaldığı yeri ölçer, buradaki hesap o yeri her olasılıkla karşılaştırır:

  yeten komşu : tutulması bu derinlikte bir çukur yapabilecek kadar ışığı ölçüme giren komşu
  oran        : ölçülen yer komşuya uyuyorsa büyür, yıldıza uyuyorsa sıfıra yaklaşır (iki olasılığın oranı). Bütün yeten komşular toplanır
  elsewhere   : ln(1 + PRIOR x oran). Ağın `binary` cevabına eklenir, ikisi birlikte çift yıldız sınırını geçerse aday elenir

Komşuların sayısı tek başına kimseyi elemez: ölçülen yer yıldızın kendisiyse kalabalık bir bölgedeki gezegen de geçer. Yıldızın kendisi Gaia'da
bulunamadıysa komşuları da bilinmez, o zaman `elsewhere` boş kalır: bu sınav yapılmadı demektir, komşu yok demek değildir.

    pip install pyarrow cdshealpix
    python -m skysearcher.neighbours      # listeyi açık Gaia kopyasından yeniden kurar (5 dakika), kullanmak için gerekmez
    python -m skysearcher.neighbours --data data/new    # ikinci taramanın yıldızları için
"""
import argparse
import io
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import erf

from .cases import DATA, load_tables
from .catalog import get

TABLE = DATA / "neighbours.npz"
COLUMNS = ("tic", "east", "north", "pm_east", "pm_north", "light")  # açı saniyesi, açı saniyesi/yıl, ışık (yıldızınki 1). 16 bit yeter
EMPTY = "empty"  # bakılan, ama ışığı ölçüme karışan komşusu çıkmayan yıldızlar. Ne komşusu olan ne de burada yazan yıldız bilinmiyor
GAIA = "stpubdata/gaia/gaia_dr3/public/hats/gaia"  # Gaia DR3'ün herkese açık kopyası, gökyüzü bölmelerine ayrılmış
GAIA_YEAR, TIC_YEAR = 2016.0, 2000.0  # konumların ait olduğu yıllar. Yakın cüceler arada bir piksel kayabilir
REACH = 63.0  # açı saniyesi, üç piksel
FAINTEST = 2e-4  # bundan az ışığı karışan komşu, tam tutulsa bile aranan çukurlardan sığ kalır
SPREAD = ((0.7, 0.65), (0.3, 1.4))  # bir yıldızın görüntüsü: iki çanın payı ve genişliği (piksel). NASA'nın FLFRCSAP değerlerinden
DEEPEST = 0.5  # iki eş yıldızın birbirini tam örtmesi. Daha derini seyrektir
PRIOR = np.exp(-1)  # yeten bir komşunun çift olma payı, ağın `binary` cevabındaki bütün öteki çiftlere göre
STILL, ALIKE = 20.0, 0.5  # açı saniyesi ve parlaklık farkı: Gaia'nın hareketini ölçemediği yıldız bu kadar yakında ve benzerse yıldızın kendisidir
FLOOR = 1.0  # açı saniyesi. Ölçülen yerin, hatada görünmeyen kayması (gerçek gezegenlerde ölçüldü)


@lru_cache
def _table(path):
    with np.load(path) as saved:
        return {name: saved[name] for name in (*COLUMNS, EMPTY)}


def around(tic, year, motion=(0.0, 0.0), path=TABLE):
    """Yıldızın `year` yılındaki komşuları: yıldıza göre konumları (n, 2) ve ışıkları (n). `motion`: yıldızın kendi hareketi."""
    table = _table(path)
    rows = slice(*np.searchsorted(table["tic"], (tic, tic + 1)))
    place, speed = (np.stack([table[a][rows], table[b][rows]], 1).astype(float) for a, b in (("east", "north"), ("pm_east", "pm_north")))
    return place + speed * (year - GAIA_YEAR) - np.asarray(motion) * (year - TIC_YEAR), table["light"][rows].astype(float)


def checked(tic, path=TABLE):
    """Yıldız Gaia'da bulunup çevresine bakıldı mı? Bakılmadıysa komşusu yok değil, bilinmiyor demektir."""
    return any(tic in _table(path)[name] for name in ("tic", EMPTY))


def collected(places, aperture):
    """`places` (n, 2) pikselindeki yıldızların ışığının ne kadarı açıklığa düşer, düşen ışığın merkezi nerededir?"""
    share, center = 0.0, 0.0
    rows, columns = (np.arange(n) for n in aperture.shape)
    for part, width in SPREAD:
        x, y = (
            (erf((grid + 0.5 - at[:, None]) / width / 2**0.5) - erf((grid - 0.5 - at[:, None]) / width / 2**0.5)) / 2
            for grid, at in zip((columns, rows), places.T)
        )
        light = part * y[:, :, None] * x[:, None, :] * aperture
        share = share + light.sum((1, 2))
        center = center + np.stack([(light * columns).sum((1, 2)), (light * rows[:, None]).sum((1, 2))], 1)
    return share, center / np.maximum(share, 1e-12)[:, None]


def elsewhere(offset, weight, error, centers, ratio, depth):
    """ln(1 + PRIOR x oran): ışık başka bir yıldızdan azalıyorsa büyük, yıldızın kendisinden azalıyorsa sıfıra yakın.

    offset, weight : her sektörde ölçülen yer ve ağırlığı (sektör, 2). error: ortalamanın hatası (2)
    centers, ratio : her sektörde beklenen yerler ve ışığın yıldızınkine oranı (sektör, 1 + komşu, ...). İlk sıra yıldızın kendisi
    """
    error = np.hypot(error, FLOOR)
    away = ((offset[:, None] - centers) * weight[:, None]).sum(0) / weight.sum(0)
    misfit = ((away / error) ** 2).sum(1)
    able = np.median(ratio, 0)[1:] * DEEPEST >= depth
    odds = np.exp(np.minimum((misfit[0] - misfit[1:][able]) / 2, 50)).sum()
    # Listede olmayan bir kaynak: yeri bilinmez, REACH içinde her yerde olabilir. Ölçülen yer hiçbir yıldıza uymuyorsa bu terim büyür
    odds += 2 * np.mean(error**2) / REACH**2 * np.exp(min(misfit[0] / 2, 50))
    return float(np.log1p(PRIOR * odds))


def tess_magnitude(g, color):
    """Gaia parlaklığından TESS parlaklığı (Stassun ve ark. 2019)."""
    return np.where(np.isfinite(color), g - 0.00522555 * color**3 + 0.0891337 * color**2 - 0.633923 * color + 0.0324473, g - 0.43)


def _choose(star, near):
    """Gaia satırlarından yıldızın kendisini ayırır, geriye kalanlardan ışığı ölçüme karışabilecekleri verir."""
    east = ((near.ra - star.ra + 180) % 360 - 180) * np.cos(np.radians(star.dec)) * 3600
    place = np.stack([east, (near.dec - star.dec) * 3600], 1)
    motion = near[["pmra", "pmdec"]].fillna(0).to_numpy() / 1000
    bright = tess_magnitude(near.phot_g_mean_mag.to_numpy(float), near.bp_rp.to_numpy(float))
    # Yıldızın kendisi: 2000 yılına geri götürülünce TIC konumuna ve parlaklığına en çok uyan
    distance = np.hypot(*(place - motion * (GAIA_YEAR - TIC_YEAR)).T)
    unlike = distance + 2 * np.nan_to_num(np.abs(bright - star.tessmag), nan=5.0)
    own = np.argmin(unlike)
    if distance[own] > 4 + 20 * np.hypot(*motion[own]) or not abs(bright[own] - star.tessmag) < 2.5:
        # Hareketi bilinmeyen yıldız 2000 yılına geri götürülemez, yerinden kaymış görünür. Tek bir benzeri varsa odur
        like = np.flatnonzero(near.pmra.isna() & (distance < STILL) & (np.abs(bright - star.tessmag) < ALIKE))
        if len(like) != 1:
            return None
        own = like[0]
    apart = place - place[own]
    light = np.nan_to_num(10 ** (-0.4 * (bright - star.tessmag)))
    share = collected(np.concatenate([[[5.0, 5.0]], 5 + apart / 21]), np.hypot(*np.mgrid[-5:6, -5:6]) < 2.6)[0]  # geniş bir açıklıkta
    keep = (np.arange(len(near)) != own) & (np.hypot(*apart.T) < REACH) & (light * share[1:] / share[0] > FAINTEST)
    return np.column_stack([np.full(keep.sum(), star.tic), place[keep], motion[keep], light[keep]])


def build(stars, workers=16):
    """Yıldızların komşularını Gaia DR3'ten toplar. Yalnızca gereken gökyüzü bölmeleri ve sütunlar okunur.

    Yanında komşusu çıkmayan yıldızların numaraları verilir. Gaia'da kendisi bulunamayan yıldız ikisinde de yer almaz.
    """
    import pyarrow.fs as fs
    import pyarrow.parquet as parquet
    from astropy import units
    from astropy.coordinates import Latitude, Longitude
    from cdshealpix.nested import cone_search

    disk = fs.S3FileSystem(anonymous=True, region="us-east-1")
    listed = pd.read_csv(io.BytesIO(get(f"https://stpubdata.s3.amazonaws.com/{GAIA.split('/', 1)[1]}/partition_info.csv")))
    parts = set(zip(listed.Norder, listed.Npix))
    radius = 2 * REACH / 3600
    wanted = {}  # bölme -> yıldız -> o bölmedeki gökyüzü aralıkları (29. düzey)
    for star in stars.itertuples():
        cells, levels, _ = cone_search(Longitude(star.ra, units.deg), Latitude(star.dec, units.deg), radius * units.deg, 12)
        for low, high in ((int(c) << 2 * (29 - int(k)), int(c) + 1 << 2 * (29 - int(k))) for c, k in zip(cells, levels)):
            part = next((k, low >> 2 * (29 - k)) for k in range(13) if (k, low >> 2 * (29 - k)) in parts)
            wanted.setdefault(part, {}).setdefault(star.Index, []).append((low, high))

    def read(job):
        (order, pixel), inside = job
        path = f"{GAIA}/dataset/Norder={order}/Dir={pixel // 10000 * 10000}/Npix={pixel}.parquet"
        file = parquet.ParquetFile(disk.open_input_file(path), pre_buffer=True)
        column, found = file.schema_arrow.names.index("_healpix_29"), []
        for group in range(file.metadata.num_row_groups):
            edges = file.metadata.row_group(group).column(column).statistics
            here = [i for i, ranges in inside.items() if any(low <= edges.max and high > edges.min for low, high in ranges)]
            if here:
                table = file.read_row_group(group, columns=["ra", "dec", "pmra", "pmdec", "phot_g_mean_mag", "bp_rp"]).to_pandas().sort_values("dec")
            for i in here:
                star = stars.loc[i]
                near = table.iloc[slice(*np.searchsorted(table.dec, (star.dec - radius, star.dec + radius)))]
                found.append((i, near[np.abs((near.ra - star.ra + 180) % 360 - 180) * np.cos(np.radians(star.dec)) < radius]))
        return found

    rows = {}
    with ThreadPoolExecutor(workers) as pool:
        for found in pool.map(read, wanted.items()):
            for i, near in found:
                rows.setdefault(i, []).append(near)
    chosen = {i: _choose(stars.loc[i], pd.concat(near)) for i, near in rows.items()}
    chosen = {stars.tic[i]: rows for i, rows in chosen.items() if rows is not None}
    lost = sorted(set(stars.tic) - set(chosen))
    print(f"{len(stars)} yıldızın {len(lost)} tanesi Gaia'da bulunamadı:", *lost)
    empty = np.array(sorted(tic for tic, rows in chosen.items() if not len(rows)), np.int64)
    return np.concatenate([np.empty((0, len(COLUMNS))), *chosen.values()]), empty


def main():
    parser = argparse.ArgumentParser(description="Komşu yıldızların listesini kurar.")
    parser.add_argument("--data", type=Path, default=DATA, help="başka bir yıldız setinin klasörü, örneğin data/new")
    args = parser.parse_args()
    sets = (DATA, DATA / "real", DATA / "hosts") if args.data == DATA else (args.data,)
    stars = pd.concat([load_tables(folder)[0] for folder in sets]).drop_duplicates("tic").reset_index(drop=True)
    table, empty = build(stars)
    table = table[np.lexsort((-table[:, 5], table[:, 0]))]  # yıldız sırasıyla, her yıldızda parlaktan sönüğe
    target = args.data / TABLE.name
    columns = {name: table[:, i].astype(np.int64 if i == 0 else np.float16) for i, name in enumerate(COLUMNS)}
    np.savez_compressed(target, **columns, **{EMPTY: empty})
    print(f"{len(table)} komşu yazıldı: {target}")


if __name__ == "__main__":
    main()
