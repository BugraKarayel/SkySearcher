"""Çift yıldız ağının ve eğitim örneklerinin sınamaları. İnternet ve indirilmiş veri gerektirmez."""
import numpy as np
import pytest

from skysearcher import binaries
from skysearcher.cases import transit_model
from skysearcher.detectors import transit_duration
from skysearcher.evaluate import Candidate
from skysearcher.lightcurve import EXPOSURE_DAYS, LightCurve
from skysearcher.network import WEIGHTS, _convolve, _pool, accepted, ask
from skysearcher.views import BINS, LOCAL, NUMBERS, WIDE, views

STAR = dict(
    radius=0.3, mass=0.3, teff=3300, noise_2h=300.0, period_min=1.7, period_max=27.0, ld1=0.67, ld2=0.24, ld3=-0.18, ld4=0.03
)
PERIOD, T0 = 6.3, 2.0


def quiet(days=160, noise=6e-4, seed=0):
    time = np.arange(0, days, EXPOSURE_DAYS)
    flux = 1 + np.random.default_rng(seed).normal(0, noise, len(time))
    return LightCurve(time, flux, np.zeros(len(time), int), np.full(len(time), noise))


def candidate(period=PERIOD, t0=T0, share=0.8):
    return Candidate(12.0, period, t0, share * transit_duration(period, STAR), 15.0)


def eclipsing(lc, period, depths, share=0.35):
    """Üçgen biçimli, kısa tutulmalar: birinci t0'da, ikinci yarım periyot sonra."""
    flux = lc.flux.copy()
    half = share * transit_duration(period, STAR) / 2
    for k, depth in enumerate(depths):
        phase = (lc.time - T0 - k * period / 2 + period / 2) % period - period / 2
        flux -= depth * np.clip(1 - np.abs(phase) / half, 0, 1)
    return LightCurve(lc.time, flux, lc.segment, lc.error)


def test_views_have_the_shapes_the_network_expects():
    close, wide, numbers = views(quiet(), candidate(), STAR)
    assert close.shape == (len(LOCAL), 2, BINS) and wide.shape == (2, WIDE) and numbers.shape == (len(NUMBERS),)
    assert np.isfinite(close).all() and np.isfinite(wide).all() and np.isfinite(numbers).all()


def test_deeper_eclipses_land_in_their_own_view():
    lc = eclipsing(quiet(noise=2e-4), 2 * PERIOD, (4e-3, 2e-3), share=0.8)
    for t0 in (T0, T0 + PERIOD):  # hangi tutulmadan sayıldığı sonucu değiştirmemeli
        close, _, numbers = views(lc, candidate(t0=t0), STAR)
        assert close[1, 0].max() > 1.5 * close[2, 0].max()
        assert numbers[NUMBERS.index("odd_even")] > 5


def test_layers():
    x = np.arange(12.0).reshape(1, 12)
    kernel = np.array([[[0.0, 1.0, 0.0]]])
    assert np.allclose(_convolve(x, kernel, np.zeros(1)), x)
    assert np.allclose(_pool(x, 4), [[3, 7, 11]])


def test_dip_agrees_with_batman():
    time = np.arange(0, 27, EXPOSURE_DAYS)
    for radius, impact in ((1.0, 0.2), (2.5, 0.7), (4.0, 0.95)):
        model, duration = transit_model(time, STAR, PERIOD, T0, radius, impact)
        lost, own = binaries._crossing(time, STAR, PERIOD, T0, radius, impact)
        assert own == pytest.approx(duration, rel=0.01)
        assert np.abs(1 - model - lost).max() < 0.03 * (1 - model).max()


@pytest.mark.parametrize("kind", ["target", "blend", "short"])
def test_training_binaries_look_like_small_planets(kind):
    raw = quiet()
    lc, (period, centers) = binaries.eclipses(raw, STAR, np.random.default_rng(3), kind)
    lost = 1 - (lc.flux / raw.flux)
    size = np.sqrt(lost.max()) * STAR["radius"] * 109.076
    assert 0.5 < size < 4.5 and period > 0 and 1 <= len(centers) <= 2


def test_caused_tells_the_signal_from_noise():
    lc = quiet()
    truth = (2 * PERIOD, [(T0, 0.05), (T0 + PERIOD, 0.05)])
    assert binaries.caused(lc, candidate(), truth)
    assert not binaries.caused(lc, candidate(t0=T0 + 1.0), truth)


@pytest.mark.skipif(not WEIGHTS.exists(), reason="ağ henüz eğitilmemiş")
def test_network_tells_planets_from_binaries_and_noise():
    raw = quiet(noise=4e-4)
    model, duration = transit_model(raw.time, STAR, PERIOD, T0, 2.0, 0.3)
    planet = LightCurve(raw.time, raw.flux * model, raw.segment, raw.error)
    seen = candidate(share=duration / transit_duration(PERIOD, STAR))
    assert max(ask(planet, seen, STAR)) < 0
    assert ask(raw, seen, STAR)[1] > 1  # aynı yerde hiçbir çukur yok
    binary = eclipsing(raw, 2 * PERIOD, (6e-3, 4e-3))
    assert ask(binary, candidate(share=0.4), STAR)[0] > 1


def test_noise_answer_joins_the_score():
    weak, strong = (Candidate(score, PERIOD, T0, 0.1, binary=-3.0, noise=1.0) for score in (9.5, 12.0))
    assert not accepted(weak) and accepted(strong)
    strong.binary = 5.0  # yüksek puan çift yıldızı kurtarmaz
    assert not accepted(strong)
    strong.binary = 3.0  # yıldızın bilinen bir gezegeni varsa sınır gevşer
    assert not accepted(strong) and accepted(strong, siblings=1)


def test_numpy_agrees_with_torch():
    torch = pytest.importorskip("torch")
    from skysearcher.network import _forward
    from skysearcher.train import _logits, network

    rng = np.random.default_rng(0)
    examples = [rng.normal(size=(50, *shape)).astype(np.float32) for shape in ((len(LOCAL), 2, BINS), (2, WIDE), (len(NUMBERS),))]
    examples[2][:, 3] = 1.0  # hep aynı olan bir sayı da bölmeyi bozmamalı
    net = network(torch.tensor(examples[2]))
    weights = {name: values.numpy() for name, values in net.state_dict().items()}
    both = _logits(net, [torch.tensor(x) for x in examples]).numpy()
    assert np.allclose([_forward(weights, *seen) for seen in zip(*examples)], both, atol=1e-4)
