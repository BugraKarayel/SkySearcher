"""Bilinen gezegenli yıldızlardaki derin aramanın denetimleri. Veri gerektirmez."""
import numpy as np
import pandas as pd
import pytest

from skysearcher.cases import transit_model
from skysearcher.hosts import masked, refine
from skysearcher.lightcurve import LightCurve

from .test_set import DWARF, fake_star

pytestmark = pytest.mark.usefixtures("compiled")  # derin arama C++ çekirdeğini kullanır


def known(period, t0, hours):
    return pd.DataFrame([dict(tic=1, name="b", kind="planet", period=period, t0=t0, hours=hours)])


@pytest.fixture(scope="module")
def host():
    """9,3 günlük gezegeni olan sahte yıldız."""
    raw = fake_star()
    model, duration = transit_model(raw.time, DWARF, 9.3, 3.0, 2.0, 0.2)
    return LightCurve(raw.time, raw.flux * model, raw.segment), duration * 24


def test_refine_corrects_an_old_ephemeris(host):
    raw, hours = host
    wrong = known(9.3 + 0.0012, 3.05, hours)  # hata gözlemin sonunda birkaç saate büyüyor
    right = refine(raw, DWARF, wrong).iloc[0]
    assert right.period == pytest.approx(9.3, abs=2e-4)
    assert abs((right.t0 - 3.0 + 4.65) % 9.3 - 4.65) < 0.02
    assert right.seen > 20


def test_masking_leaves_no_transit(host):
    raw, hours = host
    lc, _ = masked(raw, known(9.3, 3.0, hours))
    phase = np.abs((lc.time - 3.0 + 4.65) % 9.3 - 4.65)
    assert phase.min() > hours / 48


def test_mask_grows_when_transit_times_wander(host):
    raw, hours = host
    _, used = masked(raw, known(9.3, 3.0 + hours / 24, hours))
    assert used.hours[0] > hours
