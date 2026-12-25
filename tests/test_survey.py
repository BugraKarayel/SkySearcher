"""Büyük tarama ve aday incelemesinin denetimleri. Ağ ve veri gerektirmez."""
import numpy as np
import pandas as pd
import pytest

from skysearcher.cases import transit_model
from skysearcher.lightcurve import LightCurve, clean
from skysearcher.pixels import locate
from skysearcher.vet import checks, other_stars, same_star, verdict

from .test_set import DWARF, fake_star

PLANET = dict(kepid=1, period=60.0, t0=10.0, duration=0.17, score=20.0)


def vetted(change=lambda time, flux: flux, radius=2.0):
    raw = fake_star()
    model = transit_model(raw.time, DWARF, 60.0, 10.0, radius, 0.2)[0] if radius else 1.0
    raw = LightCurve(raw.time, change(raw.time, raw.flux * model), raw.segment)
    row = PLANET | checks(raw, clean(raw), PLANET)
    return row, verdict(row)


def test_a_clean_planet_passes_every_check():
    row, reasons = vetted()
    assert row["transits"] >= 20
    assert reasons == []


def test_alternating_depths_are_caught():
    def deepen(time, flux):
        return np.where(np.abs((time - 70 + 60) % 120 - 60) < 0.085, flux - 0.0015, flux)

    assert "tek ve çift transitler farklı derinlikte" in vetted(deepen)[1]


def test_a_signal_made_of_one_dip_is_caught():
    def one_dip(time, flux):
        return np.where(np.abs(time - 70) < 0.085, flux - 0.004, flux)

    assert "sinyal tek bir çukura dayanıyor" in vetted(one_dip, radius=0)[1]


def catalogue(**row):
    base = dict(kepid=1, name="X", kind="CONFIRMED", period=60.0, t0=10.0, duration=0.17, ra=290.0, dec=40.0)
    return pd.DataFrame([base | row])


def test_catalogue_match_knows_the_planet_and_its_multiples():
    lc = clean(fake_star())
    assert same_star(lc, PLANET, catalogue())[0] == "match"
    assert same_star(lc, PLANET, catalogue(period=30.0))[0] == "alias"
    assert same_star(lc, PLANET, catalogue(t0=25.0)) is None


def test_light_from_another_star_is_noticed():
    found = other_stars(PLANET, catalogue(kepid=2, period=20.0, dec=40.1), 290.0, 40.0)
    assert list(found.kepid) == [2] and found.arcmin.iloc[0] == pytest.approx(6.0, abs=0.01)
    assert other_stars(PLANET, catalogue(kepid=2, period=20.0, t0=15.0), 290.0, 40.0).empty


@pytest.mark.parametrize("east, north", [(0, 0), (4, -4)])
def test_pixels_point_at_the_star_that_dims(east, north):
    """Hedef ve yandaki soluk yıldız. Hangisi kararırsa konum onu göstermeli."""
    rows, columns = np.mgrid[:11, :11]
    star = lambda x, y: np.exp(-((columns - x) ** 2 + (rows - y) ** 2) / 2)
    scale = 4.0  # yay saniyesi / piksel
    image = 1e4 * star(5, 5)
    change = 10 * star(5 + east / scale, 5 + north / scale)
    part = dict(image=image, change=change, noise=np.full(image.shape, 0.2), matrix=np.eye(2) * scale)
    answer, _ = locate([part, part])
    assert answer["east"] == pytest.approx(east, abs=1) and answer["north"] == pytest.approx(north, abs=1)
    assert (answer["target_worse_by"] > 11.8) == (east != 0)
