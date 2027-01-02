"""Ağ ve veri gerektirmeyen denetimler: `python -m pytest`."""
import numpy as np
import pandas as pd
import pytest

from skysearcher.cases import (
    DATA, Case, Signal, _blocked, _eclipse, inject, load_raw, load_tables, raw_path, scramble, transit_model
)
from skysearcher.catalog import HABITABLE, SEARCH, file_url, insolation_at, period_at
from skysearcher.evaluate import SEEN, Candidate, benchmark, compare, grade, load_detector, seen_note, summarize, threshold
from skysearcher.detectors import transit_duration
from skysearcher.light import USUAL_LENGTH, _sharpen, cumulative, light, multiple_of_binary, regular_grid
from skysearcher.lightcurve import EXPOSURE_DAYS, LightCurve, clean, noise_3h, read_sector, robust_sigma, split_segments
from skysearcher.network import BINARY_LIMIT, SCORE_LIMIT, judged
from skysearcher.recheck import depth_at, random_starts, unseen
from skysearcher.report import compare_methods, has_fixed_limits
from skysearcher.scan import search_many
from skysearcher.shared import dips, shared_moments
from skysearcher.train import TRAINING

SUN = dict(radius=1.0, mass=1.0, teff=5772, ld1=0.5, ld2=0.6, ld3=-0.4, ld4=0.1, noise_2h=100.0)
DWARF = dict(radius=0.48, mass=0.49, teff=3750, ld1=0.5, ld2=0.6, ld3=-0.4, ld4=0.1, noise_2h=250.0)


YEARS = (*range(1, 14), *range(27, 40))  # sürekli gözlem bölgesinde iki ayrı yıl
FEW = (1, 2, 28, 55)  # çoğu TESS yıldızı böyle: birkaç ay ölçüm, yıllarca boşluk


def fake_star(seed=0, sectors=YEARS, noise=500e-6, spots=0.01):
    """Sektörleri iki yörüngeye bölünmüş, 20 günlük leke değişimi olan sahte bir TESS yıldızı."""
    rng = np.random.default_rng(seed)
    one = np.arange(0, 27, EXPOSURE_DAYS)
    one = one[(one % 13.7) < 12.7]
    time = np.concatenate([one + 27.4 * (n - 1) for n in sectors])
    flux = 1 + spots * np.sin(2 * np.pi * time / 20) + rng.normal(0, noise, len(time))
    return LightCurve(time, flux, split_segments(time, np.repeat(sectors, len(one))))


def test_earth_receives_earth_light_once_a_year():
    assert period_at(1.0, SUN) == pytest.approx(365.25)


def test_earth_transit_of_the_sun():
    time = np.arange(-1, 1, 0.001)
    flux, duration = transit_model(time, SUN, 365.25, 0.0, 1.0, 0.0)
    area = 1e6 / 109.076**2  # Dünya'nın Güneş diskinde kapladığı alan: 84 ppm
    dimming = 1 - sum(n * SUN[f"ld{n}"] / (n + 4) for n in (1, 2, 3, 4))  # disk ortalaması / merkez
    assert area == pytest.approx(84, abs=0.1)
    assert 1e6 * (1 - flux.min()) == pytest.approx(area / dimming, rel=0.01)
    assert duration * 24 == pytest.approx(13, abs=0.2)


def test_cleaning_removes_spots_and_keeps_noise():
    raw = fake_star()
    lc = clean(raw)
    assert robust_sigma(raw.flux) > 0.005
    assert robust_sigma(lc.flux) == pytest.approx(500e-6, rel=0.05)


def test_cleaning_trims_the_start_of_every_segment():
    raw = fake_star()
    starts = [raw.time[raw.segment == n][0] for n in np.unique(raw.segment)]
    lc = clean(raw)
    assert all(lc.time[lc.time >= start][0] - start >= 0.3 for start in starts)


