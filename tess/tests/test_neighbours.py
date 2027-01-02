"""Komşu yıldız hesabının sınamaları. İnternet gerektirmez."""
import numpy as np
import pandas as pd

from skysearcher import neighbours, network, vet
from skysearcher.cases import DATA, load_tables
from skysearcher.evaluate import Candidate

APERTURE = np.hypot(*np.mgrid[-5:6, -5:6]) < 1.6


def test_only_part_of_a_distant_star_falls_on_the_aperture():
    share, center = neighbours.collected(np.array([[5.0, 5.0], [6.0, 5.0], [8.0, 5.0], [5.0, 8.0]]), APERTURE)
    assert 0.7 < share[0] < 1 and share[0] > share[1] > share[2] > 0
    assert np.allclose(center[0], 5) and 5 < center[2, 0] < 7  # merkez açıklığın içine kaymış görünür
    assert np.isclose(share[2], share[3]) and np.allclose(center[2], center[3][::-1])  # sütun doğu, satır kuzey karışmasın


def ratio_of(place, light=0.1, depth=1e-3, error=2.0, sectors=3):
    """12 açı saniyesi doğuda tek komşusu olan yıldızda, ışığın `place` konumundan azaldığı ölçülürse."""
    ones = np.ones((sectors, 2))
    centers, ratio = np.array([[[0.0, 0.0], [12.0, 0.0]]] * sectors), np.array([[1.0, light]] * sectors)
    return neighbours.elsewhere(place * ones, ones, np.full(2, error), centers, ratio, depth)


def test_the_measured_place_decides_between_the_star_and_its_neighbour():
    here, there = np.zeros(2), np.array([12.0, 0.0])
    assert ratio_of(here) < 0.01 and ratio_of(there) > 5
    assert ratio_of(there * 2 / 3) > 3 and ratio_of(there * 2 / 3, light=1e-3) < 1  # bu kadar sönük komşu tam tutulsa da çukuru yapamaz
    assert ratio_of(-there * 2 / 3) < 0.5  # orada yıldız yok ve ölçüm kesin değil: gürültü olabilir
    assert ratio_of(-there) > 5  # yıldız yok ama ölçüm kesin: listede olmayan bir kaynak
    assert ratio_of(there, error=20.0) < 1  # belirsiz ölçüm kimseyi elemez


def test_a_crowded_field_alone_does_not_reject_a_planet():
    rng, sectors = np.random.default_rng(0), 4
    centers = np.concatenate([np.zeros((1, 2)), rng.uniform(-45, 45, (30, 2))])
    centers = centers[np.r_[True, np.hypot(*centers[1:].T) > 15]]
    ones = np.ones((sectors, 2))
    value = neighbours.elsewhere(0 * ones, ones, np.full(2, 2.5), np.array([centers] * sectors), np.ones((sectors, len(centers))), 1e-3)
    assert value < 0.1


def test_the_star_is_not_its_own_neighbour():
    """Yılda 2 açı saniyesi kayan yıldız Gaia'da 32 açı saniyesi ötede görünür, onun yerinde şimdi başka bir yıldız vardır."""
    star = pd.Series(dict(tic=7, ra=100.0, dec=60.0, tessmag=11.0))
    east = np.array([32.0, 0.5, 40.0]) / 3600 / np.cos(np.radians(60))
    near = pd.DataFrame(dict(ra=100 + east, dec=60.0, pmra=[2000.0, 0, 0], pmdec=0.0, phot_g_mean_mag=[12.3, 14.0, 15.0], bp_rp=[2.8, 1.0, np.nan]))
    chosen = neighbours._choose(star, near)
    assert len(chosen) == 2 and np.allclose(chosen[:, 1], [0.5, 40.0], atol=0.01) and (chosen[:, 5] < 0.2).all()


def test_neighbours_move_with_the_years(tmp_path):
    path = tmp_path / "neighbours.npz"
    rows = np.array([[5, 1, 1, 0, 0, 1], [7, 10, 0, 1, 0, 0.5], [7, 0, 20, 0, 0, 0.1], [9, 1, 1, 0, 0, 1]], float)
    np.savez(path, **{name: rows[:, i] for i, name in enumerate(neighbours.COLUMNS)}, empty=np.array([8]))
    place, light = neighbours.around(7, 2020.0, motion=(0.5, 0.0), path=path)
    assert np.allclose(place, [[10 + 4 - 10, 0], [-10, 20]]) and np.allclose(light, [0.5, 0.1])
    assert neighbours.around(8, 2020.0, path=path)[0].shape == (0, 2)


