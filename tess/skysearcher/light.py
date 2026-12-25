"""Hafif arama: BLS'nin bulduğunu çok daha az işlemle bulmayı hedefler.

1. Tek tek puanla. Işık eğrisinin her noktası için "transit burada olsaydı ne kadar
   belirgin olurdu?" sorusu bir kez yanıtlanır (kümülatif toplamla, nokta sayısı kadar işlem).
2. Topla. Her periyot için bu hazır puanlar üst üste eklenir. BLS'nin her periyotta bütün
   noktaları yeniden katlamasına gerek kalmaz.
3. İncelt. Yalnızca en iyi 100 periyot ince adımlarla yeniden ölçülür. Yıldızın ortasından geçen bir
   transitten belirgin uzun süren çukurlar denenmez: dolanan küçük bir gezegen öyle bir çukur yapamaz.
4. Yokla. Transitler birbirine benzer derinlikte mi? Sinyal, içteki daha hızlı bir
   gezegenin periyodunun katı mı?
5. Çift yıldızı ayıkla. Çukur V biçimli ve bu yörünge için fazla kısa mı? Aradaki anlarda, çok
   kısa bir periyotla tekrar eden çukurlar var mı? Aynı periyotta ikinci bir çukur var mı?
6. Çıkar, yeniden ara. En güçlü sinyal açıklanınca verisi silinir. Altında gizlenen
   daha zayıf gezegenler sonraki turda görünür.
"""
import numpy as np
import pandas as pd
from numba import njit

from .cases import SUN_RADIUS_IN_EARTHS
from .detectors import transit_duration
from .evaluate import Candidate
from .lightcurve import EXPOSURE_DAYS

LARGEST_RADIUS = 4.0  # Dünya yarıçapı. Daha büyüğü aradığımız gezegen değildir.
SHORTEST_BINARY = 0.2  # gün. Periyot katı yoklaması bu periyoda kadar iner.
USUAL_FLOOR = 5.0  # periyot tablosunun olağan zemini (sinyal/gürültü)
PROMINENCE = 0.2  # zeminden yüksekliğin (sigma) puandaki payı
ODD_LENGTH = 2.0  # puandan bu kadar çarpı |ln(süre / beklenen süre)| düşülür
SLOW_NOISE = 0.5  # puandan bu kadar çarpı ln(süre / 80 dakika) düşülür: uzun çukuru yavaş gürültü kolay taklit eder
USUAL_LENGTH = 0.8  # rastgele yönlenmiş yörüngede ortalama süre / yıldızın ortasından geçen transitin süresi
SMALLEST_SNR = 5.0  # bunun altındaki sinyal gürültüden ayırt edilemez
LONGEST = 1.2  # denenen en uzun çukur / yıldızın ortasından geçen transitin süresi
STANDOUT = 8.5  # puanı bunu geçemeyen zayıf sinyal için periyot tablosu yeniden kurulmaz
FINALISTS = 15  # son ince adıma kalan tepe sayısı


def score_of(snr, floor, height, width, length):
    """Adayın puanı: sinyal/gürültünün, o periyotta gürültünün kendi başına ulaştığı zemini ne kadar aştığı.

    height : silinen sinyalden sonra ölçülen zeminden kaç sigma yüksek?
    width  : çukurun süresi (kadans). length: aynı sürenin beklenene oranı.
    """
    slow = SLOW_NOISE * np.log(width * EXPOSURE_DAYS * 24 * 60 / 80)
    return float(snr - (floor - USUAL_FLOOR) + PROMINENCE * height - ODD_LENGTH * abs(np.log(length)) - slow)


def regular_grid(lc):
    """Eğriyi eşit aralıklı kadanslara oturtur: ağırlıklı çukur derinliği ve ağırlık."""
    index = np.rint((lc.time - lc.time[0]) / EXPOSURE_DAYS).astype(np.int64)
    weight = 1 / np.asarray(lc.error, float) ** 2
    dip = np.bincount(index, weight * (1 - np.asarray(lc.flux, float)))
    return dip, np.bincount(index, weight)


def cumulative(values):
    return np.concatenate([[0.0], np.cumsum(values)])


