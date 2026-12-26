"""Ağın eğitimi için çeşitli çift yıldızlar ve gezegenler üretir.

`cases.py` içindeki çift yıldızlar sınav sorusudur ve değişmez. Ağ yalnızca onlarla eğitilseydi o üretecin
alışkanlıklarını ezberlerdi. Burada gökyüzündeki çeşitlilik taklit edilir:

  target  : yıldızın kendisi çifttir. Küçük bir gezegen kadar sığ görünmesi için kenarından sıyırarak tutulur.
  blend   : tutulan çift, aynı piksellere düşen başka bir yıldızdır. Derin tutulmalar yıldızın ışığıyla seyrelir,
            biçimleri her türlü olabilir. O yıldızın yoğunluğu farklı olduğu için tutulmanın süresi de farklıdır.
  short   : 0,2-2 günlük çiftler, `target` veya `blend`.
  shape   : biçimi TESS'in ölçtüğü gerçek bir çift yıldızdan alınan, seyreltilmiş tutulmalar.
  planet  : gezegen. Bir bölümünde aynı yıldızda ikinci bir gezegen daha vardır.

Çiftlerin yarısında gerçek periyot, aranan aralıktaki periyodun iki katıdır: iki tutulması birbirine benzeyen çift
yıldız yarı periyotta tek bir gezegen gibi görünür. Yıldız, periyot ve derinlik dağılımları gezegenlerle aynıdır, yoksa ağ
biçime bakmak yerine "kısa periyot çifttir" gibi kestirmeler öğrenirdi.
"""
import numpy as np

from .cases import SUN_RADIUS_IN_EARTHS, _blocked
from .catalog import AU_IN_SUN_RADII, SEARCH, period_at
from .detectors import transit_duration
from .lightcurve import EXPOSURE_DAYS, LightCurve

SIZE = (0.7, 4.0)  # Dünya yarıçapı: hem gezegenin hem de gezegen sanılacak tutulmanın derinliği buradan seçilir
STRENGTH = (6.0, 100.0)  # beklenen sinyal/gürültü. Bundan zayıfı aramada bulunmaz
CIRCULAR = 5.0  # gün. Bundan kısa periyotlu çiftlerde gelgit yörüngeyi daireye çevirmiştir
KINDS = ("planet", "target", "blend", "short", "shape")
_SUB = (np.arange(7) - 3) / 7 * EXPOSURE_DAYS


def _log_uniform(rng, low, high):
    return float(np.exp(rng.uniform(np.log(low), np.log(high))))


def _mean_anomaly(true_anomaly, e):
    half = np.arctan2(np.sqrt(1 - e) * np.sin(true_anomaly / 2), np.sqrt(1 + e) * np.cos(true_anomaly / 2))
    return 2 * half - e * np.sin(2 * half)


def _dip(time, center, period, orbit, speed, impact, ratio, star):
    """Tek tür tutulmanın kestiği ışık (yıldız diskinin payı) ve süresi (gün).

    orbit : o andaki uzaklık / yıldız yarıçapı. speed: açısal hızın dairesel yörüngeye oranı.
    """
    reach = (1 + ratio) ** 2 - impact**2
    lost = np.zeros(len(time))
    if reach <= 0 or impact >= orbit:
        return lost, 0.0
    duration = 2 * np.arcsin(min(1.0, np.sqrt(reach / (orbit**2 - impact**2)))) / speed * period / (2 * np.pi)
    phase = (time - center + period / 2) % period - period / 2
    near = np.abs(phase) < min(duration / 2 + EXPOSURE_DAYS, period / 2)
    angle = 2 * np.pi * speed * (phase[near, None] + _SUB) / period
    far = np.sqrt((orbit * np.sin(angle)) ** 2 + (impact * np.cos(angle)) ** 2)
    table = np.linspace(max(0.0, impact - 1e-6), 1 + ratio, 300)
    lost[near] = np.interp(far, table, _blocked(table, ratio, star), right=0.0).mean(1)
    return lost, duration


def _transits(time, center, period, duration):
    """Veriye düşen tutulma sayısı."""
    phase = (time - center + period / 2) % period - period / 2
    return (np.abs(phase) < duration / 2).sum() * EXPOSURE_DAYS / max(duration, EXPOSURE_DAYS)