def test_a_fast_rotator_is_flattened_too():
    raw = fake_star(spots=0)
    raw.flux += 0.01 * np.sin(2 * np.pi * raw.time / 4)  # dört günde dönen lekeli yıldız
    lc = clean(raw)
    assert noise_3h(lc.flux) < 1.5 * 500e-6 / np.sqrt(18)


def fast_rotator(seed=0, turn=1.1):
    """Günde neredeyse bir kez dönen, iki lekeli yıldız: hiçbir eğilim penceresi bu dalgayı izleyemez."""
    raw = fake_star(seed, spots=0)
    angle = 2 * np.pi * raw.time / turn
    raw.flux += 0.01 * np.sin(angle) + 0.004 * np.sin(2 * angle + 1)
    return raw


def test_waves_of_a_fast_rotator_are_removed():
    lc = clean(fast_rotator())
    assert noise_3h(lc.flux) < 1.2 * 500e-6 / np.sqrt(18)


def test_waves_are_only_removed_from_restless_stars(monkeypatch):
    monkeypatch.setattr("skysearcher.lightcurve.remove_waves", lambda lc: pytest.fail("sakin yıldızda dalga arandı"))
    clean(fake_star())


def test_cleaning_removes_flares_but_never_dips():
    raw = fake_star()
    raw.flux[10000:10003] += 0.02
    raw.flux[20000:20003] -= 0.02
    lc = clean(raw)
    assert lc.flux.max() < 1.01
    assert (lc.flux < 0.99).sum() == 3


def test_cleaning_keeps_most_of_the_transit_depth():
    raw = fake_star(noise=1e-6)
    model, duration = transit_model(raw.time, DWARF, 60.0, 10.0, 1.5, 0.2)
    lc = clean(LightCurve(raw.time, raw.flux * model, raw.segment))
    phase = (lc.time - 10.0 + 30) % 60 - 30
    inside = np.abs(phase) < duration / 2
    truth = np.interp(lc.time[inside], raw.time, 1 - model)
    assert np.sum(1 - lc.flux[inside]) / np.sum(truth) > 0.9


def test_injection_is_repeatable_and_observed_three_times():
    raw = fake_star()
    first = inject(raw, DWARF, np.random.default_rng(5))
    second = inject(raw, DWARF, np.random.default_rng(5))
    assert np.array_equal(first[0].flux, second[0].flux)
    signal = first[1]
    assert (raw.time[-1] - signal.t0) / signal.period >= 2
    assert 0.22 <= signal.insolation <= 1.5 and 0.7 <= signal.radius <= 1.7


def test_planets_can_be_placed_inside_the_habitable_zone():
    _, signal = inject(fake_star(), DWARF, np.random.default_rng(5), (HABITABLE[1], SEARCH[1]))
    assert HABITABLE[1] <= signal.insolation <= SEARCH[1]


def test_scramble_keeps_the_noise_and_breaks_the_period():
    raw = fake_star(noise=1e-6, spots=0)
    model, duration = transit_model(raw.time, DWARF, 47.0, 5.0, 1.5, 0.0)
    lc = clean(LightCurve(raw.time, raw.flux * model, raw.segment))
    mixed = scramble(lc, np.random.default_rng(1))
    assert np.allclose(np.sort(mixed.flux), np.sort(lc.flux))
    assert np.all(np.diff(mixed.time) > 0)
    assert mixed.time[-1] == pytest.approx(lc.time[-1], abs=0.1)

    def depth(curve):
        phase = (curve.time - 5.0 + 23.5) % 47.0 - 23.5
        return 1 - curve.flux[np.abs(phase) < duration / 3].mean()

    assert depth(mixed) < 0.3 * depth(lc)


@pytest.mark.parametrize(
    "period,t0,expected",
    [
        (50.0, 7.0, "match"),
        (50.004, 7.02, "match"),
        (100.0, 7.0, "alias"),
        (25.0, 7.0, "alias"),
        (50.0, 30.0, "miss"),
        (53.0, 7.0, "miss"),
    ],
)
def test_compare(period, t0, expected):
    lc = fake_star()
    assert compare(lc, Candidate(1, period, t0, 0.2), Signal(50.0, 7.0, 0.2)) == expected


