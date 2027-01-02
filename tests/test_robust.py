"""Ters giden durumlar: ağ kopuk, dosya bozuk. Hepsi ağ ve veri gerektirmeden denenir."""
import io
import os
import subprocess
import sys
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
import requests

from skysearcher import cases, catalog, prepare, scan
from skysearcher.evaluate import Candidate
from skysearcher.lightcurve import EXPOSURE_DAYS


def reply(status, content=b"icerik", **headers):
    answer = requests.Response()
    answer.status_code, answer._content = status, content
    answer.headers.update(headers)
    return answer


def quarter_file():
    """Bir çeyreğin ölçümlerinden oluşan küçük bir FITS dosyası."""
    from astropy.io import fits

    time = 130 + np.arange(0, 80, EXPOSURE_DAYS)
    flux = np.random.default_rng(1).normal(1000, 1, len(time))
    columns = [fits.Column(name, kind, array=values) for name, kind, values in (
        ("TIME", "D", time), ("PDCSAP_FLUX", "E", flux), ("SAP_QUALITY", "J", np.zeros(len(time), int)))]
    file, first = io.BytesIO(), fits.PrimaryHDU()
    first.header["QUARTER"] = 1
    fits.HDUList([first, fits.BinTableHDU.from_columns(columns)]).writeto(file)
    return file.getvalue()


@pytest.fixture
def archive(monkeypatch):
    """Her yıldızın tek dosyası olan sahte arşiv. `broken`: {yıldız: hata veya bozuk içerik}, `asked`: istenen dosyalar."""
    broken, asked = {}, []

    def get(url):
        name = url.rstrip("/").split("/")[-1]
        if not name.endswith(".fits"):
            return f'<a href="kplr{name}-2009_llc.fits">'.encode()
        asked.append(int(name[4:13]))
        answer = broken.get(asked[-1], quarter_file())
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(catalog, "time", SimpleNamespace(sleep=lambda seconds: None), raising=False)
    monkeypatch.setattr(requests.Session, "get", lambda self, url, **_: reply(200, get(url)))
    return broken, asked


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


@pytest.mark.filterwarnings("error::ResourceWarning", "error::pytest.PytestUnraisableExceptionWarning")  # açık kalan dosya Windows'ta silinemez
@pytest.mark.parametrize("left", (0, 30, 2000), ids=("boş", "30 bayt", "yarım"))
def test_damaged_file_is_downloaded_again(archive, tmp_path, left):
    good, path = cases.load_raw(7, tmp_path), tmp_path / "raw" / "000000007.npz"
    path.write_bytes(path.read_bytes()[:left])
    again = cases.load_raw(7, tmp_path)
    assert np.array_equal(again.time, good.time) and archive[1] == [7, 7]
    assert [file.name for file in path.parent.iterdir()] == [path.name] and not list((tmp_path / "fits").iterdir())


def test_interrupted_write_leaves_no_half_file(archive, tmp_path, monkeypatch):
    def full_disk(path, **_):
        open(path, "wb").write(b"yarim")
        raise OSError("disk dolu")

    monkeypatch.setattr(cases.np, "savez_compressed", full_disk)
    with pytest.raises(OSError):
        cases.load_raw(7, tmp_path)
    assert not (tmp_path / "raw" / "000000007.npz").exists()


def test_one_bad_star_does_not_stop_prepare(archive, tmp_path, monkeypatch, capsys):
    broken, _ = archive
    broken |= {7: b"<html>bakim</html>", 8: requests.ConnectionError("koptu")}
    monkeypatch.setattr(prepare, "load_raw", lambda kepid, **_: cases.load_raw(kepid, tmp_path))
    monkeypatch.setattr(prepare, "load_tables", lambda: (pd.DataFrame({"kepid": (7, 8, 9)}), None))
    monkeypatch.setattr(sys, "argv", ["prepare"])
    with pytest.raises(SystemExit) as end:
        prepare.main()
    said = capsys.readouterr().out
    assert end.value.code == 1 and "İnmedi: 7" in said and "İnmedi: 8" in said and "İnmedi: 9" not in said
    broken.clear()  # bozuk inen dosya saklanmamış olmalı
    assert prepare._attempt(7) is None and (tmp_path / "raw" / "000000007.npz").exists()


def test_scan_reports_a_lost_star_and_shows_the_others(monkeypatch, capsys):
    def load(kepid):
        if kepid == 6497146:
            raise requests.ConnectionError("koptu")

    monkeypatch.setattr(scan, "load_raw", load)
    monkeypatch.setattr(scan, "clean", lambda raw: raw)
    monkeypatch.setattr(scan, "light", lambda lc, star: [Candidate(20.0, 30.0, 1.0, 0.1, 20.0, 1.0)])
    monkeypatch.setattr(scan.native, "LIBRARY", scan.native.LIBRARY.with_name("yok"))
    monkeypatch.setattr(scan, "cool_stars", lambda: (_ for _ in ()).throw(requests.ConnectionError("koptu")))
    monkeypatch.setattr(sys, "argv", ["scan", "6497146", "8120608", "1"])
    with pytest.raises(SystemExit) as end:
        scan.main()
    said = capsys.readouterr().out
    assert end.value.code == 1 and "6497146: eğrisi alınamadı" in said and "1: taranmadı" in said
    assert "8120608           30.0" in said
