"""Büyük taramanın raporundaki sayılar depodaki sonuç dosyalarıyla aynı mı? Işık eğrisi ve ağ gerektirmez.

`survey/` tablolarından yeniden sayılır, `summary.json` ve iki dildeki raporla karşılaştırılır. Ters çevrilmiş ve karıştırılmış eğrilerle
yapay gezegenlerin satırları depoda olmadığı için onlar yalnızca özetle karşılaştırılır. Üç Kepler sınavının tablosu hiç denetlenemez,
çünkü sonuç dosyaları depoda yok.
"""
import json
import re
from pathlib import Path

import pandas as pd
import pytest

from skysearcher.cases import DATA

ROOT = Path(__file__).resolve().parent.parent
both = pytest.mark.parametrize("name", ["README.en.md", "README.md"])


@pytest.fixture(scope="module")
def survey():
    summary = json.loads((ROOT / "survey/summary.json").read_text(encoding="utf-8"))
    return pd.read_csv(ROOT / "survey/stars.csv"), pd.read_csv(ROOT / "survey/candidates.csv"), summary


def tables(path):
    """Dosyadaki tablolar: her satır, hücrelerindeki sayıların listesi. Binlik ve ondalık işareti dosyanın diline göre okunur."""
    thousands, point = (",", ".") if path.name.endswith("en.md") else (".", ",")

    def numbers(cell):
        return [float(x.replace(thousands, "").replace(point, ".")) for x in re.findall(r"\d+(?:[.,]\d+)*", cell)]

    found = re.findall(r"(?:^\|.*\n)+", path.read_text(encoding="utf-8"), flags=re.M)
    return [[[numbers(cell) for cell in row.strip("|").split("|")] for row in part.splitlines()[2:]] for part in found]


def test_survey_summary(survey):
    stars, signals, summary = survey
    assert [len(stars), stars.points.notna().sum(), (stars.searchable == True).sum()] == [summary[k] for k in ("stars", "downloaded", "searched")]  # noqa: E712
    assert [len(signals), signals.kepid.nunique()] == [summary["signals"], summary["stars_with_signal"]]
    assert signals.decision.value_counts().to_dict() == summary["decisions"]
    assert signals.reasons[signals.decision == "elendi"].value_counts().to_dict() == summary["rejected_because"]
    for cut, counts in summary["above"].items():
        over = signals[signals.score > float(cut)]
        assert over.catalog.isna().sum() == counts["uncatalogued"]
        assert over.decision.isin(["öne çıkan sinyal", "zayıf sinyal"]).sum() == counts["kept"]


@both
def test_survey_report(survey, name):
    stars, signals, summary = survey
    sizes, standout, above, reasons, *_ = tables(ROOT / "survey" / name)
    decided = summary["decisions"]
    assert [row[1][0] for row in sizes] == [
        summary["stars"], summary["downloaded"], summary["searched"], summary["signals"],
        decided["bilinen gezegen"], decided["elendi"], decided["zayıf sinyal"], decided["öne çıkan sinyal"]]
    assert sizes[3][1][1] == summary["stars_with_signal"]
    assert sizes[4][1] == [decided[kind] for kind in ("bilinen gezegen", "bilinen aday", "bilinen sahte")]

    columns = dict(period=0.005, radius=0.005, insolation=0.005, transits=0, snr=0.05, score=0.05, false_alarm=5e-6)  # yuvarlama payı
    best = signals[signals.decision == "öne çıkan sinyal"].set_index("kepid")
    assert {row[0][0] for row in standout} == set(best.index)
    for kepid, *cells in standout:
        for (column, step), cell in zip(columns.items(), cells, strict=True):
            assert cell[0] == pytest.approx(best[column][kepid[0]], abs=1.01 * step), column

    for (cut,), *cells in above:
        counts = summary["above"][f"{cut:g}"]
        assert [cell[0] for cell in cells] == [counts[key] for key in ("uncatalogued", "kept", "inverted", "scrambled")]
    assert [row[1][0] for row in reasons] == list(summary["rejected_because"].values())


@both
def test_star_set_table(name):
    stars = pd.read_csv(DATA / "stars.csv")
    counts = pd.crosstab(stars.split, stars.group)
    text = (ROOT / name).read_text(encoding="utf-8")
    rows = re.findall(r"^\| `(\w+)` \| (\d+) \| (\d+) \| (\d+) \|", text, flags=re.M)
    assert {split for split, *_ in rows} == set(counts.index) and stars.kepid.is_unique
    for split, *row in rows:
        assert [int(x) for x in row] == [counts[group][split] for group in ("quiet", "planet", "decoy")]
