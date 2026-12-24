"""Işık eğrisi: Kepler FITS dosyalarını okur ve temizler.

Işık eğrisi, bir yıldızın parlaklığının zamana göre kaydıdır. Kepler yaklaşık
her 29,4 dakikada bir ölçüm aldı. Zaman birimi gündür (BKJD = BJD - 2454833).
"""
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from numba import njit

EXPOSURE_DAYS = 29.4244 / 60 / 24

# Kullanılamayacak ölçümlerin kalite bayrakları (Kepler Archive Manual, SAP_QUALITY):
# konum ayarı, güvenli mod, kaba nokta, Dünya'ya dönük, moment boşaltma,
# elle elenmiş, dedektör anomalisi, veri yok, itici ateşlemesi.
BAD_QUALITY = 1 | 2 | 4 | 8 | 32 | 256 | 16384 | 65536 | 1048576


@dataclass
class LightCurve:
    """Zamana göre sıralı ölçümler. `segment`, arada boşluk olmayan parçaların numarasıdır."""

    time: np.ndarray
    flux: np.ndarray
    segment: np.ndarray
    error: np.ndarray | None = None  # yalnızca temizlenmiş eğride dolu


def split_segments(time, quarter, max_gap=0.5):
    """Yarım günden uzun boşluklarda ve çeyrek değişimlerinde yeni bir parça başlatır."""
    new = np.r_[True, (np.diff(time) > max_gap) | (np.diff(quarter) != 0)]
    return np.cumsum(new) - 1


def read_fits(folder):
    """Bir yıldızın bütün çeyreklerini tek bir ham ışık eğrisinde birleştirir."""
    from astropy.io import fits

    times, fluxes, quarters = [], [], []
    for path in sorted(Path(folder).glob("*_llc.fits")):
        with fits.open(path, memmap=False) as hdu:  # Windows açık eşlenmiş dosyayı sildirmez
            data = hdu[1].data
            time = np.asarray(data["TIME"], float)
            flux = np.asarray(data["PDCSAP_FLUX"], float)
            good = (np.asarray(data["SAP_QUALITY"]) & BAD_QUALITY) == 0
            good &= np.isfinite(time) & np.isfinite(flux) & (flux > 0)
            quarter = hdu[0].header["QUARTER"]
        if good.sum() < 100:
            continue
        times.append(time[good])
        fluxes.append(flux[good] / np.median(flux[good]))
        quarters.append(np.full(good.sum(), quarter))
    if not times:
        raise ValueError(f"Kullanılabilir ölçüm yok: {folder}")
    time = np.concatenate(times)
    order = np.argsort(time, kind="stable")
    time = time[order]
    return LightCurve(time, np.concatenate(fluxes)[order], split_segments(time, np.concatenate(quarters)[order]))


@njit(cache=True)
def _trend(time, flux, half_window, step):
    """Kayan pencerede dayanıklı parabol uydurma (Tukey biweight ağırlıklı en küçük kareler).

    Pencerenin ortasındaki değer yıldızın yavaş değişimi sayılır. Parabolden uzak düşen
    noktaların ağırlığı sıfıra iner, böylece transitler eğilimi az çeker. Eğilim yavaş
    değiştiği için her `step` noktada bir hesaplanır, araları doğruyla doldurulur.
    """
    n = len(time)
    nodes = np.append(np.arange(0, n - 1, step), n - 1)
    trend = np.empty(len(nodes))
    b = c = 0.0
    lo = hi = 0
    for j, i in enumerate(nodes):
        while time[i] - time[lo] > half_window:
            lo += 1
        while hi < n and time[hi] - time[i] <= half_window:
            hi += 1
        x, y = (time[lo:hi] - time[i]) / half_window, flux[lo:hi]
        rest = y - b * x - c * x * x  # eğimin ve büküklüğün ilk tahmini önceki düğümden
        a = np.median(rest)
        scale = 5.0 * np.median(np.abs(rest - a))
        for _ in range(10):
            s0 = s1 = s2 = s3 = s4 = t0 = t1 = t2 = 0.0
            for xi, yi in zip(x, y):
                xx = xi * xi
                u = (yi - a - b * xi - c * xx) / scale if scale > 0 else 0.0
                if abs(u) < 1.0:
                    w = (1.0 - u * u) ** 2
                    s0 += w
                    s1 += w * xi
                    s2 += w * xx
                    s3 += w * xx * xi
                    s4 += w * xx * xx
                    t0 += w * yi
                    t1 += w * xi * yi
                    t2 += w * xx * yi
            # 3x3 doğrusal denklem takımı (Cramer kuralı)
            m0, m1, m2 = s2 * s4 - s3 * s3, s1 * s4 - s2 * s3, s1 * s3 - s2 * s2
            det = s0 * m0 - s1 * m1 + s2 * m2
            if det <= 1e-9 * s0**3:
                break
            previous = a
            a = (t0 * m0 - s1 * (t1 * s4 - s3 * t2) + s2 * (t1 * s3 - s2 * t2)) / det
            b = (s0 * (t1 * s4 - s3 * t2) - t0 * m1 + s2 * (s1 * t2 - t1 * s2)) / det
            c = (s0 * (s2 * t2 - t1 * s3) - s1 * (s1 * t2 - t1 * s2) + t0 * m2) / det
            if abs(a - previous) < 1e-7:
                break
        trend[j] = a
    return np.interp(time, time[nodes], trend)


