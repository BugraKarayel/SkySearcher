"""Ayrılmış sektörlerle sınamanın denetimleri. Ağ bağlantısı ve indirilmiş veri gerektirmez."""
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from skysearcher import heldout
from skysearcher.cases import DATA, transit_model
from skysearcher.catalog import file_url
from skysearcher.heldout import ABSENT, NO_SECTOR, NO_TRANSIT, OPEN, SUPPORTED
from skysearcher.heldout import caught, decide, ephemeris, joined, measure, part, real_part, timing_error, unused
from skysearcher.lightcurve import LightCurve, clean
from skysearcher.vet import RESULTS

from .test_set import DWARF, fake_star

PERIOD, FIRST, RADIUS = 9.3, 3.0, 2.0


def observed(sectors, seed, planet=True):
    """9,3 günlük gezegeni olan (veya olmayan) sahte yıldız, temizlenmiş. Bir de transitin süresi (saat)."""
    raw = fake_star(seed, sectors)
    model, duration = transit_model(raw.time, DWARF, PERIOD, FIRST, RADIUS, 0.2)
    return clean(LightCurve(raw.time, raw.flux * model if planet else raw.flux, raw.segment)), duration * 24


@pytest.fixture(scope="module")
def old():
    return observed(range(1, 14), 1)


def signal(hours, period=PERIOD):
    return SimpleNamespace(tic=7, period=period, t0=FIRST, hours=hours)


def test_repeating_dip_is_measured_at_the_predicted_times(old):
    lc, hours = old
    found = measure(lc, observed((40, 41, 42), 2)[0], signal(hours, PERIOD + 2e-4), rounds=500)  # listedeki periyot biraz yanlış
    assert found["covered"] in (7, 8, 9)
    assert found["depth"] == pytest.approx(found["expected"], abs=4 * np.hypot(found["error"], found["expected_error"]))
    assert found["random_share"] == 0 and found["timing_hours"] < hours / 2
    assert abs(ephemeris(lc, signal(hours, PERIOD + 2e-4)).period - PERIOD) < 1e-4  # yanlış periyot eski ölçümlerden düzeltilir
    assert decide(found, 15) == SUPPORTED


def test_dip_that_does_not_repeat_is_not_supported(old):
    lc, hours = old
    found = measure(lc, observed((40, 41, 42), 2, planet=False)[0], signal(hours), rounds=500)
    assert abs(found["depth"]) < 4 * found["error"]
    assert found["random_share"] > 0.01  # gürültüde rastgele anlar da bu kadar belirgin
    assert decide(found, 15) == ABSENT


def test_sector_without_a_transit_decides_nothing(old):
    lc, hours = old
    new, _ = observed((40,), 2)
    empty = np.abs((new.time - FIRST + PERIOD / 2) % PERIOD - PERIOD / 2) > 0.5
    found = measure(lc, LightCurve(*(getattr(new, n)[empty] for n in ("time", "flux", "segment", "error"))), signal(hours), rounds=10)
    assert found == dict(covered=0)
    assert decide(found, 15) == NO_TRANSIT
    assert decide(dict(covered=0, new_sectors=""), 15) == NO_SECTOR


def test_rule_gets_stricter_with_more_signals():
    row = dict(covered=3, depth=260.0, error=100.0, expected=300.0, random_share=0.004)
    assert decide(row, 1) == SUPPORTED
    assert decide(row, 15) == OPEN  # 0,05 / 15 = 0,0033
    assert decide(row | dict(depth=-20.0, random_share=0.6), 15) == ABSENT
    assert decide(row | dict(depth=100.0, random_share=0.2), 15) == OPEN


def test_timing_error_grows_and_lowers_the_expected_depth(old):
    lc, hours = old
    new, _ = observed((40,), 2)
    e = ephemeris(lc, signal(hours, PERIOD + 2e-4))
    transit = np.round((3000 - e.t0) / e.period)  # son ölçümden yıllar sonra
    now, later = timing_error(e, 0), timing_error(e, transit)
    assert later > 3 * now
    assert abs((e.t0 + transit * e.period - FIRST + PERIOD / 2) % PERIOD - PERIOD / 2) < 4 * later
    assert caught([0.0], hours) == pytest.approx(1)
    vague = SimpleNamespace(**vars(e) | dict(t0_error=hours / 48, together=0))
    sure, unsure = (measure(lc, new, signal(hours), rounds=5, e=x)["expected"] for x in (e, vague))
    assert unsure < 0.9 * sure
    assert caught([0.5 * hours / 24], hours) < caught([0.1 * hours / 24], hours) < 1


