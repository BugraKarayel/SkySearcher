"""Bir adayı ağın görebileceği küçük resimlere çevirir.

Fikir AstroNet-Triage-v2 (arXiv:2301.01371) ve ExoMiner++ (arXiv:2502.09790) ağlarından: uzman bir insanın baktığı
şekiller ayrı ayrı verilir. Bir adayın beş yakın görünüşü vardır:

  all      : bütün transitler üst üste
  deeper   : tek ve çift numaralı transitlerden derin olan grup. Yarı periyotta bulunan çift yıldızda bu ikisi iki ayrı
  shallower: tutulmadır, yani derinlikleri veya süreleri farklı olabilir
  second   : yörüngenin geri kalanındaki en belirgin çukur
  opposite : yarım periyot sonrası. Dairesel yörüngede ikinci tutulma tam buraya düşer

Yatay eksen, yıldızın tam ortasından geçen bir gezegenin transit süresiyle (T0) ölçülür. Böylece "bu yörünge için fazla kısa"
ve "V biçimli" özellikleri her yıldızda aynı yerde görünür. Her kutuda iki sayı vardır: derinliğe bölünmüş çukur ve o kutuya ne kadar
güvenileceği (0-1). Gürültülü veya boş kutu sıfıra çekilir. Bir de bütün yörüngenin iki periyotluk görünüşü ve sayılar verilir.
"""
import numpy as np

from .cases import SUN_RADIUS_IN_EARTHS
from .detectors import transit_duration
from .lightcurve import EXPOSURE_DAYS

BINS, REACH = 45, 1.8  # yakın görünüş: kutu sayısı ve iki yana kaç T0
WIDE = 128  # iki periyotluk görünüşün kutu sayısı
LOCAL = ("all", "deeper", "shallower", "second", "opposite")
NUMBERS = (
    "length", "log_period", "inner", "snr", "log_depth", "radius", "star_radius", "teff", "transits",
    "odd_even", "odd_ratio", "second_snr", "second_ratio", "second_phase", "opposite_ratio", "scatter", "spread",
)


def _close(phase, dip, weight, unit, depth):
    """Yakın görünüş: (2, BINS)."""
    place = np.floor((phase / unit + REACH) / (2 * REACH) * BINS).astype(np.int64)
    inside = (place >= 0) & (place < BINS)
    w = np.bincount(place[inside], weight[inside], BINS)
    d = np.bincount(place[inside], (weight * dip)[inside], BINS)
    trust = w * depth**2 / (1 + w * depth**2)  # 1 / (1 + (hata / derinlik)²)
    return np.stack([np.clip(d / np.maximum(w, 1e-30) / depth, -4, 4) * trust, trust])


def _boxes(phase, dip, weight, period, width):
    """Yörünge boyunca yarım transit adımlarla kayan kutuların derinliği ve ağırlığı."""
    count = max(8, int(round(period / (width / 2))))
    place = np.floor((phase / period + 0.5) * count).astype(np.int64) % count
    w, d = np.bincount(place, weight, count), np.bincount(place, weight * dip, count)
    return d + np.roll(d, -1), w + np.roll(w, -1), (np.arange(count) + 1) / count - 0.5