def test_threshold_lets_one_percent_through():
    scores = np.random.default_rng(0).normal(size=1000)
    assert (scores > threshold(scores)).sum() == 10


def exam(detector, stars=100):
    """Her yıldız için iki gezegensiz, bir gezegenli örnek ve verilen yöntemin notları."""
    lc = fake_star()
    rows = []
    for tic in range(stars):
        true = Signal(50.0, 7.0, 0.2, radius=1.0, insolation=1.0, snr=8.0)
        for kind, index, signals in (("empty", 0, []), ("empty", 1, []), ("injected", 0, [true])):
            rows += grade(Case(tic, kind, index, {}, lc, signals), detector(signals, tic * 3 + index + 7 * len(signals)))
    return summarize(pd.DataFrame(rows).assign(seconds=0.0), rounds=50)


def test_a_detector_that_knows_the_answer_gets_full_marks():
    def oracle(signals, seed):
        noise = [Candidate(np.random.default_rng(seed).uniform(), 33.3, 1.0, 0.2)]
        return noise + [Candidate(10.0, s.period, s.t0, s.duration) for s in signals]

    assert exam(oracle)["recall"] == 1.0


def test_a_guessing_detector_gets_almost_nothing():
    def guess(signals, seed):
        rng = np.random.default_rng(seed)
        return [Candidate(rng.normal(), rng.uniform(20, 200), rng.uniform(0, 20), 0.2)]

    assert exam(guess)["recall"] < 0.05


def test_ten_minute_bins_keep_dips_and_drop_flares(tmp_path):
    from astropy.io import fits

    time = 1500 + np.arange(0, 20, 2 / 1440)
    flux = 1000 + np.random.default_rng(0).normal(0, 1, len(time))
    flux[5000:5005] += 50  # parlama
    flux[8000:8060] -= 20  # transit
    quality = np.zeros(len(time), np.int32)
    quality[3000:3100] = 32  # moment boşaltma
    columns = [fits.Column(name, "D", array=values) for name, values in (("TIME", time), ("PDCSAP_FLUX", flux))]
    table = fits.BinTableHDU.from_columns([*columns, fits.Column("QUALITY", "J", array=quality)])
    fits.HDUList([fits.PrimaryHDU(), table]).writeto(tmp_path / "a.fits")
    when, bright = read_sector((tmp_path / "a.fits").read_bytes())
    assert np.median(np.diff(when)) == pytest.approx(EXPOSURE_DAYS)
    assert len(when) == pytest.approx(20 / EXPOSURE_DAYS - 20, abs=2)
    assert bright.max() < 1.005
    assert (bright < 0.985).sum() == pytest.approx(12, abs=1)


@pytest.mark.parametrize("seconds, points", ((200, 3), (600, 1)))
def test_full_frame_curves_get_the_same_steps(tmp_path, seconds, points):
    from astropy.io import fits

    time = 3000 + np.arange(0, 20, seconds / 86400)
    flux = 1000 + np.random.default_rng(0).normal(0, 1, len(time))
    inside = (time > 3010) & (time < 3010 + 2 / 24)
    flux[inside] -= 20  # transit
    flux[: 300 * points : 3 * points] = np.nan  # eksik ölçümler
    columns = [fits.Column(name, "D", array=values) for name, values in (("TIME", time), ("PDCSAP_FLUX", flux))]
    table = fits.BinTableHDU.from_columns([*columns, fits.Column("QUALITY", "J", array=np.zeros(len(time), np.int32))])
    fits.HDUList([fits.PrimaryHDU(), table]).writeto(tmp_path / "a.fits")
    when, bright = read_sector((tmp_path / "a.fits").read_bytes())
    assert np.median(np.diff(when)) == pytest.approx(EXPOSURE_DAYS, rel=1e-6)
    assert len(when) == pytest.approx(20 / EXPOSURE_DAYS - (100 if points == 1 else 0), abs=2)
    assert (bright < 0.985).sum() == pytest.approx(12, abs=1)


