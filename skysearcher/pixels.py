"""Kararan yıldız gerçekten hedef mi? Kepler'in piksel görüntülerinden bakar.

    python -m skysearcher.pixels 3966801 25.6957 178.19 0.14     # kepid periyot t0 süre

Transit dışındaki görüntüden transit içindeki çıkarılınca geriye yalnızca kaybolan ışık kalır. Bu fark
görüntüsü hedefin üstündeyse transit hedeftedir, yandaysa komşu bir yıldızdadır. Zayıf sinyalde tek bir
çeyreğin görüntüsü yetmez. Bu yüzden bütün çeyrekler gökyüzü koordinatlarında birlikte uydurulur:
"yıldızın görüntüsünü şu kadar kaydırırsam fark görüntüsünü ne kadar iyi açıklar?"
"""
import argparse
import re
from pathlib import Path

import numpy as np
import requests
from scipy.ndimage import shift as move

from .cases import DATA
from .lightcurve import BAD_QUALITY, robust_sigma

SITE = "https://archive.stsci.edu/missions/kepler/target_pixel_files"
REACH, STEP = 12.0, 1.0  # yay saniyesi: denenen kaymaların sınırı ve aralığı


def download_pixels(kepid, root=DATA / "pixels", session=None):
    name = f"{int(kepid):09d}"
    folder = Path(root) / name
    folder.mkdir(parents=True, exist_ok=True)
    if (folder / "done").exists():
        return folder
    session = session or requests.Session()
    url = f"{SITE}/{name[:4]}/{name}/"
    page = session.get(url, timeout=60)
    page.raise_for_status()
    for file in sorted(set(re.findall(rf"kplr{name}-\d+_lpd-targ\.fits\.gz", page.text))):
        reply = session.get(url + file, timeout=300)
        reply.raise_for_status()
        (folder / file).write_bytes(reply.content)
    (folder / "done").touch()
    return folder


def difference(path, period, t0, duration):
    """Bir çeyreğin ortalama görüntüsü, fark görüntüsü, piksel hataları ve piksel-gökyüzü dönüşümü."""
    from astropy.io import fits

    with fits.open(path, memmap=False) as hdu:
        data, head = hdu[1].data, hdu[1].header
        time, flux = np.asarray(data["TIME"], float), np.asarray(data["FLUX"], float)
        motion = np.c_[data["POS_CORR1"], data["POS_CORR2"]].astype(float)
        good = ((np.asarray(data["QUALITY"]) & BAD_QUALITY) == 0) & np.isfinite(time) & np.isfinite(motion).all(1)
        used = np.isfinite(hdu[2].data) & (hdu[2].data > 0)
        column = next(i for i in range(1, 60) if head.get(f"TTYPE{i}") == "FLUX")
        matrix = np.array([[head[f"11PC{column}"], head[f"12PC{column}"]], [head[f"21PC{column}"], head[f"22PC{column}"]]])
        matrix = matrix * np.array([[head[f"1CDLT{column}"]], [head[f"2CDLT{column}"]]]) * 3600  # piksel -> yay saniyesi
        quarter = hdu[0].header["QUARTER"]
    time, flux, motion = time[good], flux[good][:, used], motion[good]
    kept = np.isfinite(flux).all(1)
    time, flux, motion = time[kept], flux[kept], motion[kept]
    if len(time) < 100:
        return None
    lost, error = [], []
    for t in np.arange(t0 + period * np.ceil((time[0] - t0) / period), time[-1], period):
        gap = np.abs(time - t)
        inside, around = gap < 0.5 * duration, (gap > 0.7 * duration) & (gap < 0.5 * duration + 0.6)
        if inside.sum() < 2 or around.sum() < 15:
            continue
        # Yıldız transit sırasında çevredekinden çok farklı bir yere kaymışsa uydurma uzatılamaz
        low, high = motion[around].min(0), motion[around].max(0)
        slack = 0.5 * (high - low)
        inside &= ((motion > low - slack) & (motion < high + slack)).all(1)
        if inside.sum() < 2:
            continue
        design = np.c_[np.ones(len(time)), time - t, (time - t) ** 2, motion - motion[around].mean(0)]
        design = design / np.maximum(np.abs(design[around]).max(0), 1e-12)
        fit = np.linalg.lstsq(design[around], flux[around], rcond=None)[0]
        rest = flux - design @ fit
        lost.append(-rest[inside].mean(0))
        error.append(1.4826 * np.median(np.abs(rest[around]), 0) * np.sqrt(1 / inside.sum() + 1 / around.sum()))
    if not lost:
        return None
    error = np.array(error)
    error = np.maximum(error, 0.3 * np.median(error, 1, keepdims=True))  # boş piksellerin hatası sıfıra inebiliyor
    weight = 1 / error**2
    image, change, noise = (np.full(used.shape, np.nan) for _ in range(3))
    image[used] = np.median(flux, 0)
    change[used] = (np.array(lost) * weight).sum(0) / weight.sum(0)
    noise[used] = weight.sum(0) ** -0.5
    return dict(quarter=quarter, image=image, change=change, noise=noise, matrix=matrix, transits=len(lost))