@njit(fastmath=True, cache=True)
def _fold(dip, weight, periods, power):
    """Her periyotta, bütün başlangıç anları içindeki en yüksek (sinyal/gürültü)²."""
    n = len(dip)
    size = int(periods.max()) + 2
    top, bottom = np.empty(size, np.float32), np.empty(size, np.float32)
    for p in range(len(periods)):
        phases = int(periods[p]) + 1
        top[:phases] = 0
        bottom[:phases] = 0
        event = 0
        while True:
            start = int(event * periods[p] + 0.5)
            if start >= n:
                break
            count = min(phases, n - start)
            a, b = dip[start : start + count], weight[start : start + count]
            for j in range(count):  # bu iki toplama işlemcinin vektör komutlarıyla yapılır
                top[j] += a[j]
                bottom[j] += b[j]
            event += 1
        best = np.float32(0)
        for j in range(phases):
            gain = top[j] * abs(top[j]) / (bottom[j] + np.float32(1e-3))
            if gain > best:
                best = gain
        if best > power[p]:
            power[p] = best


def periodogram(dip_sum, weight_sum, star, oversample=1.0, width=0.75, split=2, bands=4):
    """Kaba tarama. Periyot aralığı dört banda bölünür, her bantta transit süresi sabit alınır."""
    n = len(dip_sum) - 1
    span = n * EXPOSURE_DAYS
    edges = np.geomspace(star["period_min"], min(star["period_max"], span / 2), bands + 1)
    all_periods, all_power = [], []
    for low, high in zip(edges[:-1], edges[1:]):
        middle = np.sqrt(low * high)
        duration = transit_duration(middle, star)
        periods = 1 / np.arange(1 / high, 1 / low, duration / oversample / span / middle)[::-1]
        power = np.zeros(len(periods), np.float32)
        box = max(2, round(width * duration / EXPOSURE_DAYS))
        step = max(1, round(box / split))
        start = np.arange(0, n - box + 1, step)
        dip = (dip_sum[start + box] - dip_sum[start]).astype(np.float32)
        weight = (weight_sum[start + box] - weight_sum[start]).astype(np.float32)
        _fold(dip, weight, periods / EXPOSURE_DAYS / step, power)
        all_periods.append(periods)
        all_power.append(np.sqrt(power))
    return np.concatenate(all_periods), np.concatenate(all_power)


@njit(cache=True)
def _events(dip_sum, weight_sum, period, start, width):
    """Her transitin ağırlıklı derinliği ve ağırlığı. Birimler kadans."""
    n = len(dip_sum) - 1
    count = int((n - width - start) / period) + 1
    dip, weight = np.zeros(count), np.zeros(count)
    for e in range(count):
        i = int(start + e * period + 0.5)
        if i >= 0 and i + width <= n:
            dip[e] = dip_sum[i + width] - dip_sum[i]
            weight[e] = weight_sum[i + width] - weight_sum[i]
    return dip, weight


@njit(cache=True)
def _fold_sums(dip_sum, weight_sum, period, start, width):
    """Bütün transitlerin toplam ağırlıklı derinliği ve ağırlığı."""
    dip = weight = 0.0
    for e in range(int((len(dip_sum) - 1 - width - start) / period) + 1):
        i = int(start + e * period + 0.5)
        if i + width < len(dip_sum):
            dip += dip_sum[i + width] - dip_sum[i]
            weight += weight_sum[i + width] - weight_sum[i]
    return dip, weight


@njit(cache=True)
def _snr(dip_sum, weight_sum, period, start, width):
    n = len(dip_sum) - 1
    dip = weight = 0.0
    while start < 0:
        start += period
    while True:
        i = int(start + 0.5)
        if i + width > n:
            break
        dip += dip_sum[i + width] - dip_sum[i]
        weight += weight_sum[i + width] - weight_sum[i]
        start += period
    return dip / np.sqrt(weight) if weight > 0 else 0.0