def test_moments_shared_by_many_stars_are_found_and_left_out(tmp_path):
    rng = np.random.default_rng(0)
    time = 1500 + np.arange(0, 25, EXPOSURE_DAYS)
    curves = []
    for star in range(100):
        flux = 1 + rng.normal(0, 1e-3, len(time))
        flux[(time > 1510) & (time < 1510.1)] -= 2e-3 * (star < 30)  # yıldızların üçte biri aynı anda kararır
        flux[np.abs(time - 1501 - 0.2 * star) < 0.05] -= 3e-3  # her yıldızın kendi transiti
        curves.append(LightCurve(time, flux, np.zeros(len(time), int), np.full(len(time), 1e-3)))
    moments = shared_moments(map(dips, curves))
    assert len(moments) == 1
    assert 1509.9 < moments.start[0] < 1510.02 and 1510.08 < moments.end[0] < 1510.2
    (tmp_path / "raw").mkdir()
    np.savez(raw_path(7, tmp_path), time=time, flux=curves[0].flux, segment=curves[0].segment)
    moments.to_csv(tmp_path / "shared.csv", index=False)
    kept = load_raw(7, tmp_path).time
    assert len(load_raw(7, tmp_path, shared=False).time) == len(time)
    assert len(time) - len(kept) == pytest.approx((moments.end - moments.start)[0] / EXPOSURE_DAYS, abs=1)
    assert not ((kept >= moments.start[0]) & (kept < moments.end[0])).any()


def test_file_address():
    assert file_url(278660115, 70, 0, 0).endswith(
        "/tess-spoc/s0070/target/0000/0002/7866/0115/hlsp_tess-spoc_tess_phot_0000000278660115-s0070_tess_v1_lc.fits"
    )
    assert file_url(278660115, 1, 2018206045859, 120).endswith(
        "/s0001/0000/0002/7866/0115/tess2018206045859-s0001-0000000278660115-0120-s_lc.fits"
    )


def test_star_list_is_consistent():
    stars, signals = load_tables()
    assert not stars.tic.duplicated().any()
    assert set(stars.split[stars.group != ""]) == {"dev", "test", "tune", "final", "limit", "final2", "final3", "final4", "final5", "final6"}
    quiet = stars[stars.group == "quiet"]
    assert not quiet.tic.isin(signals.tic).any()
    assert (stars[stars.scan].best_snr > 7).all()
    own = signals[signals.in_search].merge(stars, on="tic")
    assert own.period.between(own.period_min * 0.999, own.period_max * 1.001).all()
    planets = stars[stars.group == "planet"].tic
    assert planets.isin(signals[signals.in_search & (signals.kind == "planet")].tic).all()


def test_real_signals_were_not_used_in_training():
    stars, signals = load_tables(DATA / "real")
    quiet = load_tables()[0].query("group == 'quiet'")
    assert not stars.tic.isin(quiet.tic).any()  # eğitim, ayar ve yapay sınav hep `quiet` yıldızlarında yapıldı
    assert signals.tic.isin(stars.tic).all() and set(signals.kind) == {"planet", "candidate", "false"}


