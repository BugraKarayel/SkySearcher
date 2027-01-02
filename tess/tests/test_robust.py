"""Ters giden durumlar: veri yok, ağ kopuk, dosya bozuk. Hepsi ağ ve veri gerektirmeden denenir."""
import io
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import requests

from skysearcher import cases, catalog, prepare, scan
from skysearcher.cases import raw_path
from skysearcher.evaluate import Candidate
from skysearcher.lightcurve import EXPOSURE_DAYS

RESULT = Path("results/candidates.csv")
FILES = [(tic, sector, 1, 1) for tic in (1, 2) for sector in (5, 6)]


def reply(status, **headers):
    answer = requests.Response()
    answer.status_code, answer._content = status, b"icerik"
    answer.headers.update(headers)
    return answer


def sector_file(sector):
    """Bir sektörün 10 dakikalık ölçümlerinden oluşan küçük bir FITS dosyası."""
    from astropy.io import fits

    time = np.arange(0, 25, EXPOSURE_DAYS) + 27.4 * sector
    flux = np.random.default_rng(sector).normal(1000, 1, len(time))
    columns = [fits.Column(name, kind, array=values) for name, kind, values in (
        ("TIME", "D", time), ("PDCSAP_FLUX", "E", flux), ("QUALITY", "J", np.zeros(len(time), int)))]
    file = io.BytesIO()
    fits.HDUList([fits.PrimaryHDU(), fits.BinTableHDU.from_columns(columns)]).writeto(file)
    return file.getvalue()


@pytest.fixture
def archive(tmp_path, monkeypatch):
    """İki yıldızlı ve dosyasız bir üçüncü yıldızlı set. `broken`: {(yıldız, sektör): hata veya bozuk içerik}."""
    stars = pd.DataFrame({"tic": (1, 2, 3), "scan": True, "group": ("planet", "quiet", ""), "split": "dev",
                          "radius": 0.5, "mass": 0.5, "teff": 3500.0, "period_min": 3.0, "period_max": 40.0})
    stars.to_csv(tmp_path / "stars.csv", index=False)
    pd.DataFrame(columns=["tic"]).to_csv(tmp_path / "signals.csv", index=False)
    pd.DataFrame(FILES, columns=["tic", "sector", "start", "code"]).to_csv(tmp_path / "files.csv", index=False)
    (tmp_path / "shared.csv").write_text("start,end\n-2,-1\n")
    broken = {}

    def get(url):
        tic, sector = map(int, url.split("/"))
        answer = broken.get((tic, sector), sector_file(sector))
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(prepare, "file_url", lambda tic, sector, start, code: f"{tic}/{sector}")
    monkeypatch.setattr(prepare, "get", get)
    monkeypatch.setattr(prepare, "ProcessPoolExecutor", ThreadPoolExecutor)  # sahte arşiv başka süreçte görünmez
    return tmp_path, broken


def run(monkeypatch, module, *words):
    monkeypatch.setattr(sys, "argv", ["program", *map(str, words)])
    with pytest.raises(SystemExit) as end:
        module.main()
    return int(end.value.code or 0)


@pytest.mark.parametrize("encoding, written", (("cp1252", "utf-8"), ("cp1254", "cp1254"), ("utf-8", "utf-8")))
def test_output_survives_a_western_code_page(encoding, written):
    command = [sys.executable, "-m", "skysearcher.scan", "--help"]
    done = subprocess.run(command, cwd=cases.DATA.parent, env=os.environ | {"PYTHONIOENCODING": encoding}, capture_output=True)
    assert done.returncode == 0 and "Yıldızlarda gezegen adayı arar." in done.stdout.decode(written)


def test_retries_wait_longer_each_time(monkeypatch):
    waits, answers = [], [reply(503), reply(429, **{"Retry-After": "7"}), reply(503, **{"Retry-After": "900"}), reply(500), reply(200)]
    monkeypatch.setattr(catalog.time, "sleep", waits.append)
    monkeypatch.setattr(requests.Session, "get", lambda *_, **__: answers.pop(0))
    assert catalog.get("adres") == b"icerik"
    assert waits == [1, 7, catalog.LONGEST_WAIT, 8]