@njit(fastmath=True, cache=True)
def _best_start(dip_sum, weight_sum, period, width, step):
    """Tek periyotta en iyi başlangıç anı."""
    n = len(dip_sum) - 1 - width
    phases = int(period / step) + 1
    top, bottom = np.zeros(phases), np.zeros(phases)
    first = 0.0
    while first <= n:
        base = int(first + 0.5)
        for j in range(min(phases, (n - base) // step + 1)):
            i = base + j * step
            top[j] += dip_sum[i + width] - dip_sum[i]
            bottom[j] += weight_sum[i + width] - weight_sum[i]
        first += period
    gain = top * np.abs(top) / (bottom + 1e-3)
    return float(np.argmax(gain) * step)


@njit(cache=True)
def _sharpen(dip_sum, weight_sum, signal, shift, widest):
    """Bir sinyalin (sinyal/gürültü, periyot, an, süre) çevresinde `shift` kadanslık adımlarla daha iyisini arar."""
    best = signal
    _, center, first, middle = signal
    events = (len(dip_sum) - 1) / center
    for w in range(max(2, middle // 2), min(widest, middle * 2) + 1, max(1, middle // 4)):
        for i in range(-4, 5):
            p = center + i * shift / events
            for j in range(-5, 6):
                # periyot uzarken başlangıç geri alınır, yoksa ortadaki transitler kayar
                trial = first + j * shift - (w - middle) / 2 - i * shift / 2
                snr = _snr(dip_sum, weight_sum, p, trial, w)
                if snr > best[0]:
                    best = (snr, p, trial, w)
    return best


def consistency(dip, weight):
    """Transitlerin derinliği birbirine benziyor mu? 1 ve altı uyumlu, büyüdükçe uyumsuz.

    Derinliklerin ortalamadan sapması gürültüyle kıyaslanır (indirgenmiş ki-kare). Güçlü
    sinyallerde örnekleme farkı için derinliğin %15'i kadar pay bırakılır.
    """
    seen = weight > 0.3 * np.median(weight[weight > 0])
    if seen.sum() < 3:
        return np.inf
    dip, weight = dip[seen], weight[seen]
    mean = dip.sum() / weight.sum()
    variance = 1 / weight + (0.15 * mean) ** 2
    return float(np.sum((dip / weight - mean) ** 2 / variance) / (seen.sum() - 1))


def other_phases(dip_sum, weight_sum, period, start, width):
    """Yörüngenin geri kalanı sakin mi? Diğer evrelerin dağılımını ve en derin ikinci çukuru döndürür.

    Sakin bir yıldızda dağılım 1'e yakındır. Kendi parlaklığı titreşen yıldız her evrede çukur
    yapar, çift yıldız ise ikinci bir tutulma gösterir.
    """
    n = len(dip_sum) - 1 - width
    step = max(1, width // 2)
    phases = int(period / step)
    first = np.arange(int(n / period) + 1) * period
    index = np.rint(first[:, None] + step * np.arange(phases)[None, :]).astype(np.int64)
    inside = index <= n
    index = np.minimum(index, n)
    dip = ((dip_sum[index + width] - dip_sum[index]) * inside).sum(0)
    weight = ((weight_sum[index + width] - weight_sum[index]) * inside).sum(0)
    away = np.abs((step * np.arange(phases) - start + period / 2) % period - period / 2) > 1.5 * width
    use = away & (weight > 0.3 * np.median(weight))
    if use.sum() < 10:
        return 1.0, 0.0
    snr = dip[use] / np.sqrt(weight[use])
    return float(1.4826 * np.median(np.abs(snr - np.median(snr)))), float(snr.max())


def inner_planet(dip_sum, weight_sum, period, start, width, dip, weight):
    """Sinyal daha kısa bir periyodun katıysa o kısa periyodu döndürür, değilse kendisini.

    Aradaki anlara bakılır: orada da benzer derinlikte çukurlar varsa asıl periyot daha kısadır.
    """
    depth = dip.sum() / weight.sum()
    best, best_snr = period, dip.sum() / np.sqrt(weight.sum())
    for k in range(2, 25):
        if period / k * EXPOSURE_DAYS < 1.0:
            break
        all_dip, all_weight = _events(dip_sum, weight_sum, period / k, start % (period / k), width)
        extra_dip, extra_weight = all_dip.sum() - dip.sum(), all_weight.sum() - weight.sum()
        if extra_weight <= 0:
            continue
        snr = all_dip.sum() / np.sqrt(all_weight.sum())
        if extra_dip / np.sqrt(extra_weight) > 4 and extra_dip / extra_weight > 0.5 * depth and snr > best_snr:
            best, best_snr = period / k, snr
    return best


def multiple_of_binary(dip_sum, weight_sum, period, start, width):
    """Sinyal, çok kısa periyotlu bir çift yıldızın periyodunun katı mı?

    Periyot 2, 3, 4... parçaya bölünür ve sinyalin kendi transitleri dışındaki anlar toplanır. Gerçek bir
    gezegende oralar boştur. Çift yıldızda ise kısa periyodun bütün tutulmaları üst üste binip belirginleşir.
    `inner_planet` yoklamasından farkı, 1 günün altına inmesi ve daha sığ çukurları da yeterli sayması.
    """
    dip, weight = _fold_sums(dip_sum, weight_sum, period, start, width)
    for k in range(2, int(period * EXPOSURE_DAYS / SHORTEST_BINARY) + 1):
        all_dip, all_weight = _fold_sums(dip_sum, weight_sum, period / k, start % (period / k), width)
        extra_dip, extra_weight = all_dip - dip, all_weight - weight
        if extra_weight > 0 and extra_dip / np.sqrt(extra_weight) > 6 and extra_dip / extra_weight > 0.1 * dip / weight:
            return True
    return False


FINE = 4  # biçim yoklamasında bir kadans bu kadar parçaya bölünür
STRETCH = (0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.12, 1.25, 1.4, 1.6, 1.8)  # denenen süreler / bulunan süre


def _outline(half, duration, slope):
    """Transit biçimi, dibi 1 olan bir yamuk. slope: 0 kutu, 1 üçgen. 10 dakikalık adıma ortalanır.

    `duration`, yarı derinlikteki süredir (kadans). Değerler FINE'da bir kadans aralıklıdır.
    """
    x = np.abs((np.arange(-half, half) + 0.5)[:, None] / FINE + (np.arange(8) - 3.5) / 8)
    if slope == 0:
        return (x < duration / 2).mean(1)
    return np.clip((duration * (1 + slope) / 2 - x) / (duration * slope), 0, 1).mean(1)


def v_shape(dip_sum, weight_sum, period, start, width):
    """Üçgen, veriyi düz dipli bir çukurdan ne kadar iyi açıklıyor? Ki-kare farkı, artı ise üçgen önde.

    Transitler üst üste konur. Hem düz dipli (girişi kısa) hem üçgen biçimler farklı süre ve kaymalarla
    denenir, iki ailenin en iyileri karşılaştırılır.
    """
    half = int(np.ceil(FINE * max(1.75 * width, width / 2 + 4)))
    index = np.arange(len(dip_sum) - 1)
    middle = start + (width - 1) / 2
    phase = (index - middle + period / 2) % period - period / 2
    place = np.floor(phase * FINE).astype(np.int64) + half
    near = (place >= 0) & (place < 2 * half)
    dip = np.bincount(place[near], np.diff(dip_sum)[near], 2 * half)
    weight = np.bincount(place[near], np.diff(weight_sum)[near], 2 * half)
    all_dip, all_weight = dip.sum(), weight.sum()
    reach = int(np.ceil(FINE * (0.3 * width + 0.5)))
    best = {False: 0.0, True: 0.0}
    for slope in (0, 0.15, 0.3, 1):
        for stretch in STRETCH:
            wide = _outline(half + reach, stretch * width, slope)
            for shift in range(2 * reach + 1):
                shape = wide[shift : shift + 2 * half]
                s1, s2, sy = weight @ shape, weight @ shape**2, dip @ shape
                spread = s2 - s1 * s1 / all_weight  # zemin de serbest: ortalama çıkarılır
                gain = sy - s1 * all_dip / all_weight
                if gain > 0 and spread > 1e-6 * all_weight:
                    best[slope == 1] = max(best[slope == 1], gain * gain / spread)
    return best[True] - best[False]


def grazing_binary(dip_sum, weight_sum, period, start, width, star):
    """Çukur, yıldızın kenarını sıyıran bir çift yıldız gibi mi?

    Sıyıran tutulma hem V biçimlidir hem de yıldızın ortasından geçen bir gezegenin transitinden çok
    kısadır. İki ipucu birlikte değerlendirilir, çünkü gürültülü bir çukurda biçim tek başına yetmez.
    Sayılar `dev` yıldızlarına eklenen yapay gezegen ve çift yıldızlarda seçildi.
    """
    short = width * EXPOSURE_DAYS / transit_duration(period * EXPOSURE_DAYS, star)
    return bool(short < 0.5 + 0.015 * np.clip(v_shape(dip_sum, weight_sum, period, start, width), -10, 20))


def _same_orbit(period, width, other, n, ratios=(1.0,)):
    """İki periyot bütün gözlem boyunca birbirinden kaymıyor mu? `other`: (periyot, süre)."""
    return any(abs(period * r / other[0] - 1) * n < 2 * max(width, other[1]) for r in ratios)


def _erase(dips, weights, start, width, period=np.inf):
    """Bir transitin (periyot verilirse hepsinin) verisini siler."""
    n, margin = len(dips), width // 4 + 1
    for s in np.arange(start, n, period) if np.isfinite(period) else [start]:
        a, b = max(0, int(s + 0.5) - margin), int(s + 0.5) + width + margin
        dips[a:b] = 0
        weights[a:b] = 0


def _background(power, window=91):
    """Periyot tablosunun zemini ve dağılımı."""
    level = pd.Series(power).rolling(window, center=True, min_periods=1).median().to_numpy()
    rest = power - level
    return level + rest.mean(), rest.std()


def _peaks(score, count, apart=12):
    """Birbirinden ayrı en yüksek `count` tepe."""
    order = np.argsort(score)[::-1]
    taken = np.zeros(len(score) + 2 * apart, bool)
    chosen = []
    for i in order[: count * 40]:
        if not taken[i + apart]:
            chosen.append(i)
            taken[i : i + 2 * apart + 1] = True
            if len(chosen) == count:
                break
    return chosen


def remove_glitches(dips, weights, width, strong):
    """Eşi olmayan derin çukurları siler: gerçek bir gezegen en az üç benzer transit bırakır."""
    start = np.arange(len(dips) - width)
    dip_sum, weight_sum = cumulative(dips), cumulative(weights)
    weight = weight_sum[start + width] - weight_sum[start]
    dip = dip_sum[start + width] - dip_sum[start]
    snr = dip / np.sqrt(np.maximum(weight, 1e-3))
    events = []
    for i in np.argsort(snr)[::-1]:
        if snr[i] < strong / 2 or len(events) == 300:
            break
        if all(abs(i - j) > 2 * width for j in events):
            events.append(i)
    levels = snr[events]
    for i, level in zip(events, levels):
        if level > strong and (levels > level / 2).sum() < 3:
            _erase(dips, weights, i, width)


def _examine(dip_sum, weight_sum, periods, power, level, spread, star, peaks):
    """En iyi tepeleri inceltir, yoklamalardan geçenler arasında zeminden en çok yükselen sinyali döndürür."""

    def measured(i, signal):
        """Zeminden yükseklik, tablodaki yer, sinyal, benzemeyen transitler yüzünden azaltılmış sinyal/gürültü."""
        snr = signal[0] / np.sqrt(max(1.0, consistency(*_events(dip_sum, weight_sum, *signal[1:]))))
        return (snr - level[i]) / spread, i, signal, snr

    def widest(i):
        return max(2, int(LONGEST * transit_duration(periods[i], star) / EXPOSURE_DAYS + 0.5))

    options = []
    for i in _peaks((power - level) / spread, peaks):
        period = periods[i] / EXPOSURE_DAYS
        width = max(2, round(0.75 * transit_duration(periods[i], star) / EXPOSURE_DAYS))
        start = _best_start(dip_sum, weight_sum, period, width, max(1, width // 3))
        signal = (_snr(dip_sum, weight_sum, period, start, width), period, start, width)
        options.append(measured(i, _sharpen(dip_sum, weight_sum, signal, 1.0, widest(i))))
    options.sort(key=lambda option: -option[0])
    options = [measured(i, _sharpen(dip_sum, weight_sum, signal, 0.4, widest(i))) for _, i, signal, _ in options[:FINALISTS]]
    for height, i, (_, period, start, width), snr in sorted(options, key=lambda option: -option[0]):
        if snr < SMALLEST_SNR:
            continue
        start %= period
        dip, weight = _events(dip_sum, weight_sum, period, start, width)
        inner = inner_planet(dip_sum, weight_sum, period, start, width, dip, weight)
        noise, second = other_phases(dip_sum, weight_sum, inner, start % inner, width)
        if noise < 1.5 and second < max(6.0, 0.7 * snr):
            return height, i, snr, inner, start % inner, width, dip.sum() / weight.sum()
    return None


def light(lc, star, peaks=100, rounds=8, strong=9.0):
    """Yıldızın yaşanabilir bölge çevresindeki küçük gezegen adayları.

    peaks  : her turda inceltilecek periyot sayısı.
    strong : zeminden bu kadar sigma yükselen sinyalin ardından arama yinelenir.
    """
    dips, weights = regular_grid(lc)
    scale = np.median(weights[weights > 0])
    dips, weights = dips / np.sqrt(scale), weights / scale  # gürültü 1 olsun
    middle = transit_duration(np.sqrt(star["period_min"] * star["period_max"]), star)
    remove_glitches(dips, weights, max(2, round(0.75 * middle / EXPOSURE_DAYS)), strong)
    found, orbits, rejected = [], [], []  # orbits: bulunanların, rejected: elenenlerin (periyot, süre) değerleri
    dip_sum, weight_sum = cumulative(dips), cumulative(weights)
    periods, power = periodogram(dip_sum, weight_sum, star)
    level, spread = _background(power)
    for _ in range(rounds):
        signal = _examine(dip_sum, weight_sum, periods, power, level, spread, star, peaks)
        if signal is None:
            break
        height, place, snr, period, start, width, depth = signal
        days = period * EXPOSURE_DAYS
        floor, length = level[place], width * EXPOSURE_DAYS / transit_duration(days, star) / USUAL_LENGTH
        radius = np.sqrt(max(depth, 0) / np.sqrt(scale)) * star["radius"] * SUN_RADIUS_IN_EARTHS
        # Silinen bir sinyalin periyodunda yeniden çukur çıkması ikinci tutulmaya veya silinmeyen
        # kenarlara işaret eder. Yapay gezegenlerde hiç görülmedi. O zaman ilk sinyal de geri alınır.
        again = [i for i, orbit in enumerate(orbits) if _same_orbit(period, width, orbit, len(dips))]
        planet = (
            days >= star["period_min"]
            and radius < LARGEST_RADIUS
            and not again
            and not any(_same_orbit(period, width, orbit, len(dips), (0.5, 1.0, 2.0)) for orbit in rejected)
            and not grazing_binary(dip_sum, weight_sum, period, start, width, star)
            and not multiple_of_binary(dip_sum, weight_sum, period, start, width)
        )
        for i in reversed(again):
            del found[i], orbits[i]
        standout = score_of(snr, floor, height, width, length) > STANDOUT
        if standout:
            # Belirgin bir sinyal silinir ve zemin yeniden ölçülür. Birkaç sektörlük bir eğride güçlü bir sinyal
            # binlerce komşu periyotta da görünür, zemini kendisi yükseltir ve kendi puanını düşürür. Zayıf bir
            # sinyalde bu pahalı adım atlanır, çünkü puanı eşiğin yanına bile yaklaşamaz.
            _erase(dips, weights, start, width, period)
            dip_sum, weight_sum = cumulative(dips), cumulative(weights)
            periods, power = periodogram(dip_sum, weight_sum, star)
            level, spread = _background(power)
            height = (snr - level[place]) / spread
        if planet:
            center = lc.time[0] + (start + (width - 1) / 2) * EXPOSURE_DAYS
            score = score_of(snr, floor, height, width, length)
            found.append(Candidate(score, days, center, width * EXPOSURE_DAYS, float(snr), float(radius)))
        (orbits if planet else rejected).append((period, width))
        if not standout or height < strong:
            break
    return found