def views(lc, c, star):
    """`c`: period, t0, duration (gün) ve snr alanları olan aday. Yakın görünüşler, geniş görünüş ve sayılar."""
    dip, weight = 1 - lc.flux, 1 / lc.error**2
    unit = transit_duration(c.period, star)
    turn = np.round((lc.time - c.t0) / c.period)
    phase = lc.time - c.t0 - turn * c.period
    inside = np.abs(phase) <= max(c.duration, 2 * EXPOSURE_DAYS) / 2
    total = weight[inside].sum()
    depth = max((weight * dip)[inside].sum() / max(total, 1e-30), 1e-6)

    # Tek tek transitler
    number, at = np.unique(turn[inside].astype(np.int64), return_inverse=True)
    w = np.bincount(at, weight[inside])
    d = np.bincount(at, (weight * dip)[inside]) / w
    full = w > 0.3 * np.median(w)
    scatter = np.sum(w[full] * (d[full] - depth) ** 2) / max(1, full.sum() - 1)
    odd = number % 2 != 0
    if odd.any() and not odd.all():
        first, last = (np.average(d[k], weights=w[k]) for k in (odd, ~odd))
        odd_even = abs(first - last) / np.sqrt(1 / w[odd].sum() + 1 / w[~odd].sum())
        odd_ratio, deeper_odd = min(first, last) / max(first, last, 1e-9), first > last
    else:
        odd_even, odd_ratio, deeper_odd = 0.0, 1.0, bool(odd.all())
    deeper = (turn % 2 != 0) == deeper_odd

    # Yörüngenin geri kalanı
    box_dip, box_weight, middle = _boxes(phase, dip, weight, c.period, c.duration)
    usable = box_weight > 0.3 * np.median(box_weight)
    signal = np.where(usable, box_dip / np.sqrt(np.maximum(box_weight, 1e-30)), 0.0)
    away = usable & (np.abs(middle) * c.period > 1.5 * c.duration)
    spread = 1.4826 * np.median(np.abs(signal[away] - np.median(signal[away]))) if away.sum() > 5 else 1.0
    best = int(np.argmax(np.where(away, signal, -np.inf)))
    second, second_depth = signal[best], box_dip[best] / max(box_weight[best], 1e-30)
    far = middle[best]  # evresi, -0,5 ile 0,5 arası
    second_phase = (phase - far * c.period + c.period / 2) % c.period - c.period / 2
    opposite_phase = phase % c.period - c.period / 2
    half = np.abs(opposite_phase) <= c.duration / 2
    opposite = (weight * dip)[half].sum() / weight[half].sum() if half.any() else 0.0

    close = np.stack([
        _close(phase, dip, weight, unit, depth),
        _close(phase[deeper], dip[deeper], weight[deeper], unit, depth),
        _close(phase[~deeper], dip[~deeper], weight[~deeper], unit, depth),
        _close(second_phase, dip, weight, unit, depth),
        _close(opposite_phase, dip, weight, unit, depth),
    ])

    # İki periyotluk görünüş: her kutuda en belirgin çukur ve ortalama, transitin kendisine bölünmüş
    double = (lc.time - c.t0 - (0 if deeper_odd else c.period)) % (2 * c.period) - c.period
    box_dip, box_weight, middle = _boxes(double, dip, weight, 2 * c.period, c.duration)
    usable = box_weight > 0.3 * np.median(box_weight)
    signal = np.where(usable, box_dip / np.sqrt(np.maximum(box_weight, 1e-30)), 0.0)
    snr = max(depth * np.sqrt(total), 1.0)
    place = np.minimum(((middle + 0.5) * WIDE).astype(np.int64), WIDE - 1)
    top, count = np.zeros(WIDE), np.bincount(place, minlength=WIDE)
    np.maximum.at(top, place, signal)
    wide = np.stack([top / snr, np.bincount(place, signal, WIDE) / np.maximum(count, 1) / snr])

    numbers = np.array([
        np.log(c.duration / unit), np.log(c.period), np.log(c.period / star["period_min"]), np.log(snr), np.log(depth),
        np.sqrt(depth) * star["radius"] * SUN_RADIUS_IN_EARTHS, star["radius"], star["teff"] / 1000, np.log(full.sum()),
        min(odd_even, 20.0), np.clip(odd_ratio, -1, 1), np.clip(second, -5, 30), np.clip(second_depth / depth, -1, 2),
        0.5 - abs(far), np.clip(opposite / depth, -2, 2), np.log(max(scatter, 0.05)), min(spread, 5.0),
    ])
    return close.astype(np.float32), wide.astype(np.float32), numbers.astype(np.float32)
