"""C++ çekirdeği Python sürümüyle aynı sonucu veriyor mu? Derleyici yoksa atlanır."""
import numpy as np
import pandas as pd
import pytest

from skysearcher import native
from skysearcher.build import build
from skysearcher.cases import transit_model
from skysearcher.light import light
from skysearcher.lightcurve import LightCurve, clean
from skysearcher.scan import SCORE_LIMIT
from skysearcher.vet import chance, without

from .test_set import CALM, DWARF, FEW, RANGED, binary, fake_star, fast_rotator, with_planets


@pytest.fixture(scope="module", autouse=True)
def compiled(tmp_path_factory):
    """Kaynak kodu geçici bir yere derler, kurulu çekirdeğe dokunmaz."""
    installed, target = native.LIBRARY, tmp_path_factory.mktemp("native") / native.LIBRARY.name
    try:
        build(target)
    except SystemExit as reason:
        pytest.skip(str(reason))
    native.LIBRARY, native._loaded = target, None
    yield
    native.LIBRARY, native._loaded = installed, None


def assert_same(found, expected):
    assert len(found) == len(expected)
    for a, b in zip(found, expected):
        assert a.period == pytest.approx(b.period, rel=1e-5)
        assert a.t0 == pytest.approx(b.t0, abs=0.01)
        assert a.score == pytest.approx(b.score, abs=0.05)
        assert a.radius == pytest.approx(b.radius, rel=0.01)


@pytest.mark.parametrize("raw", (fake_star(), fast_rotator()), ids=("sakin", "hızlı dönen"))
def test_cleaning_is_the_same(raw):
    expected, found = clean(raw), native.clean(raw)
    assert np.array_equal(found.time, expected.time)
    assert np.array_equal(found.segment, expected.segment)
    assert np.abs(found.flux - expected.flux).max() < 5e-6  # noktanın gürültüsü 300e-6
    assert found.error == pytest.approx(expected.error, rel=1e-3)


def test_search_is_the_same():
    planets = with_planets(fake_star(seed=8), (11.0, 3.0, 2.0), (83.0, 40.0, 1.6))
    eclipsing, glitch, pulsating = fake_star(1), fake_star(2), fake_star(3, spots=0)
    eclipsing.flux[np.abs((eclipsing.time - 5) % 40.0 - 20) < 0.1] -= 0.05
    glitch.flux[20000:20024] -= 0.005
    pulsating.flux += 0.002 * np.sin(2 * np.pi * pulsating.time / 0.31)
    pairs = [binary(fake_star(5), 60.0, 1.8e-3, 0.5, second) for second in (0, 0.8)] + [binary(fake_star(6), 0.5, 2e-3, 0.5)]
    sparse = with_planets(fake_star(seed=9, sectors=FEW), (17.0, 3.0, 2.5))
    assert native.light(sparse, RANGED)
    for lc in (planets, sparse, *map(clean, (eclipsing, glitch, pulsating, *pairs))):
        assert_same(native.light(lc, RANGED), light(lc, RANGED))
    assert native.light(planets, RANGED)  # karşılaştırma boş listelerle geçmiş olmasın


def test_scan_cleans_and_searches():
    raw = fake_star(4)
    assert_same(native.scan(raw, RANGED), native.light(native.clean(raw), RANGED))


@pytest.mark.parametrize("points", (0, 1, 7, 300, 2000))
def test_short_curves_have_no_candidates(points):
    raw = fake_star()
    short = type(raw)(raw.time[:points], raw.flux[:points], raw.segment[:points])
    assert native.scan(short, RANGED) == []


def test_flat_and_very_noisy_curves_do_not_break_the_search():
    flat, noisy = fake_star(noise=0, spots=0), fake_star(noise=0.2, spots=0)
    noisy.flux[5000:5010] = 1e-6
    for raw in (flat, noisy):
        assert all(np.isfinite(c.score) for c in native.scan(raw, RANGED))


def test_known_planets_do_not_count_as_chance():
    raw, star = fake_star(CALM), RANGED | {"tic": 1}
    flux = raw.flux * transit_model(raw.time, DWARF, 15.0, 3.0, 3.0, 0.2)[0]
    raw = LightCurve(raw.time, flux, raw.segment)
    known = pd.Series(dict(period=15.0, t0=3.0, hours=3.3))
    alone = without(raw, [known])
    phase = np.abs((alone.time - 3.0 + 7.5) % 15.0 - 7.5)
    assert phase.min() > 3.3 / 48 and 0.97 < len(alone.time) / len(raw.time) < 1
    score = SCORE_LIMIT + 1
    assert chance(clean(raw), star, score, 20) > 0.1  # karışan derin transitler yüksek puan üretir
    assert chance(clean(alone), star, score, 20) < 0.05