def _strength(depth, transits, duration, star):
    """Beklenen sinyal/gürültü."""
    return depth / (star["noise_2h"] * 1e-6) * np.sqrt(max(transits, 0) * duration * 12)


def eclipses(raw, star, rng, kind, shapes=None):
    """Ham eğriye bir çift yıldız ekler. Eğri ve doğru cevap: (periyot, [(an, süre), ...])."""
    for _ in range(4000):
        size = _log_uniform(rng, *SIZE)
        depth = (size / (SUN_RADIUS_IN_EARTHS * star["radius"])) ** 2
        seen = period_at(_log_uniform(rng, *SEARCH), star)  # aramanın bulacağı periyot
        double = kind != "short" and rng.random() < 0.5
        period = 2 * seen if double else _log_uniform(rng, 0.2, 2.0) if kind == "short" else seen
        brightness = rng.uniform(0.6, 1) if double or rng.random() < 0.3 else rng.uniform(0, 1)  # ikinci / birinci yüzey parlaklığı
        t0 = raw.time[0] + rng.uniform(0, period)
        if kind == "shape":
            lost, centers = _measured(raw.time, star, rng, shapes, period, t0, depth, double)
        else:
            lost, centers = _modelled(raw.time, star, rng, kind, period, t0, depth, brightness)
        if not centers:
            continue
        count = sum(_transits(raw.time, t, period, d) for t, d in centers) if double or kind == "short" else _transits(raw.time, *_first(centers, period))
        if count < 3 or not STRENGTH[0] < _strength(lost.max() * 0.7, count, centers[0][1], star) < STRENGTH[1]:
            continue
        return LightCurve(raw.time, raw.flux * (1 - lost), raw.segment), (period, centers)
    return None, None


def _first(centers, period):
    return centers[0][0], period, centers[0][1]


def _modelled(time, star, rng, kind, period, t0, depth, brightness):
    ratio = rng.uniform(0.2, 1)
    dense = 1.0
    blend = kind == "blend" or (kind == "short" and rng.random() < 0.5)
    if blend:
        dense = _log_uniform(rng, 0.05, 3)  # tutulan yıldızın yoğunluğu / yıldızımızınki
    orbit = (star["mass"] * dense * (1 + ratio) * (period / 365.25) ** 2) ** (1 / 3) * AU_IN_SUN_RADII / star["radius"]
    if orbit < 1.3 * (1 + ratio):  # değen çiftler sürekli dalgalanır, gezegene benzemez
        return None, None
    e = rng.uniform(0, 0.5) if period > CIRCULAR and rng.random() < 0.6 else 0.0
    w = rng.uniform(0, 2 * np.pi)
    near, far = (1 - e * e) / (1 + e * np.sin(w)), (1 - e * e) / (1 - e * np.sin(w))  # iki tutulmada uzaklık / a
    tried = np.linspace(max(0.0, 1 - ratio), 1 + ratio, 400)
    if blend:
        impact = rng.uniform(0, 1 + ratio)
        full = _blocked(impact, ratio, star)
    else:
        blocked = _blocked(tried, ratio, star) / (1 + brightness * ratio**2)  # eşin ışığı tutulmayı seyreltir
        impact = float(tried[np.argmin(np.abs(blocked - depth))])
        full = _blocked(impact, ratio, star)
    full = float(np.ravel(full)[0])
    if full < depth:
        return None, None
    dilution = depth / full
    speed = [np.sqrt(1 - e * e) / r**2 for r in (near, far)]
    gap = (_mean_anomaly(1.5 * np.pi - w, e) - _mean_anomaly(0.5 * np.pi - w, e)) / (2 * np.pi) % 1
    first, d1 = _dip(time, t0, period, orbit * near, speed[0], impact, ratio, star)
    other = t0 + gap * period
    second, d2 = _dip(time, other, period, orbit * far, speed[1], impact * far / near, ratio, star)
    centers = [(t0, d1)] + ([(other, d2)] if d2 > 0 and brightness > 0.05 else [])
    lost = dilution * (first + brightness * second)
    if kind == "short" or period < 2:  # yakın çiftlerde yıldızlar yumurta biçimlidir, parlaklık yörüngenin iki katı hızla dalgalanır
        swell = dilution * 1.3 * ratio * (near / orbit) ** 3
        lost = lost + swell * np.cos(4 * np.pi * (time - t0) / period)
    return lost, centers