def test_missing_file_is_asked_once_and_the_last_error_is_raised(monkeypatch):
    waits, count = [], []
    monkeypatch.setattr(catalog.time, "sleep", waits.append)
    for status, asked in ((404, 1), (503, 5)):
        monkeypatch.setattr(requests.Session, "get", lambda *_, **__: count.append(1) or reply(status))
        with pytest.raises(requests.HTTPError):
            catalog.get("adres")
        assert len(count) == asked
        count.clear()
    assert waits == [1, 2, 4, 8]


def test_prepare_skips_stars_without_files(archive, monkeypatch, capsys):
    data, _ = archive
    assert run(monkeypatch, prepare, "--data", data) == 0
    assert raw_path(1, data).exists() and raw_path(2, data).exists() and not raw_path(3, data).exists()
    said = capsys.readouterr().out
    assert "1 yıldızın dosya listesinde hiç dosyası yok" in said and "2/2 yıldız hazır" in said


@pytest.mark.parametrize("problem", (requests.ConnectionError("koptu"), b"<html>bakim</html>", b""), ids=("ağ", "html", "boş"))
def test_star_with_a_lost_sector_is_fetched_again(archive, monkeypatch, capsys, problem):
    data, broken = archive
    broken[1, 6] = problem
    assert run(monkeypatch, prepare, "--data", data) == 1
    assert not raw_path(1, data).exists() and raw_path(2, data).exists()
    assert "İnmedi: 1 6" in capsys.readouterr().out
    broken.clear()
    assert run(monkeypatch, prepare, "--data", data) == 0
    with np.load(raw_path(1, data)) as saved:
        assert np.ptp(saved["time"]) > 27  # iki sektör de yerinde


def test_sector_missing_from_the_archive_does_not_block_the_star(archive, monkeypatch, capsys):
    data, broken = archive
    broken[1, 6] = requests.HTTPError(response=reply(404))
    assert run(monkeypatch, prepare, "--data", data) == 0
    assert raw_path(1, data).exists() and "Arşivde yok: 1 6" in capsys.readouterr().out


@pytest.fixture
def results(archive, monkeypatch):
    """Dolu bir results/candidates.csv ve her yıldızda bir aday bulan sahte arama."""
    data, broken = archive
    monkeypatch.chdir(data)
    RESULT.parent.mkdir()
    RESULT.write_text("eski\n")
    monkeypatch.setattr(scan, "DATA", data.resolve())
    monkeypatch.setattr(scan, "search_one", lambda star, data: [Candidate(20.0, 10.0, 1.0, 0.1, 20.0, 1.0, -5.0, -5.0)])
    return data, broken


def test_only_a_full_scan_replaces_the_result_file(results, monkeypatch, capsys):
    data, _ = results
    old = lambda: RESULT.read_text() == "eski\n"
    assert run(monkeypatch, scan, "--group", "planet", "--data", data) == 1 and old()
    assert "1 yıldızın eğrisi yok, taranmadı (1)" in capsys.readouterr().out
    assert run(monkeypatch, scan, 1, "--data", data) == 0 and old()  # eğrisi kendiliğinden iner
    assert "1 yıldız" in capsys.readouterr().out and raw_path(1, data).exists() and not raw_path(2, data).exists()
    assert run(monkeypatch, scan, 1, "--data", data, "--out", "ayri/tek.csv") == 0 and old()
    assert pd.read_csv("ayri/tek.csv").tic.tolist() == [1]
    assert run(monkeypatch, scan, "--all", "--data", data) == 0 and old()  # 2 ve 3 numaranın eğrisi yok
    assert "2 yıldızın eğrisi yok, taranmadı (2, 3)" in capsys.readouterr().out
    for tic in (2, 3):
        raw_path(tic, data).write_bytes(raw_path(1, data).read_bytes())
    assert run(monkeypatch, scan, "--all", "--data", data, "--limit", 99) == 0 and old()  # boş tablo yazılmaz
    assert run(monkeypatch, scan, "--all", "--data", data) == 0
    assert pd.read_csv(RESULT).tic.tolist() == [1, 2, 3]


def test_a_star_that_cannot_be_downloaded_is_reported(results, monkeypatch, capsys):
    data, broken = results
    broken[1, 5] = requests.ConnectionError("koptu")
    assert run(monkeypatch, scan, 1, 2, 3, "--data", data) == 1
    said = capsys.readouterr().out
    assert "İnmedi: 1 5" in said and "2 yıldızın eğrisi yok, taranmadı (1, 3)" in said and "1 yıldız 0 saniyede" in said
