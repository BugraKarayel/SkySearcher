"""Yaşanabilirlik değerlendirmesinin denetimleri. Veri gerektirmez."""
import numpy as np
import pytest

from skysearcher import habitability as h
from skysearcher.catalog import period_at

SUN = dict(teff=5772, radius=1.0, mass=1.0)
DWARF = dict(teff=3187, radius=0.240, mass=0.225)  # TOI-715'e benzer


def test_zone_of_the_sun_and_of_a_cool_star():
    assert h.zone(h.RUNAWAY, 5780) == pytest.approx(1.107) and h.zone(h.EARLY_MARS, 5780) == pytest.approx(0.32)
    assert h.zone(h.RUNAWAY, 3300) == pytest.approx(0.93, abs=0.01) and h.zone(h.MAXIMUM, 3300) == pytest.approx(0.24, abs=0.01)


def test_mars_sits_on_the_shoreline():
    """Tutma payının sıfırı Mars'a göre tanımlı. Formül burada yasanın kendisiyle (küçük yıldız fazlası olmadan) sınanır."""
    value, _ = h.retention(0.107, 0.532, SUN, 1 / 1.524**2)
    assert value + np.log10(np.sqrt(h.XUV_EXCESS)) == pytest.approx(0, abs=0.03)


def test_retention_matches_the_published_value():
    value, _ = h.retention(h.rocky_mass(1.55), 1.55, DWARF, 0.73)  # TOI-715 b, yayımlanan değer 0,28
    assert value == pytest.approx(0.28, abs=0.15)


def test_verdicts():
    def verdict(light=0.7, radius=1.0, flares=0.0, hours=1.0, **known):
        row = h.assess(DWARF, period_at(light, DWARF), hours, radius, 0.05, **known)
        return h.judge(row | {"flares": flares})

    assert verdict() == "ışığı ve boyu uygun"
    assert verdict(light=1.35) == "ışığı ve boyu uygun, iyimser sınırlarda"
    assert verdict(light=2.5) == "fazla sıcak" and verdict(light=0.1) == "fazla soğuk"
    assert verdict(radius=2.2) == "büyük olasılıkla kayalık değil"
    assert verdict(flares=0.5) == "yıldızı çok parlıyor" and verdict(flares=np.nan) == "ışığı ve boyu uygun"
    assert verdict(eccentricity=0.7) == "yörüngesi fazla basık" and verdict(hours=12) == "yörüngesi fazla basık"


def test_measured_mass_decides_whether_a_large_planet_can_be_rocky():
    dense = h.assess(DWARF, 25.0, 2.0, 1.73, 0.015, mass=5.6, mass_error=0.03)  # LHS 1140 b
    light = h.assess(DWARF, 25.0, 2.0, 1.73, 0.015, mass=3.0, mass_error=0.03)
    unknown = h.assess(DWARF, 25.0, 2.0, 1.73, 0.015)
    assert dense["p_rocky"] > 0.5 > unknown["p_rocky"] and light["p_rocky"] < 0.1
    assert np.isnan(unknown["mass"]) and np.isnan(unknown["retention"])  # tahmin edilemeyen değer boş kalır


def test_flares_are_found_with_the_right_energy():
    rng = np.random.default_rng(1)
    time = np.arange(0, 20, 2 / 1440)
    flux = 1 + 0.01 * np.sin(2 * np.pi * time / 3) + 0.002 * rng.standard_normal(len(time))
    scale = h.flare_scale(DWARF)
    assert len(h.flares(time, flux, scale)) == 0
    for start in (5.0, 12.0):
        after = (time - start) * 1440
        flux = flux + np.where(after >= 0, np.exp(-np.maximum(after, 0) / 15), 0) * 2e34 / scale / (15 * 60)
    flux[3000] += 1  # tek ölçümlük sıçrama parlama değildir
    assert h.flares(time, flux, scale) == pytest.approx([2e34, 2e34], rel=0.15)
