"""Arama yöntemleri. Hepsi aynı biçimdedir: detector(lc, star) -> [Candidate, ...]"""
import warnings

import numpy as np
import pandas as pd

from .cases import AU_IN_SUN_RADII
from .evaluate import Candidate


def transit_duration(period, star):
    """Yıldızın tam ortasından geçen, dairesel yörüngeli bir gezegenin transit süresi (gün)."""
    distance = (star["mass"] * (period / 365.25) ** 2) ** (1 / 3) * AU_IN_SUN_RADII
    return period / np.pi * star["radius"] / distance


def frequency_grid(lc, star, oversample=2):
    """Hiçbir transiti kaçırmayacak kadar sık periyot listesi.

    Komşu iki periyot, bütün gözlem boyunca birbirinden en çok transit süresinin
    1 / oversample'ı kadar kaymalıdır. Bu yüzden adım frekansta süre / (periyot x gözlem) olur.
    """
    span = lc.time[-1] - lc.time[0]
    longest = min(star["period_max"], span / 2)
    grid, frequency = [], 1 / longest
    while frequency < 1 / star["period_min"]:
        block = np.arange(256)
        step = transit_duration(1 / frequency, star) * frequency / span / oversample
        grid.append(frequency + step * block)
        frequency = grid[-1][-1] + step
    frequencies = np.concatenate(grid)
    return 1 / frequencies[frequencies < 1 / star["period_min"]][::-1]


def detection_efficiency(power, oversample=2):
    """SDE: en yüksek tepe, periyot tablosunun geri kalanından kaç sigma yukarıda?

    Uzun periyotlara doğru yükselen zemin, kayan ortancayla çıkarılır (Hippke ve Heller 2019).
    """
    ground = pd.Series(power).rolling(30 * oversample + 1, center=True, min_periods=1).median().to_numpy()
    flat = power - ground
    return (flat - flat.mean()) / flat.std()


def observed_transits(lc, period, t0, duration):
    """İçine en az bir ölçüm düşen transit sayısı."""
    number = np.round((lc.time - t0) / period)
    return len(np.unique(number[np.abs(lc.time - t0 - number * period) < duration / 2]))


def bls_power(lc, star):
    from astropy.timeseries import BoxLeastSquares

    middle = transit_duration(np.sqrt(star["period_min"] * star["period_max"]), star)
    durations = middle * np.array([0.5, 0.75, 1.1])
    return BoxLeastSquares(lc.time, lc.flux, lc.error).power(frequency_grid(lc, star), durations, oversample=5)


def pick(lc, power, score):
    """En yüksek puanlı, en az üç transiti ölçülmüş aday."""
    for i in np.argsort(score)[::-1][:2000]:
        found = float(power.period[i]), float(power.transit_time[i]), float(power.duration[i])
        if power.depth[i] > 0 and observed_transits(lc, *found) >= 3:
            return [Candidate(float(score[i]), *found)]
    return []


def bls(lc, star):
    """Box Least Squares (Kovács ve ark. 2002): katlanmış eğride kutu biçiminde çukur arar."""
    power = bls_power(lc, star)
    return pick(lc, power, detection_efficiency(np.nan_to_num(np.asarray(power.depth_snr))))


def _tls(lc, star, backend):
    from transitleastsquares import transitleastsquares

    radius, mass = star["radius"], star["mass"]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # "transit bulunamadı" uyarıları
        found = transitleastsquares(lc.time, lc.flux, lc.error, verbose=False).power(
            R_star=radius, R_star_min=0.8 * radius, R_star_max=1.2 * radius,
            M_star=mass, M_star_min=0.8 * mass, M_star_max=1.2 * mass,
            period_min=star["period_min"], period_max=star["period_max"], n_transits_min=3,
            use_threads=1, show_progress_bar=False, backend=backend,
        )  # fmt: skip
    if not np.isfinite([found.SDE, found.period, found.T0, found.duration]).all():
        return []
    return [Candidate(float(found.SDE), float(found.period), float(found.T0), float(found.duration))]


def tls(lc, star):
    """Transit Least Squares (Hippke ve Heller 2019): kutu yerine gerçek transit biçimi arar."""
    return _tls(lc, star, "fused-pl")


def tls_events(lc, star):
    """TLS'nin hızlı biçimi: her transiti önce tek tek puanlar, sonra periyotlara göre toplar."""
    return _tls(lc, star, "events")
