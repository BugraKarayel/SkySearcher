"""Bilinen gezegenli yıldızlardaki derin aramanın denetimleri. Veri gerektirmez."""
import numpy as np
import pandas as pd
import pytest

from skysearcher import hosts, vet
from skysearcher.cases import DATA, transit_model
from skysearcher.hosts import masked, refine
from skysearcher.lightcurve import LightCurve

from .test_set import DWARF, fake_star, save_star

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


def test_earlier_detections_are_looked_up_for_every_host(monkeypatch):
    """Ana setin tce.csv dosyasında ana sette olmayan yıldızlar yok. Derin arama kendi setinin dosyasını okumalı."""
    def ask(tics, data=DATA):
        raise LookupError(data)

    monkeypatch.setattr("sys.argv", ["hosts"])
    monkeypatch.setattr(hosts, "known_everywhere", lambda signals: signals)
    monkeypatch.setattr(hosts, "pipeline_signals", ask)
    with pytest.raises(LookupError) as asked:
        hosts.main()
    assert asked.value.args == (hosts.HOSTS,)
    events = vet.pipeline_signals([453260209], hosts.HOSTS)  # TOI-1215, ana sette yok
    assert any(vet.same_signal(23.05188, 1586.983, 2.5, e.tce_period, e.tce_time0bt, 1325, 4100) for e in events.itertuples())


@pytest.mark.parametrize("deep", [3.0, 15.0])
def test_a_strong_planet_does_not_make_its_sibling_look_like_a_binary(tmp_path, deep):
    """Öteki gezegenin transitleri, yeni sinyalin "ikinci çukuru" sayılmamalı. Bilinen sinyalin kendisinde ise maske her şeyi silebilir."""
    raw = fake_star()
    (big, _), (small, long) = (transit_model(raw.time, DWARF, *s, 0.2) for s in ((5.17, 2.0, deep), (9.3, 3.0, 2.0)))
    save_star(tmp_path, 1, LightCurve(raw.time, raw.flux * big * small, raw.segment))
    star = DWARF | dict(tic=1, tessmag=12.0, sectors=26, period_min=3.0)
    signals = known(5.17, 2.0, 3.0).assign(name="b")
    empty = pd.DataFrame(columns=["tic"])

    def examine(period, t0, signals):
        c = dict(tic=1, period=period, t0=t0, hours=long * 24, score=20.0, snr=15.0, radius=2.0, binary=-5.0, noise=-9.0)
        return vet._examine((c, star, signals, signals[:0], empty, empty, 0, frozenset(), tmp_path))

    row = examine(9.3, 3.0, signals)
    assert row["siblings"] == 1 and row["own"] > 20 and row["secondary"] < 6 and row["depth"] == pytest.approx(1900, rel=0.35)
    same = pd.concat([signals, known(10.34, 2.0, 3.0).assign(name="eski")])  # katalogda aynı gezegen iki kez, biri iki katı periyotla
    assert examine(5.17, 2.0, same)["known"] == "b"
    assert examine(10.34, 2.0, signals.assign(period=2.585))["transits"] > 0


def test_the_second_eclipse_of_a_known_signal_is_still_caught(tmp_path):
    """Gezegen sanılan bir çift yıldızın ikinci tutulması aynı periyotta, başka evrede görünür. Birincisi atılırsa yakalanamaz."""
    raw = fake_star()
    (first, _), (second, long) = (transit_model(raw.time, DWARF, 9.3, *s, 0.2) for s in ((3.0, 6.0), (7.2, 2.0)))
    save_star(tmp_path, 1, LightCurve(raw.time, raw.flux * first * second, raw.segment))
    star, empty = DWARF | dict(tic=1, tessmag=12.0, sectors=26, period_min=3.0), pd.DataFrame(columns=["tic"])
    signals = known(9.3, 3.0, 3.0).assign(name="b")
    c = dict(tic=1, period=9.3, t0=7.2, hours=long * 24, score=20.0, snr=15.0, radius=2.0, binary=-5.0, noise=-9.0)
    row = vet._examine((c, star, signals, signals[:0], empty, empty, 0, frozenset(), tmp_path))
    assert row["known"] == "" and row["verdict"] == "başka evrelerde de benzer çukur var"