def test_table_covers_the_searched_stars():
    stars, table = load_tables()[0], neighbours._table(neighbours.TABLE)
    assert np.isin(stars.tic, table["tic"]).mean() > 0.95 and (np.diff(table["tic"]) >= 0).all()
    assert np.isfinite(np.stack([table[name] for name in neighbours.COLUMNS])).all() and (table["light"] > 0).all()


def test_the_place_joins_the_binary_answer():
    c = Candidate(12.0, 5.0, 1.0, 0.05, 9.0)
    c.binary, c.noise = -1.0, -3.0
    assert network.accepted(c) and network.accepted(c, elsewhere=1.5) and not network.accepted(c, elsewhere=2.0)
    assert network.accepted(c, siblings=1, elsewhere=2.0)
    row = dict(
        known="", neighbour="", own=9, alone=9, odd_even=0.5, secondary=1.0, snr=9.0, score=12.0, at_edges=0.0, strongest=8.0, chance=0.0,
        siblings=0, binary=-1.0, noise=-3.0,
    )
    assert vet.judge(row | {"elsewhere": np.nan}) == vet.judge(row | {"elsewhere": 0.3}) == vet.NEW
    assert vet.judge(row | {"elsewhere": 2.0}) == "ışık komşu yıldızdan azalıyor olabilir"
    assert vet.judge(row | {"elsewhere": 2.0, "siblings": 1}) == vet.NEW


def test_a_star_without_measured_motion_is_found_by_its_light():
    """Gaia bazı yakın yıldızların hareketini ölçemedi. Yerinden kaymış görünen böyle bir yıldız parlaklığından tanınır, ama tek aday olmalı."""
    star = pd.Series(dict(tic=7, ra=100.0, dec=60.0, tessmag=11.0))
    near = pd.DataFrame(dict(dec=60.0, pmra=[np.nan, 3.0, np.nan], pmdec=[np.nan, 1.0, np.nan], phot_g_mean_mag=[12.3, 14.9, 16.0], bp_rp=[2.8, 1.0, np.nan]))
    near["ra"] = 100 + np.array([9.0, 1.0, 40.0]) / 3600 / np.cos(np.radians(60))
    assert np.allclose(neighbours._choose(star, near)[:, 1], [1.0, 40.0], atol=0.01)
    assert neighbours._choose(star, near.assign(phot_g_mean_mag=[13.5, 14.9, 16.0])) is None  # parlaklık uymuyor
    twin = pd.concat([near, near[:1].assign(ra=99.99)], ignore_index=True)
    assert neighbours._choose(star, twin) is None  # iki benzer: hangisi olduğu bilinmiyor


def test_an_unidentified_star_is_not_a_star_without_neighbours(tmp_path, monkeypatch):
    path = tmp_path / "neighbours.npz"
    np.savez(path, **{name: np.array([5.0]) for name in neighbours.COLUMNS}, empty=np.array([7]))
    assert neighbours.checked(5, path) and neighbours.checked(7, path) and not neighbours.checked(8, path)
    measured = np.zeros(2), np.ones(2), np.zeros((1, 2)), np.ones(1)
    monkeypatch.setattr(vet, "get", lambda url: b"")
    monkeypatch.setattr(vet, "_sector_offset", lambda *_: measured)
    files = pd.DataFrame(dict(tic=[7, 7, 8, 8], sector=[1, 2, 1, 2], start=1, code=1))
    empty, unknown = (vet.centroid(dict(tic=tic, depth=1000.0), files, path) for tic in (7, 8))
    assert empty["elsewhere"] < 0.01 and unknown["offset"] == 0 and np.isnan(unknown["elsewhere"])


def test_every_searched_star_is_listed_or_known_to_be_missing():
    """Listede olmayan yıldız 'bakılamadı' sayılır, bu yüzden listeler taranan yıldızların neredeyse hepsini içermeli."""
    for folder, missing in ((DATA, {90452897}), (DATA / "hosts", set()), (DATA / "new", {7439480, 166184428, 198211976, 236934937, 332657786, 396643448})):
        table = neighbours._table((folder if folder.name == "new" else DATA) / "neighbours.npz")
        assert set(load_tables(folder)[0].tic) - set(table["tic"]) - set(table["empty"]) == missing
