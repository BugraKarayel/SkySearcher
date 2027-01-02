"""C++ çekirdeği Python sürümüyle aynı sonucu veriyor mu? Derleyici yoksa atlanır."""
import os
import shutil
import warnings

import numpy as np
import pytest

from skysearcher import native
from skysearcher.build import build
from skysearcher.light import light
from skysearcher.lightcurve import EXPOSURE_DAYS, LightCurve, clean

from .test_set import RANGED, binary, fake_star, fast_rotator, with_planets


@pytest.fixture(scope="module", autouse=True)
def compiled(tmp_path_factory):
    """Kaynak kodu geçici bir yere derler, kurulu çekirdeğe dokunmaz."""
    installed, target = native.LIBRARY, tmp_path_factory.mktemp("native") / native.LIBRARY.name
    try:
        build(target)
    except SystemExit as reason:
        if os.environ.get("SKYSEARCHER_NEEDS_CORE"):  # GitHub'da verilir: atlanan karşılaştırma başarı sayılmasın
            pytest.fail(str(reason))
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
    glitch.flux[20000:20008] -= 0.005
    pulsating.flux += 0.002 * np.sin(2 * np.pi * pulsating.time / 0.31)
    pairs = [binary(fake_star(5), 60.0, 1.8e-3, 0.5, second) for second in (0, 0.8)] + [binary(fake_star(6), 0.5, 2e-3, 0.5)]
    for lc in (planets, *map(clean, (eclipsing, glitch, pulsating, *pairs))):
        assert_same(native.light(lc, RANGED), light(lc, RANGED))
    assert native.light(planets, RANGED)  # karşılaştırma boş listelerle geçmiş olmasın


def test_scan_cleans_and_searches():
    raw = fake_star(4)
    assert_same(native.scan(raw, RANGED), native.light(native.clean(raw), RANGED))


def test_outdated_core_is_reported(monkeypatch, tmp_path):
    monkeypatch.setattr(native, "_loaded", None)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        native.library()  # kaynak kod derlendiği gibi duruyor
    shutil.copytree(native.SOURCE, tmp_path / "cpp")
    with open(tmp_path / "cpp" / "clean.cpp", "a", encoding="utf-8") as file:
        file.write("// yeni satır")
    monkeypatch.setattr(native, "SOURCE", tmp_path / "cpp")
    monkeypatch.setattr(native, "_loaded", None)
    with pytest.warns(UserWarning, match="Yeniden derle"):
        native.library()


@pytest.mark.parametrize("points", (0, 1, 7, 300, 2000))
def test_short_curves_have_no_candidates(points):
    raw = fake_star()
    short = type(raw)(raw.time[:points], raw.flux[:points], raw.segment[:points])
    assert native.scan(short, RANGED) == []
    assert light(clean(short), RANGED) == []


def piece(days, noise=300e-6, level=1.0, every=1):
    """Tek parçalı kısa bir eğri. every: kaç adımda bir ölçüm var?"""
    time = np.arange(0, days, EXPOSURE_DAYS)[::every]
    flux = level + np.random.default_rng(0).normal(0, noise, len(time))
    return LightCurve(time, flux, np.zeros(len(time), int))


POOR = {"bir nokta": piece(0.001), "yarım gün": piece(0.5), "1,2 gün": piece(1.2), "seyrek": piece(1.5, every=12), "sekiz gün": piece(8),
        "sabit": piece(60, noise=0), "sabit, 1'den farklı": piece(60, noise=0, level=1.0003)}


@pytest.mark.parametrize("raw", POOR.values(), ids=POOR)
def test_poor_curves_give_the_same_empty_answer(raw):
    expected, found = native.clean(raw), clean(raw)
    assert np.array_equal(found.time, expected.time) and len(found.error) == len(found.time)
    assert light(found, RANGED) == native.light(expected, RANGED) == []


def test_flat_and_very_noisy_curves_do_not_break_the_search():
    flat, noisy = fake_star(noise=0, spots=0), fake_star(noise=0.2, spots=0)
    noisy.flux[5000:5010] = 1e-6
    for raw in (flat, noisy):
        assert all(np.isfinite(c.score) for c in native.scan(raw, RANGED))
