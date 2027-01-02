"""Işık eğrisi: TESS FITS dosyalarını okur ve temizler.

Işık eğrisi, bir yıldızın parlaklığının zamana göre kaydıdır. TESS seçilmiş yıldızları 2 dakikada bir
ölçer, burada beş ölçüm birleştirilip 10 dakikalık adımlara indirilir. Yıldızın 2 dakikalık ölçümü olmayan
sektörlerde, aynı ekibin tam kare görüntülerden çıkardığı eğriler (TESS-SPOC) kullanılır. Küçük, soğuk yıldızlarda transit
1-3 saat sürer: Kepler'in yarım saatlik adımı ona yalnızca 2-6 nokta verirdi. Zaman birimi gündür
(BTJD = BJD - 2457000).
"""
from dataclasses import dataclass

import numpy as np
from numba import njit

EXPOSURE_DAYS = 10 / 60 / 24

# Kullanılamayacak ölçümlerin kalite bayrakları. TESS ekibinin önerdiği maske: konum ayarı, güvenli mod,
# kaba nokta, Dünya'ya dönük, güneş ışığı parlaması, moment boşaltma, elle elenmiş, ani sıçrama,
# saçılmış ışık, hatalı kalibrasyon.
BAD_QUALITY = 1 | 2 | 4 | 8 | 16 | 32 | 128 | 512 | 4096 | 16384
FLARE_SIGMA = 5.0  # 10 dakikalık adıma inmeden önce, yarım saatlik ortancadan bu kadar yukarı çıkan nokta atılır

# Dalga ayıklama: hızlı dönen lekeli yıldızların parlaklığı düzenli dalgalanır.
CHUNK = 14.0  # dalgalar bu uzunlukta (gün) parçalarda aranır, çünkü lekeler değişir
SLOWEST, FASTEST = 0.4, 8.0  # aranan dalgalar (günde devir)
CLEAR = 5.0  # dalganın genliği, tipik genliğin en az bu kadar katı olmalı
WAVES = 6  # bir parçadan en çok bu kadar dalga çıkarılır
WAVE_COST = 0.05  # çıkarılan her dalganın transit derinliğinden götürdüğü pay
RESTLESS = 1.3  # yavaş gürültüsü bu oranı geçen eğride dalga aranır
WORTHWHILE = 0.95  # gürültü en az %5 azalmıyorsa eski eğri kalır
BIN = max(1, round(1 / 24 / EXPOSURE_DAYS))  # dalga aranırken birleştirilen ölçüm sayısı (bir saat)


@dataclass
class LightCurve:
    """Zamana göre sıralı ölçümler. `segment`, arada boşluk olmayan parçaların numarasıdır."""

    time: np.ndarray
    flux: np.ndarray
    segment: np.ndarray
    error: np.ndarray | None = None  # yalnızca temizlenmiş eğride dolu


def split_segments(time, sector, max_gap=0.5):
    """Yarım günden uzun boşluklarda ve sektör değişimlerinde yeni bir parça başlatır."""
    new = np.r_[True, (np.diff(time) > max_gap) | (np.diff(sector) != 0)]
    return np.cumsum(new) - 1


def read_sector(content):
    """Bir sektörün FITS dosyasını 10 dakikalık adımlara indirir: zaman ve bağıl parlaklık.

    2 dakikalık dosyada bir adıma beş ölçüm düşer. Tam kare görüntülerden çıkarılan eğrilerde (TESS-SPOC) adıma
    56. sektörden itibaren üç, 27-55. sektörlerde bir ölçüm düşer.
    """
    import io

    from astropy.io import fits
    from scipy.ndimage import median_filter

    with fits.open(io.BytesIO(content)) as hdu:
        data = hdu[1].data
        time = np.asarray(data["TIME"], float)
        flux = np.asarray(data["PDCSAP_FLUX"], float)
        good = (np.asarray(data["QUALITY"]) & BAD_QUALITY) == 0
    good &= np.isfinite(time) & np.isfinite(flux)
    time, flux = time[good], flux[good]
    each = max(1, round(EXPOSURE_DAYS / np.median(np.diff(time)))) if len(time) > 1 else 1  # adıma düşen ölçüm
    if len(time) < 100 * each or np.median(flux) <= 0:
        return np.empty(0), np.empty(0)
    flux = flux / np.median(flux)
    if each > 1:
        rest = flux - median_filter(flux, 3 * each)
        calm = rest < FLARE_SIGMA * robust_sigma(rest)  # yalnızca yukarı: aşağı inenler transit olabilir
        time, flux = time[calm], flux[calm]
    step = np.floor((time - time[0]) / EXPOSURE_DAYS + (each == 1) / 2).astype(np.int64)
    count = np.bincount(step)
    full = count >= 0.6 * each  # beş ölçümden en az üçü, üç ölçümden en az ikisi yerinde olmalı
    return (np.bincount(step, time)[full] / count[full], np.bincount(step, flux)[full] / count[full])