def test_no_star_has_two_roles():
    """Bir yıldız tek bölümde: eğitim, ayar, sınır ve sınav yıldızları ayrı. İkinci tarama birincinin ve eğitimin yıldızlarına bakmadı."""
    stars, _ = load_tables()
    used = stars[stars.split != ""]
    assert stars.tic.is_unique
    learned = set(used.tic[used.split.isin((*TRAINING, "dev", "tune"))])
    for exam in ("final4", "final5", "final6"):  # ağın sınavları, gerçekten sorulan yıldızlara göre
        asked = set(pd.read_csv(DATA.parent / f"results/light_{exam}.csv").tic)
        assert asked == set(used.tic[used.split == exam]) and not asked & learned
    assert not learned & set(used.tic[used.split == "limit"])
    second = pd.read_csv(DATA / "new" / "stars.csv").query("scan").tic
    quiet = used[(used.group == "quiet") & used.tic.isin(second)]
    assert second.is_unique and not second.isin(stars.tic[stars.scan]).any()
    assert set(quiet.split) == {"final5", "final6"}  # bu iki sınavın yıldızlarını ikinci tarama da aradı, başka hiçbirini değil


def test_eclipse_shapes_and_exam_stars():
    """Eğitimin tutulma biçimleri de gerçek yıldızlardan. Sınavla bilinen iki örtüşme var, ikisinde de arama aday bulmadı."""
    with np.load(DATA / "shapes.npz") as shapes:
        learned = shapes["tic"][np.isin(shapes["part"], ("a", "b"))]
        assert len(set(shapes["tic"])) == len(shapes["tic"])  # eğitim, ayar ve sınav biçimleri ayrı yıldızlardan
    results = DATA.parent / "results"
    exam = pd.concat([pd.read_csv(results / f"light_{name}.csv") for name in ("final4", "final5", "final6")])
    real = pd.read_csv(results / "real.csv")
    exam, real = exam[exam.tic.isin(learned)], real[real.tic.isin(learned)]
    assert set(exam.tic) == {124199788} and exam.score.isna().all()
    assert set(real.tic) == {236387002} and real.score.isna().all()  # TOI-2119.01


def memory_hog(lc, star):
    """Bellek ölçümünün denetimi için: 200 MB'lık diziyi kısa süre tutar."""
    np.ones(25 * 2**20).sum()
    return []


def measured_stars_are_here(count):
    """`benchmark` ilk `count` sakin yıldızı ve bir fazlasını okur. Diskte başka yıldızların olması yetmez."""
    stars = load_tables()[0].query("group == 'quiet'").sort_values("tic").head(count + 1)
    return all(raw_path(tic).exists() for tic in stars.tic)


def fixed_method(stars=100):
    """Kendi sınırlarını uygulamış bir yöntemin satırları: gezegensiz 200 eğrinin 4'ü (%2), 100 gezegenin 60'ı geçiyor."""
    empty = [dict(tic=k, kind="empty", index=i, score=20.0 if k < 4 and not i else -np.inf) for k in range(stars) for i in (0, 1)]
    planets = [dict(tic=k, kind="injected", index=0, score=s, match_score=s, alias_score=-np.inf, radius=1.0, snr=8.0)
               for k in range(stars) for s in (9.0 + k / 10 if k < 60 else -np.inf,)]  # puanlar 9,0 ile 14,9 arasında
    return pd.DataFrame(empty + planets).assign(seconds=1.0)


def test_fixed_limits_are_not_cut_a_second_time():
    rows = fixed_method()
    summary = summarize(rows, rounds=200, fixed=True)
    assert summary["recall"] == 0.6 and summary["threshold"] is None
    assert summary["false_alarms"] == [4, 200]
    low, high = summary["false_alarms_95"]
    assert low < 0.02 < high < 0.05
    usual = summarize(rows, rounds=20)  # %1 kuralı olduğu gibi duruyor: dört alarm 20 puanda, gezegenlerin hepsi onun altında
    assert usual["threshold"] == 20.0 and usual["recall"] == 0.0 and "false_alarms" not in usual


def test_only_the_network_has_fixed_limits():
    fixed = {name: getattr(load_detector(name), "fixed_limits", False)
             for name in ("skysearcher.network:search", "skysearcher.native:light", "skysearcher.detectors:bls", "skysearcher.detectors:tls_events")}
    assert [name for name, own in fixed.items() if own] == ["skysearcher.network:search"]


