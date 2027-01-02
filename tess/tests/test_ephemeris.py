"""Geçiş tahmininin denetimleri: hataların büyüklüğü, zaman çevrimi, geçiş sayısı. İnternet ve veri gerektirmez."""
import socket
import warnings
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from astropy import units
from astropy.coordinates import EarthLocation, SkyCoord
from astropy.time import Time
from astropy.utils import iers
from astropy.utils.exceptions import AstropyWarning

from skysearcher import ephemeris
from skysearcher.cases import transit_model
from skysearcher.ephemeris import BTJD, _is_same, doubts, fit, forecast, nearest, predict, rival, to_utc
from skysearcher.lightcurve import EXPOSURE_DAYS, LightCurve, split_segments
from skysearcher.vet import NEW

from .test_set import DWARF

PERIOD, T0, NOISE = 7.3, 2.0, 1.5e-3


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def refuse(*_, **__):
        raise AssertionError("test internete bağlanmaya çalıştı")

    monkeypatch.setattr(socket.socket, "connect", refuse)


def curve(seed, days, period=PERIOD, radius=1.9, noise=NOISE):
    """Temizlenmiş eğri: `days` içindeki (başlangıç, bitiş) aralıklarında ölçüm, beyaz gürültü ve bilinen bir gezegen."""
    time = np.concatenate([np.arange(a, b, EXPOSURE_DAYS) for a, b in days])
    flux, duration = transit_model(time, DWARF, period, T0, radius, 0.3)
    flux = flux + np.random.default_rng(seed).normal(0, noise, len(time))
    return LightCurve(time, flux, split_segments(time, np.zeros(len(time))), np.full(len(time), noise)), 24 * duration


YEARS = ((0, 27), (350, 377), (700, 727))


def test_errors_match_the_real_scatter():
    """40 ayrı gürültüde ölçülen değerin gerçeğe uzaklığı, yazılan hatanın bir katı kadar saçılmalı."""
    pulls, snr = [], []
    for seed in range(40):
        lc, hours = curve(seed, YEARS)
        start = np.random.default_rng([seed, 1]).normal(0, 1, 2)  # tarama periyodu ve anı biraz yanlış verir
        e = fit(lc, PERIOD + 1e-4 * start[0], T0 + 0.007 * start[1], hours)
        late, error = nearest(e, 1700.0)  # gözlemlerden yaklaşık 1000 gün sonra
        truth = [T0 + PERIOD * np.round((when - T0) / PERIOD) for when in (e["t0"], late)]
        pulls.append([(e["period"] - PERIOD) / e["period_error"], (e["t0"] - truth[0]) / e["t0_error"], (late - truth[1]) / error])
        snr.append(e["snr"])
    width = np.sqrt(np.mean(np.square(pulls), axis=0))
    assert 8 < np.median(snr) < 13  # listedeki zayıf sinyaller gibi
    assert ((0.75 < width) & (width < 1.25)).all(), width


def test_depth_and_transit_count():
    lc, hours = curve(0, YEARS, noise=1e-4)
    e = fit(lc, PERIOD, T0, hours)
    assert e["transits"] == 12 and abs(e["last"] - (T0 + 99 * PERIOD)) < 0.01
    inside = 1 - transit_model(np.array([T0]), DWARF, PERIOD, T0, 1.9, 0.3)[0][0]
    assert e["depth"] == pytest.approx(1e6 * inside, rel=0.15)


def test_a_well_covered_period_has_no_rival_and_sparse_transits_do():
    lc, hours = curve(1, YEARS, noise=NOISE / 2)
    e = fit(lc, PERIOD, T0, hours)
    assert doubts(e | rival(lc, e)) == ""
    sparse = [(T0 + n * PERIOD - 1, T0 + n * PERIOD + 1) for n in (0, 6, 20)]  # yalnızca üç geçiş, hepsi çift numaralı
    lc, hours = curve(1, sparse, noise=NOISE / 2)
    e = fit(lc, PERIOD, T0, hours)
    e |= rival(lc, e)
    assert e["rival_gap"] < ephemeris.CLOSE and doubts(e) == "periyot belirsiz, az geçiş"


def test_two_peaks_are_reported():
    """İkinci yılda geçişin yerinde iki çukur varsa periyot tek bir değer değildir, hata ikisini de kapsamalı."""
    lc, hours = curve(2, ((0, 27), (700, 727)), noise=NOISE / 2)
    clear = fit(lc, PERIOD, T0, hours)
    lc.flux, *copies = (transit_model(lc.time, DWARF, PERIOD, T0 + s, 1.9, 0.3)[0] for s in (0, -0.07, 0.07))  # eş derinlikte, gürültüsüz
    lc.flux[lc.time > 600] = np.mean(copies, axis=0)[lc.time > 600]
    split = fit(lc, PERIOD, T0, hours)
    assert clear["lobes"] == 1 and split["lobes"] > 1 and "birden çok an uyuyor" in doubts(split | {"rival_gap": 99})
    assert split["period_error"] > 10 * clear["period_error"]


def test_known_planet_listed_at_a_multiple_is_the_same_planet():
    c = SimpleNamespace(period=60.778, t0=1525.83, hours=2.67)
    assert _is_same(c, SimpleNamespace(period=7 * 60.7787, t0=1525.83 + 17 * 60.778), (1500, 4000))
    assert not _is_same(c, SimpleNamespace(period=7.3 * 60.7787, t0=1525.83), (1500, 4000))
    assert not _is_same(c, SimpleNamespace(period=7 * 60.7787, t0=1555.0), (1500, 4000))