def join_sectors(sectors):
    """{sektör: (zaman, parlaklık)} sözlüğünden tek bir ham eğri."""
    sectors = {number: s for number, s in sorted(sectors.items()) if len(s[0]) >= 100}
    if not sectors:
        raise ValueError("Kullanılabilir ölçüm yok")
    time = np.concatenate([t for t, _ in sectors.values()])
    number = np.concatenate([np.full(len(t), n) for n, (t, _) in sectors.items()])
    return LightCurve(time, np.concatenate([f for _, f in sectors.values()]), split_segments(time, number))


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


POINTS_3H = round(3 / 24 / EXPOSURE_DAYS)  # üç saatteki ölçüm sayısı


def noise_3h(flux):
    """Üç saatlik ortalamaların dağılımı: bir transit süresince kalan gürültü. Üç saatlik ölçüm yoksa 0."""
    usable = len(flux) // POINTS_3H * POINTS_3H
    if not usable:
        return 0.0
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
        if sigma < 1e-9:  # değişmeyen parlaklık: kalan fark yuvarlama hatasıdır, gürültü ölçülemez
            continue
        keep = (flat < 1 + clip * sigma) & (time >= time[0] + trim[0]) & (time <= time[-1] - trim[1])
        count = keep.sum()
        parts.append((time[keep], flat[keep], np.full(count, number), np.full(count, sigma)))
    if not parts:
        return LightCurve(lc.time[:0], lc.flux[:0], lc.segment[:0], lc.flux[:0])
    return LightCurve(*(np.concatenate(column) for column in zip(*parts)))


def _find_waves(time, flux):
    """Bir parçadaki belirgin dalgaları bulur: noktalardaki toplam dalga ve dalga sayısı.

    Dalgalar en güçlüden başlayarak tek tek aranır (ayrık Fourier dönüşümünün tepesi), her seferinde hepsi
    kübik bir zeminle birlikte yeniden uydurulur. Parlamalar ve transitler uydurmanın dışında bırakılır.
    """
    length, width = time[-1] - time[0], BIN * EXPOSURE_DAYS
    place = ((time - time[0] + EXPOSURE_DAYS / 2) / width).astype(np.int64)  # `BIN` ölçüm bir kutuda
    count = np.bincount(place)
    value = np.bincount(place, flux - np.median(flux)) / np.maximum(count, 1)
    even = (np.arange(len(count)) + 0.5) * width - (length + EXPOSURE_DAYS) / 2  # eşit aralıklı kutu ortaları
    middle = np.bincount(place, time - time[0] - length / 2) / np.maximum(count, 1)  # ölçümlerin gerçek ortası
    first, step = max(SLOWEST, 1 / length), 1 / (4 * length)
    trial = first + step * np.arange(max(3, int((FASTEST - first) / step)))
    turn = np.exp(-2j * np.pi * np.outer(trial, even))

    def columns(t):
        waves = [f(2 * np.pi * rate * t) for rate in found for f in (np.cos, np.sin)]
        return np.column_stack([(2 * t / length) ** k for k in (3, 2, 1, 0)] + waves)

    def fit():
        basis = columns(middle)
        heavy = basis * weight[:, None]
        size = np.linalg.lstsq(heavy.T @ basis, heavy.T @ value, rcond=None)[0]
        return size, basis @ size

    found, weight = [], count.astype(float)
    size, model = fit()
    while len(found) < WAVES:
        rest = value - model
        weight = count * (np.abs(rest) < 4 * robust_sigma(rest[count > 0]))
        amplitude = np.abs(turn @ (weight * rest))
        i = int(np.argmax(amplitude))
        if weight.sum() == 0 or amplitude[i] < CLEAR * np.median(amplitude):
            break
        before, peak, after = amplitude[max(i - 1, 0)], amplitude[i], amplitude[min(i + 1, len(trial) - 1)]
        bend = before - 2 * peak + after  # tepenin yeri, üç noktadan geçen parabolden
        found.append(trial[i] + step * (np.clip((before - after) / (2 * bend), -0.5, 0.5) if bend < 0 else 0))
        size, model = fit()
    # Ortalama almak hızlı dalgayı biraz bastırır. Bulunan genlik bunun tersiyle çarpılır.
    half = np.pi * np.repeat(found, 2) * EXPOSURE_DAYS
    size[4:] /= np.sin(BIN * half) / (BIN * np.sin(half))
    return columns(time - time[0] - length / 2)[:, 4:] @ size[4:], len(found)