def test_report_counts_fixed_limits_as_they_are(tmp_path):
    rows = fixed_method()
    table, _ = compare_methods([rows, rows], ["eşikli", "ağ"], rounds=20, fixed=["ağ"])
    assert table.loc["%1 yanlış alarmda", "eşikli"].startswith("%0 ") and table.loc["%1 yanlış alarmda", "ağ"] == ""
    assert table.loc["kendi sınırlarıyla", "ağ"].startswith("%60 ") and table.loc["yanlış alarm"].tolist() == ["", "4/200"]
    (tmp_path / "ağ.json").write_text('{"fixed_limits": true}', encoding="utf-8")
    assert has_fixed_limits(tmp_path / "ağ.csv") and not has_fixed_limits(tmp_path / "eşikli.csv")


def test_stars_of_old_exams_come_with_a_warning():
    stars, _ = load_tables()
    assert {"dev", "tune", *SEEN} == set(stars.split) - {""}  # listedeki her bölüm seçilebilir
    assert seen_note(["dev", "tune"]) == ""
    assert "final6" in seen_note(["dev", "final6"]) and "dev" not in seen_note(["dev", "final6"])


@pytest.mark.skipif(not measured_stars_are_here(2), reason="önce python -m skysearcher.prepare")
def test_memory_measurement_sees_a_short_peak():
    result = benchmark("tests.test_set:memory_hog", count=2)
    assert 190 < result["search_mb"] < 230


def test_methods_are_compared_on_shared_cases_only():
    rows = [dict(tic=k, kind="empty", index=0, score=k / 100, match_score=np.nan, seconds=1.0) for k in range(100)]
    rows += [dict(tic=k, kind="injected", index=0, score=5.0, match_score=5.0, seconds=1.0) for k in range(100)]
    good = pd.DataFrame(rows)
    blind = good.assign(match_score=-np.inf)[good.tic < 50]
    table, counts = compare_methods([good, blind], ["good", "blind"], rounds=20)
    assert counts == {"empty": 50, "injected": 50}
    assert table.loc["eşiksiz en iyi aday doğru"].tolist() == ["%100", "%0"]


# 8 numaralı sahte yıldızın gürültüsünde eşiği geçen bir tepe yok. Eşik gereği bazı tohumlarda olur.
CALM = 8
RANGED = DWARF | dict(period_min=float(period_at(SEARCH[1], DWARF)), period_max=float(period_at(SEARCH[0], DWARF)))


def with_planets(raw, *planets):
    """Ham eğriye (periyot, ilk transit, yarıçap) üçlülerini ekler ve temizler."""
    flux = raw.flux.copy()
    for period, t0, radius in planets:
        flux *= transit_model(raw.time, DWARF, period, t0, radius, 0.2)[0]
    return clean(LightCurve(raw.time, flux, raw.segment))


def test_light_finds_a_planet_and_its_size():
    lc = with_planets(fake_star(seed=CALM), (47.0, 12.0, 1.4))
    best = max(light(lc, RANGED), key=lambda c: c.score)
    assert compare(lc, best, Signal(47.0, 12.0, 0.17)) == "match"
    assert best.score > SCORE_LIMIT and best.radius == pytest.approx(1.4, rel=0.15)


def test_light_finds_a_planet_of_a_fast_rotator():
    best = max(light(with_planets(fast_rotator(CALM), (47.0, 12.0, 1.6)), RANGED), key=lambda c: c.score)
    assert best.period == pytest.approx(47, rel=1e-3) and best.score > SCORE_LIMIT
    assert best.radius == pytest.approx(1.6, rel=0.15)


def test_light_looks_behind_a_brighter_inner_planet():
    lc = with_planets(fake_star(seed=CALM), (11.0, 3.0, 2.0), (83.0, 40.0, 1.6))
    found = [c for c in light(lc, RANGED) if c.score > SCORE_LIMIT]
    assert len(found) == 1  # iç gezegenin 33 veya 44 günlük katı aday sayılmamalı
    assert compare(lc, found[0], Signal(83.0, 40.0, 0.2)) == "match"