def test_only_sectors_the_search_never_used_are_taken():
    files = pd.DataFrame(dict(start=[0, 5, 0], sector=[79, 84, 80], tic=[1, 1, 2], code=[0, 1, 0]))
    archive = {(1, 79), (1, 80), (1, 84), (1, 86), (2, 80), (2, 82), (3, 81)}
    found = unused([2, 1, 1], files, lambda *pair: pair in archive, range(79, 87))
    assert found.to_records(index=False).tolist() == [(1, 80), (1, 86), (2, 82)]


def test_broken_connection_is_not_taken_for_a_missing_file(monkeypatch):
    def answer(error):
        def fail(*_):
            raise error

        monkeypatch.setattr(heldout, "get", fail)

    errors = heldout.requests
    for error in (errors.ConnectionError(), errors.HTTPError(response=SimpleNamespace(status_code=503))):
        answer(error)
        with pytest.raises(type(error)):
            heldout.in_archive(1, 82)
    answer(errors.HTTPError(response=SimpleNamespace(status_code=404)))
    assert heldout.in_archive(1, 82) is False


def test_late_sectors_come_from_the_archive():
    assert file_url(1, 81, 0, 0).startswith("https://stpubdata.s3.amazonaws.com/mast/hlsp/tess-spoc/s0081/")
    assert file_url(1, 82, 0, 0).startswith("https://archive.stsci.edu/hlsps/tess-spoc/s0082/")


def test_joined_curves_keep_their_segments_apart():
    old, new = fake_star(0, (1, 4)), fake_star(0, (2,))
    both = joined(old, new)
    assert (np.diff(both.time) > 0).all() and len(both.time) == len(old.time) + len(new.time)
    assert len(np.unique(both.segment)) == len(np.unique(old.segment)) + len(np.unique(new.segment))
    early = old.time < old.time[500]  # arada boşluk olmasa da iki eğrinin parçaları birleşmez
    assert len(np.unique(joined(part(old, early), part(old, ~early)).segment)) == len(np.unique(old.segment)) + 1


def test_share_of_real_signals_is_recovered():
    controls = pd.DataFrame([dict(tic=tic, kind=kind, new_accepted=kind == "injected") for tic in range(9) for kind in ("injected", "ghost")])
    best, low, high = real_part(6, 12, controls)
    assert best == pytest.approx(0.5) and low < 0.3 and high > 0.7
    controls.loc[(controls.kind == "ghost") & (controls.tic < 3), "new_accepted"] = True  # sahtelerin üçte biri de kalıyor
    assert real_part(6, 12, controls)[0] == pytest.approx(0.25)
    assert real_part(6, 12, controls, false=None)[0] == pytest.approx(0.5)  # üst sınır


def test_published_table_follows_the_rule():
    signals, _ = heldout.published()
    table, controls = (pd.read_csv(RESULTS / name) for name in ("heldout.csv", "heldout_controls.csv"))
    assert sorted(table.tic) == sorted(signals.tic)
    tested = (table.covered > 0).sum()
    for rows in (table.fillna({"new_sectors": ""}), controls):
        assert [decide(row, tested) for row in rows.to_dict("records")] == rows.verdict.tolist()
    counts = controls[controls.kind != "planet"].groupby(["tic", "kind"]).size().unstack()
    assert (counts.injected == counts.ghost).all()


def test_listed_sectors_were_not_in_the_search():
    new = pd.read_csv(DATA / "heldout" / "files.csv")
    signals, planets = heldout.published()
    for name, data, _ in heldout.SCANS:
        tics = pd.concat([signals, planets]).query("scan == @name").tic
        both = new[new.tic.isin(tics)].merge(pd.read_csv(data / "files.csv"), on=["tic", "sector"])
        assert both.empty
    assert set(new.sector) <= set(range(80, 87)) and (new.start == 0).all()