def remove_waves(lc):
    """Yıldızın dönmesinden gelen düzenli dalgaları çıkarır: yeni eğri ve bölüm başına ortalama dalga sayısı.

    Lekeler haftalar içinde değişir. Bu yüzden uzun parçalar yarı yarıya örtüşen bölümlere ayrılır ve
    bölümden bölüme yumuşak geçilir.
    """
    total, share = np.zeros(len(lc.time)), np.zeros(len(lc.time))
    counts = []
    for number in np.unique(lc.segment):
        here = np.flatnonzero(lc.segment == number)
        time = lc.time[here]
        length = time[-1] - time[0]
        if length < 2:
            continue
        parts = max(1, int(np.ceil(length / (CHUNK / 2) - 1.2)))
        hop = length / (parts + 1) if parts > 1 else length
        for p in range(parts):
            start = time[0] + p * hop
            inside = here[(time >= start) & (time <= start + 2 * hop)] if parts > 1 else here
            if len(inside) < 50:
                continue
            wave, count = _find_waves(lc.time[inside], lc.flux[inside])
            counts.append(count)
            away = lc.time[inside] - (start + hop)  # bölümün ortasına uzaklık
            alone = (parts == 1) | ((p == 0) & (away < 0)) | ((p == parts - 1) & (away > 0))
            w = np.where(alone, 1.0, np.maximum(1e-3, 1 - np.abs(away) / hop))
            total[inside] += w * wave
            share[inside] += w
    flux = lc.flux - total / np.where(share > 0, share, 1)
    return LightCurve(lc.time, flux, lc.segment), sum(counts) / max(1, len(counts))


def _flatten_best(lc, windows, clip, min_length, trim):
    """Yıldıza en uygun pencereyle düzleştirilmiş eğri, gürültüsü ve yavaş gürültünün beklenene oranı.

    Uzun pencereden kısaya doğru denenir. Sakin bir yıldızda pencereyi kısaltmak işe yaramadığı anda durulur:
    işin çoğunu tutan kısa pencereler nadiren hesaplanır. Oynak yıldızda hepsi denenir.
    """
    best, best_noise, red = None, np.inf, 1.0
    for window in windows:
        flat = _flatten(lc, window, clip, min_length, trim)
        if not len(flat.time):
            best = best or flat  # kullanılabilir parça yoksa sonuç boş eğridir
            continue
        noise = noise_3h(flat.flux) / (1 - 0.47 / window)
        if noise < best_noise:
            best, best_noise = flat, noise
            red = max(1.0, noise * (1 - 0.47 / window) * np.sqrt(POINTS_3H) / np.median(flat.error))
        elif red < RESTLESS:
            break
    return best, best_noise, red


def clean(lc, windows=(3.0, 2.0, 1.25, 0.8), clip=4.0, min_length=1.0, trim=(0.3, 0.1)):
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

    Bir iki günde bir dönen lekeli yıldızda hiçbir pencere yetmez: parabol dalgayı izleyemez. Öyle bir eğriden
    önce düzenli dalgalar çıkarılır (`remove_waves`). Sonuç ancak gürültü belirgin azalıyorsa kullanılır.

    `error`, noktadan noktaya dağılımın yıldızın üç saatlik gürültüsüne göre büyütülmüş
    halidir. Yavaş (kırmızı) gürültü ortalama alınca azalmaz, bunu saymayan bir arama
    oynak yıldızlarda sahte gezegen bulur.

    Bir günden uzun parçası olmayan veya parlaklığı hiç değişmeyen eğride sonuç boştur.
    """
    best, noise, red = _flatten_best(lc, windows, clip, min_length, trim)
    if red > RESTLESS:
        calm, waves = remove_waves(lc)
        calm = _flatten_best(calm, windows, clip, min_length, trim)
        if calm[1] / (1 - WAVE_COST * waves) < WORTHWHILE * noise:
            best, noise, red = calm
    best.error = best.error * red
    return best


def without(lc, signals, margin=0.015):
    """Eğri, verilen sinyallerin transitleri atılmış olarak. Süresi bilinmeyen transit 3 saat sayılır."""
    keep = np.ones(len(lc.time), bool)
    for s in signals:
        half = 0.6 * (s.hours if s.hours > 0 else 3.0) / 24 + margin
        keep &= np.abs((lc.time - s.t0 + s.period / 2) % s.period - s.period / 2) > half
    return LightCurve(lc.time[keep], lc.flux[keep], lc.segment[keep], None if lc.error is None else lc.error[keep])