def test_the_refining_step_respects_the_longest_transit():
    raw = fake_star(CALM)
    raw.flux[np.abs((raw.time - 9) % 40.0 - 20) < 0.3] -= 500e-6  # 14 saat süren çukurlar
    lc = clean(raw)
    sums = [cumulative(column) for column in regular_grid(lc)]
    signal = (0.0, 40.0 / EXPOSURE_DAYS, (29.0 - lc.time[0]) / EXPOSURE_DAYS - 10, 20)
    assert _sharpen(*sums, signal, 1.0, 24)[3] <= 24
    assert _sharpen(*sums, signal, 1.0, 999)[3] == 40


def test_an_odd_duration_costs_points(monkeypatch):
    lc = with_planets(fake_star(seed=CALM), (47.0, 12.0, 1.4))
    fair = max(light(lc, RANGED), key=lambda c: c.score)
    monkeypatch.setattr("skysearcher.light.ODD_LENGTH", 0.0)
    free = max(light(lc, RANGED), key=lambda c: c.score)
    ratio = fair.duration / transit_duration(fair.period, RANGED) / USUAL_LENGTH
    assert free.score - fair.score == pytest.approx(2 * abs(np.log(ratio)), abs=1e-6)
    assert free.score - fair.score < 1  # olağan süreli bir gezegen neredeyse hiç puan kaybetmez


def test_light_ignores_glitches_binaries_and_pulsating_stars():
    glitch, binary, pulsating = fake_star(CALM), fake_star(CALM), fake_star(CALM, spots=0)
    glitch.flux[20000:20024] -= 0.005
    binary.flux[np.abs((binary.time - 5) % 40.0 - 20) < 0.1] -= 0.05
    pulsating.flux += 0.002 * np.sin(2 * np.pi * pulsating.time / 0.31)
    for raw in (glitch, binary, pulsating):
        assert all(c.score < SCORE_LIMIT for c in light(clean(raw), RANGED))


def test_insolation_and_period_are_inverses():
    assert insolation_at(period_at(0.7, DWARF), DWARF) == pytest.approx(0.7)


def binary(raw, period, depth, ratio, second=0.5, t0=7.0):
    """Eğriye, kenarından sıyırarak tutulan bir çift yıldız ekler. İkinci tutulma birincinin `second` katı."""
    pair = RANGED | {"mass": RANGED["mass"] * (1 + ratio)}
    tried = np.linspace(1 - ratio, 1 + ratio, 2001)
    impact = tried[np.argmin(np.abs(_blocked(tried, ratio, pair) - depth))]
    phase = (raw.time - t0 + period / 2) % period - period / 2
    opposite = (raw.time - t0) % period - period / 2
    grid = np.linspace(-0.25 * period, 0.25 * period, 4001)
    shape, _ = _eclipse(grid, period, pair, ratio, impact)
    lost = np.interp(phase, grid, shape, 0, 0) + second * np.interp(opposite, grid, shape, 0, 0)
    return LightCurve(raw.time, raw.flux * (1 - lost), raw.segment)


def test_blocked_light_agrees_with_batman():
    phase = np.linspace(-0.1, 0.1, 81)
    flux, duration = transit_model(phase, DWARF, 40.0, 0.0, 1.5, 0.3)
    lost, same = _eclipse(phase, 40.0, DWARF, 1.5 / 109.076 / DWARF["radius"], 0.3)
    assert same == pytest.approx(duration, rel=1e-6)
    assert np.abs(1 - flux - lost).max() < 0.03 * lost.max()


def test_grazing_binaries_are_not_planets():
    raw, star = fake_star(5), RANGED | {"teff": 3500.0}
    planet = with_planets(raw, (30.0, 20.0, 2.0))
    pair = clean(binary(raw, 30.0, 1.8e-3, 0.5, second=0, t0=20.0))
    best = [max(judged(lc, star, light(lc, star)), key=lambda c: c.score) for lc in (planet, pair)]
    assert [round(c.period) for c in best] == [30, 30] and best[0].binary < BINARY_LIMIT < best[1].binary