def _measured(time, star, rng, shapes, period, t0, depth, double):
    """Gerçek bir çift yıldızın evreye göre biçimi. Süre, iki yıldızın yoğunluk farkına göre uzatılıp kısaltılır."""
    shape = shapes[rng.integers(len(shapes))]
    width = transit_duration(period, star) * shape["length"] * rng.uniform(0.8, 1.2)
    phase = (time - t0 + period / 2) % period - period / 2
    lost = np.interp(phase / width, shape["x"], shape["first"], left=0, right=0)
    centers = [(t0, width)]
    level = shape["ratio"]
    if level > 0.02:
        other = t0 + shape["gap"] * period
        away = (time - other + period / 2) % period - period / 2
        lost = lost + level * np.interp(away / width, shape["x"], shape["second"], left=0, right=0)
        centers.append((other, width))
    elif double:
        return None, None
    return depth * lost, centers


def _crossing(time, star, period, t0, radius, impact):
    """Gezegenin kestiği ışık. Çift yıldızla aynı hesaptan geçer, yoksa ağ iki hesabın küçük farklarını öğrenebilirdi."""
    orbit = (star["mass"] * (period / 365.25) ** 2) ** (1 / 3) * AU_IN_SUN_RADII / star["radius"]
    return _dip(time, t0, period, orbit, 1.0, impact, radius / (SUN_RADIUS_IN_EARTHS * star["radius"]), star)


def planet(raw, star, rng):
    """Ham eğriye gezegen ekler. Yörüngeler çoğunlukla daireye yakındır (arXiv:2305.17157), süreyi biraz değiştirir."""
    for _ in range(4000):
        radius, period = _log_uniform(rng, *SIZE), period_at(_log_uniform(rng, *SEARCH), star)
        impact, t0 = rng.uniform(0, 1), raw.time[0] + rng.uniform(0, period)
        e = min(0.6, rng.rayleigh(0.19 if rng.random() < 0.5 else 0.04))
        pace = (1 + e * np.sin(rng.uniform(0, 2 * np.pi))) / np.sqrt(1 - e * e)  # transitte yörünge hızı / dairesel hız
        seen = star | {"mass": star["mass"] * pace**3}  # hızlı geçen gezegen, yoğun bir yıldızdaki gibi kısa sürer
        depth = (radius / (SUN_RADIUS_IN_EARTHS * star["radius"])) ** 2
        duration = transit_duration(period, seen) * np.sqrt(1 - impact**2)
        count = _transits(raw.time, t0, period, max(duration, 2 * EXPOSURE_DAYS))
        if count < 3 or not STRENGTH[0] < _strength(depth, count, duration, star) < STRENGTH[1]:
            continue
        lost, duration = _crossing(raw.time, seen, period, t0, radius, impact)
        if rng.random() < 0.25:  # ikinci gezegen
            other = period * _log_uniform(rng, 1.3, 4) ** rng.choice((-1, 1))
            lost = lost + _crossing(raw.time, star, other, raw.time[0] + rng.uniform(0, other), _log_uniform(rng, 0.6, 2.5), rng.uniform(0, 0.9))[0]
        return LightCurve(raw.time, raw.flux * (1 - lost), raw.segment), (period, [(t0, duration)])
    return None, None


def caused(lc, candidate, truth, needed=0.6):
    """Adayın transitlerinin çoğu eklenen tutulmalara mı denk geliyor? Gürültüden gelen adayı ayırır."""
    period, centers = truth
    first = np.ceil((lc.time[0] - candidate.t0) / candidate.period)
    middle = candidate.t0 + candidate.period * np.arange(first, (lc.time[-1] - candidate.t0) / candidate.period + 1)
    half = candidate.duration / 2
    seen = np.searchsorted(lc.time, middle + half) > np.searchsorted(lc.time, middle - half)
    middle = middle[seen]
    if not len(middle):
        return False
    hit = np.zeros(len(middle), bool)
    for t, duration in centers:
        hit |= np.abs((middle - t + period / 2) % period - period / 2) < max(duration, candidate.duration) / 2
    return hit.mean() >= needed