def robust_sigma(values):
    """Ortanca mutlak sapmadan (MAD) standart sapma. Uç değerlerden etkilenmez."""
    return 1.4826 * np.median(np.abs(values - np.median(values)))


POINTS_3H = round(3 / 24 / EXPOSURE_DAYS)  # üç saatte altı ölçüm


def noise_3h(flux):
    """Üç saatlik ortalamaların dağılımı: bir transit süresince kalan gürültü."""
    usable = len(flux) // POINTS_3H * POINTS_3H
    return robust_sigma(flux[:usable].reshape(-1, POINTS_3H).mean(1))


def _flatten(lc, window, clip, min_length, trim):
    parts = []
    for number in np.unique(lc.segment):
        here = lc.segment == number
        time, flux = lc.time[here], lc.flux[here]
        if time[-1] - time[0] < min_length:
            continue
        step = max(1, int(window / EXPOSURE_DAYS / 12))
        flat = flux / _trend(time, flux, window / 2, step)
        sigma = robust_sigma(flat)
        keep = (flat < 1 + clip * sigma) & (time >= time[0] + trim[0]) & (time <= time[-1] - trim[1])
        count = keep.sum()
        parts.append((time[keep], flat[keep], np.full(count, number), np.full(count, sigma)))
    return LightCurve(*(np.concatenate(column) for column in zip(*parts)))


def clean(lc, windows=(0.8, 1.25, 2.0, 3.0), clip=4.0, min_length=1.0, trim=(0.3, 0.1)):
    """Yıldızın yavaş parlaklık değişimini böler, yukarı sıçramaları (parlamaları) atar.

    windows    : denenecek eğilim pencereleri (gün). Uzun pencere transiti korur, kısa pencere
                 hızlı dönen lekeli yıldızları düzeltir. Her yıldız için sinyal/gürültüyü en
                 yüksek tutan seçilir. Transit derinliğinden kalan pay, gerçek yıldızlara eklenen
                 transitlerde 1 - 0,47 / pencere olarak ölçüldü.
    clip       : bu kadar sigma YUKARI çıkan noktalar atılır. Aşağı inenler transit
                 olabileceği için hiçbir zaman atılmaz.
    min_length : bundan kısa parçalar (gün) atılır, çünkü eğilimleri güvenilir değildir.
    trim       : her parçanın başından ve sonundan atılan süre (gün). Teleskop boşluktan sonra
                 ısıl olarak oturana kadar sahte çukurlar olağanın 3-50 katı sık görülüyor.

    `error`, noktadan noktaya dağılımın yıldızın üç saatlik gürültüsüne göre büyütülmüş
    halidir. Yavaş (kırmızı) gürültü ortalama alınca azalmaz, bunu saymayan bir arama
    oynak yıldızlarda sahte gezegen bulur.
    """
    best, best_noise = None, np.inf
    for window in windows:
        flat = _flatten(lc, window, clip, min_length, trim)
        noise = noise_3h(flat.flux)
        if noise / (1 - 0.47 / window) < best_noise:
            best, best_noise = flat, noise / (1 - 0.47 / window)
            red = max(1.0, noise * np.sqrt(POINTS_3H) / np.median(flat.error))
    best.error = best.error * red
    return best