def test_multiples_of_a_short_binary_are_recognised():
    raw = fake_star(6)
    pair, planet = clean(binary(raw, 0.5, 2e-3, 0.5)), with_planets(raw, (40.0, 20.0, 2.0))
    for lc, period, t0, expected in ((pair, 40.0, 7.0, True), (planet, 40.0, 20.0, False)):
        sums = [cumulative(column) for column in regular_grid(lc)]
        width = 4
        start = (t0 - lc.time[0]) / EXPOSURE_DAYS - (width - 1) / 2
        assert multiple_of_binary(*sums, period / EXPOSURE_DAYS, start % (period / EXPOSURE_DAYS), width) == expected


def save_star(folder, tic, lc):
    path = raw_path(tic, folder)
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez(path, time=lc.time, flux=lc.flux, segment=lc.segment)


def test_scan_reads_another_star_set(tmp_path):
    raw = fake_star(sectors=YEARS[:6])
    model, _ = transit_model(raw.time, DWARF, 9.3, 3.0, 2.5, 0.2)
    save_star(tmp_path, 7, LightCurve(raw.time, raw.flux * model, raw.segment))
    ((star, found),) = search_many([DWARF | {"tic": 7, "period_min": 3.0, "period_max": 40.0}], data=tmp_path)
    assert found[0].period == pytest.approx(9.3, abs=0.01)


def test_recheck_tells_a_real_signal_from_a_random_time():
    raw = fake_star(sectors=YEARS[:6])
    model, duration = transit_model(raw.time, DWARF, 9.3, 3.0, 2.5, 0.2)
    lc = clean(LightCurve(raw.time, raw.flux * model, raw.segment))
    used = lc.time[lc.time < 60]
    points = unseen(used, [lc])
    assert points[0].min() > used[-1] + 0.25  # aramada kullanılan ölçümler sınamaya girmez
    real = pd.Series(dict(tic=7, period=9.3, t0=3.0, hours=duration * 24))
    assert random_starts(points, real, 300)[1] < 0.05
    assert random_starts(points, pd.concat([real.drop("t0"), pd.Series({"t0": 6.0})]), 300)[1] > 0.05


def test_recheck_uses_half_hour_images():
    """İlk 26 sektörün tam kare görüntüleri yarım saatte bir alındı. Ölçüm sayısı ona göre beklenmeli, yoksa kısa geçişlerin hepsi atlanır."""
    raw = fake_star(sectors=(1, 2, 3), spots=0.0)
    model, _ = transit_model(raw.time, DWARF, 9.3, 3.0, 2.5, 0.2)
    blocks = len(raw.time) // 3 * 3
    time, flux = (v[:blocks].reshape(-1, 3).mean(1) for v in (raw.time, raw.flux * model))
    slow, fast = (clean(LightCurve(t, f, split_segments(t, np.zeros(len(t))))) for t, f in ((time, flux), (raw.time, raw.flux * model)))
    centers = 3.0 + 9.3 * np.arange(8)
    seen = [np.array([d for c in centers if (d := depth_at(lc, c, 1.1))]) for lc in (slow, fast)]
    assert len(seen[0]) == len(seen[1]) > 4
    assert np.average(seen[0][:, 0]) == pytest.approx(np.average(seen[1][:, 0]), rel=0.3)
    c = pd.Series(dict(tic=7, period=9.3, t0=3.0, hours=1.1))
    (_, _, count), share = random_starts(unseen(np.array([-9.0, -8.0]), [slow]), c, 300)
    assert count >= len(seen[0]) and share < 0.05
    assert depth_at(slow, 300.0, 1.1) is None  # ölçüm olmayan an yine atlanır