def locate(parts):
    """Kararan kaynağın hedefe uzaklığı (yay saniyesi, doğu ve kuzey) ve ki-kare haritası."""
    axis = np.arange(-REACH, REACH + STEP / 2, STEP)
    top, bottom = np.zeros((len(axis), len(axis))), np.zeros((len(axis), len(axis)))
    power = np.zeros((len(axis), len(axis)))
    for part in parts:
        image = np.nan_to_num(part["image"] - np.nanpercentile(part["image"], 10))
        image[image < 0] = 0
        used = np.isfinite(part["change"])
        inverse = np.linalg.inv(part["matrix"])
        for i, north in enumerate(axis):
            for j, east in enumerate(axis):
                dx, dy = inverse @ (east, north)
                model = move(image, (dy, dx), order=1)[used] / image.sum()
                a = np.sum(model * part["change"][used] / part["noise"][used] ** 2)
                b = np.sum((model / part["noise"][used]) ** 2)
                top[i, j] += a * image.sum()  # derinlik bütün çeyreklerde aynı: akıya oranlı
                bottom[i, j] += b * image.sum() ** 2
    power = np.where(top > 0, top**2 / np.maximum(bottom, 1e-30), 0)
    i, j = np.unravel_index(power.argmax(), power.shape)
    near = power > power.max() - 2.3  # iki serbest sayı için %68 bölgesi
    grid_east, grid_north = np.meshgrid(axis, axis)
    middle = len(axis) // 2
    return {
        "east": float(axis[j]), "north": float(axis[i]), "offset": float(np.hypot(axis[i], axis[j])),
        "offset_68": float(np.sqrt(near.sum() * STEP**2 / np.pi)),
        "pixel_snr": float(np.sqrt(power.max())), "target_snr": float(np.sqrt(power[middle, middle])),
        "target_worse_by": float(power.max() - power[middle, middle]),  # hedefteyse 2,3 / 6,2 / 11,8 : 1, 2, 3 sigma
    }, power


def source(kepid, period, t0, duration):
    folder = download_pixels(kepid)
    parts = [difference(path, period, t0, duration) for path in sorted(folder.glob("*.fits.gz"))]
    parts = [part for part in parts if part is not None]
    answer, power = locate(parts)
    return answer, power, parts


def main():
    parser = argparse.ArgumentParser(description="Transitin hangi yıldızda olduğunu piksellerden bulur.")
    parser.add_argument("kepid", type=int)
    for name in ("period", "t0", "duration"):
        parser.add_argument(name, type=float)
    print(source(**vars(parser.parse_args()))[0])


if __name__ == "__main__":
    main()