def test_light_travel_time_agrees_with_astropy():
    btjd = np.linspace(4400, 4765, 13)
    ground = EarthLocation.from_geodetic(30.5, 37.0)
    for ra, dec in ((0, 0), (90, 23.4), (200, -60)):
        utc = to_utc(btjd, ra, dec)
        local = Time(utc, location=ground)
        with (warnings.catch_warnings(), iers.conf.set_temp("auto_download", False), iers.conf.set_temp("auto_max_age", None),
              iers.conf.set_temp("iers_degraded_accuracy", "ignore")):
            warnings.simplefilter("ignore", AstropyWarning)
            back = local.tdb + local.light_travel_time(SkyCoord(ra, dec, unit="deg"), ephemeris="builtin")
        assert np.abs((back.jd1 - BTJD - btjd) + back.jd2).max() * 86400 < 0.05  # saniye


def test_utc_is_early_or_late_by_eight_minutes_through_the_year():
    btjd = np.arange(4400, 4766.0)
    shift = (to_utc(btjd, 0, 0) - Time(BTJD, btjd, format="jd", scale="tdb").utc).to_value(units.min)
    assert 8.0 < shift.max() < 8.5 and -8.5 < shift.min() < -8.0  # ekliptikteki yıldız
    pole = (to_utc(btjd, 270, 66.56) - Time(BTJD, btjd, format="jd", scale="tdb").utc).to_value(units.min)
    assert np.abs(pole).max() < 0.1  # Dünya'nın yörüngesine dik yıldız
    seen = to_utc(4600.0, 270, 66.56)
    assert (2457000 + 4600.0 - seen.jd) * 86400 == pytest.approx(69.2, abs=6)  # kalan fark: TDB - UTC


ROW = dict(
    tic=1, ra=90.0, dec=10.0, tessmag=11.0, period=5.0, period_error=0.001, t0=4000.0, t0_error=0.002, covariance=0.0, hours=2.0, depth=900.0,
    note="",
)


def test_forecast_lists_every_transit_once():
    table = pd.DataFrame([ROW, ROW | dict(tic=2, period=30.0, t0=4007.0), ROW | dict(tic=3, period=500.0, t0=4001.0), ROW | dict(tic=4, period=0.21)])
    parts = [forecast(table, Time(BTJD + 4101 + k, format="jd").iso, 25) for k in (0, 25, 50, 75)]
    found = forecast(table, Time(BTJD + 4101, format="jd").iso, 100)
    assert (found.tic == 1).sum() == 20 and (found.tic == 2).sum() == 3 and (found.tic == 3).sum() == 0
    assert abs((found.tic == 4).sum() - 100 / 0.21) <= 1  # sınırların hemen yanındakiler de var
    pd.testing.assert_frame_equal(pd.concat(parts, ignore_index=True), found)  # aralık bölününce geçiş kaybolmaz, iki kez sayılmaz
    first = found[found.tic == 1].iloc[0]
    assert first.bjd_tdb == pytest.approx(BTJD + 4105) and first.error_minutes == pytest.approx(1440 * np.hypot(0.002, 21 * 0.001))
    assert predict(ROW | dict(covariance=-1e-6), 21)[1] < predict(ROW, 21)[1]


def test_site_keeps_only_high_stars_at_night():
    start, table = "2027-01-01", pd.DataFrame([ROW | dict(period=0.51)])  # yıl boyunca günün her saatine denk gelir
    everywhere, here = forecast(table, start, 365), forecast(table, start, 365, (37.0, 30.5))
    assert 0 < len(here) < len(everywhere) and set(here.utc_middle) <= set(everywhere.utc_middle)
    assert (here.altitude >= ephemeris.ALTITUDE).all() and here.whole.any()
    hours = pd.to_datetime(here.utc_middle).dt.hour + 30.5 / 15
    assert ((hours > 17) | (hours < 7)).all()
    assert len(forecast(pd.DataFrame([ROW | dict(period=0.51, dec=-80.0)]), start, 60, (37.0, 30.5))) == 0  # oradan hiç doğmaz


def test_committed_tables_agree_with_the_vetting():
    table = pd.read_csv(ephemeris.TABLE)
    vetted = pd.concat([pd.read_csv(path) for _, path in ephemeris.SETS])
    vetted = vetted[vetted.verdict == NEW].set_index("tic")
    assert sorted(table.tic) == sorted(vetted.index)
    both = table.set_index("tic").join(vetted[["period"]].add_suffix("_old"))
    assert (both.period / both.period_old - 1).abs().max() < 1e-3 and (table.period_error > 0).all() and (table.t0_error > 0).all()
    for name in ("ephemeris_check.csv", "ephemeris_injected.csv"):
        pull = pd.read_csv(ephemeris.RESULTS / name).pull
        assert len(pull) > 30 and 0.7 < np.sqrt((pull**2).mean()) < 1.3
    injected = pd.read_csv(ephemeris.RESULTS / "ephemeris_injected.csv")
    wrong = (injected.period / injected.true_period - 1).abs() > 0.01  # arama iki veya üç katını seçmiş
    assert wrong.any() and (injected.pull.isna() == wrong).all() and injected.note[wrong].notna().all()
