"""README'lerdeki sayılar depodaki sonuç dosyalarıyla aynı mı? Işık eğrisi ve ağ gerektirmez, birkaç saniye sürer.

Her sayı `results/` ve `data/` içindeki tablolardan yeniden hesaplanır ve iki dildeki README'den okunanla karşılaştırılır. Sonuç dosyası
yenilenip README unutulursa (veya tersi) test kırılır. Dosyası depoda olmayanlar yalnızca JSON özetiyle karşılaştırılır (ışığın yerinin
benzetimi, çiftler) veya hiç denetlenemez: gerçek sinyallerde önceki sürümün sütunu, 30.000 `limit` eğrisi, karıştırma sayıları.
"""
import json
import math
import re

import numpy as np
import pandas as pd
import pytest

from skysearcher.cases import DATA, load_tables
from skysearcher.evaluate import summarize
from skysearcher.network import accepted

ROOT = DATA.parent
LANGUAGES = {"en": "README.en.md", "tr": "README.md"}
TEXT = {lang: (ROOT / name).read_text(encoding="utf-8") for lang, name in LANGUAGES.items()}
JSON_KEYS = dict(empty="false_alarms", injected="recall", injected_hard="recall_snr_5_12", near="recall_near", near_hard="recall_near_snr_5_12",
                 grazing="grazing_accepted", short="short_accepted", blend="blend_accepted", shape="shape_accepted")
HARD, BINARIES = ("injected_hard", "near_hard"), ("blend", "shape", "grazing", "short")
# Sınav -> README başlıkları ve tablonun satırları. "%": yüzde, "/": kaçı/toplam, "n": yalnızca sayı
EXAMS = {
    "final2": (dict(en="Third exam", tr="Üçüncü sınav"),
               [("%", "injected"), ("%", "injected_hard"), ("n", "empty"), ("/", "grazing"), ("/", "short")]),
    "final3": (dict(en="Fourth exam", tr="Dördüncü sınav"),
               [("%", "injected"), ("%", "injected_hard"), ("%", "near"), ("%", "near_hard"), ("n", "empty"), ("/", "grazing"), ("/", "short")]),
    "final4": (dict(en="Fifth exam", tr="Beşinci sınav"),
               [("/", "blend"), ("/", "shape"), ("/", "grazing"), ("/", "short"), ("n", "empty"), ("%", "injected_hard"), ("%", "near_hard")]),
    "final5": (dict(en="Sixth exam", tr="Altıncı sınav"), [("/", *BINARIES), ("n", "empty"), ("%", "injected_hard"), ("%", "near_hard")]),
    "final6": (dict(en="This version against the previous one", tr="Önceki sürümden bu sürüme"),
               [("%", *HARD), ("%", "injected_hard"), ("%", "near_hard"), ("%", "injected"), ("%", "near"), ("/", *BINARIES),
                ("/", "blend"), ("/", "shape"), ("/", "grazing"), ("/", "short"), ("n", "empty")]),
}
both = pytest.mark.parametrize("lang", LANGUAGES)
every_exam = pytest.mark.parametrize("exam", EXAMS)


def numbers(text, lang):
    """Metindeki sayılar: "749/4.800" -> [749, 4800], "+2,5 (+1,8 ile +3,2)" -> [2.5, 1.8, 3.2], "%70-99" -> [70, 99]. Adresler atlanır."""
    thousands, point = (".", ",") if lang == "tr" else (",", ".")
    found = re.findall(r"(?<!\d)-?\d+(?:[.,]\d+)*", re.sub(r"\]\([^)]*\)|arXiv:\S+", "", text))
    return [float(x.replace(thousands, "").replace(point, ".")) for x in found]


def section(lang, **title):
    """Başlığı verilen sözle başlayan bölüm, sonraki başlığa kadar."""
    return re.search(rf"^#+ {re.escape(title[lang])}.*\n((?:(?!#).*\n)*)", TEXT[lang], flags=re.M)[1]


def table(lang, title, order=0):
    """Başlığın altındaki `order` numaralı tablo: her satır, hücrelerindeki sayıların listesi."""
    rows = re.findall(r"(?:^\|.*\n)+", section(lang, **title), flags=re.M)[order].splitlines()[2:]
    return [[numbers(cell, lang) for cell in row.strip("|").split("|")] for row in rows]


def paragraph(lang, **start):
    """İki dilde verilen sözden sonra, paragrafın veya maddenin sonuna kadar geçen sayılar."""
    return numbers(re.split(r"\n\n|\n- ", TEXT[lang].split(start[lang], 1)[1], maxsplit=1)[0], lang)


def close(cells, expected, tolerance=0.051):
    """Tablo bir basamak yazıyor, hesap onun yuvarlanma payı kadar ayrılabilir."""
    assert np.concatenate(cells) == pytest.approx(np.concatenate(expected), abs=tolerance)


def load_json(exam):
    return json.loads((ROOT / f"results/light_{exam}.json").read_text(encoding="utf-8"))


def read(exam):
    """Sınavın soruları: sürüm başına, satırları aynı sırada bir tablo (tic, kind, found) ve JSON özeti."""
    rows, summary = pd.read_csv(ROOT / f"results/light_{exam}.csv"), load_json(exam)
    rows = rows.sort_values(["tic", "kind", "index"])
    rows["kind"] = rows.kind.replace(r"_(snr_5_12|zor)$", "_hard", regex=True)
    if exam == "final6":
        return {name: rows.assign(found=rows[f"found_{name.split()[0]}"]) for name in summary["surumler"]}, summary
    if "found" not in rows:  # final2 ve final3 yalnızca puanı yazıyor, eşikleri özette
        cut = rows.version.map({name: v.get("threshold", summary.get("esik")) for name, v in summary["surumler"].items()})
        rows["found"] = np.where(rows.kind.str.contains("injected|near"), rows.match_score, rows.score) > cut
    return {name: rows[rows.version == name].reset_index(drop=True) for name in summary["surumler"]}, summary


def change(new, old, kinds, rounds=2000):
    """İki sürümün farkı ve %95 güven aralığı, puan. Yıldızlar bütün sorularıyla birlikte yeniden örneklenir."""
    here = new.kind.isin(kinds)
    gain = (new.found[here].astype(float) - old.found[here]).groupby(new.tic[here]).sum().to_numpy()
    draws = gain[np.random.default_rng(0).integers(0, len(gain), (rounds, len(gain)))].sum(1)
    return 100 / here.sum() * np.array([gain.sum(), *np.percentile(draws, [2.5, 97.5])])


def exact_interval(count, total):
    """Oranın %95 güven aralığı (Clopper-Pearson), yüzde."""
    p = np.linspace(0, 1, 10001)
    chance = np.array([math.comb(total, i) * p**i * (1 - p) ** (total - i) for i in range(count + 1)])
    return [100 * p[1 - chance[:-1].sum(0) >= 0.025][0], 100 * p[chance.sum(0) >= 0.025][-1]]


@both
@every_exam
def test_exam_table(exam, lang):
    title, kinds = EXAMS[exam]
    versions, _ = read(exam)
    rows = table(lang, title)
    assert len(rows) == len(kinds)
    for (label, *cells), (style, *kind) in zip(rows, kinds):
        found = [v.found[v.kind.isin(kind)] for v in versions.values()]
        expected = [dict([("%", [100 * f.mean()]), ("/", [f.sum(), len(f)]), ("n", [f.sum()])])[style] for f in found]
        close(cells[:len(found)], expected)
        assert style == "/" or len(found[0]) in label


@every_exam
def test_exam_summary(exam):
    versions, summary = read(exam)
    rounded = exam == "final2"  # orada puan, eşik ve sinyal gücü yuvarlanmış, sınırda kalan bir soru yer değiştirebiliyor
    assert {len(set(v.tic)) for v in versions.values()} == {summary["stars"]}
    for name, rows in versions.items():
        for kind, found in rows.groupby("kind").found:
            count, total = summary["surumler"][name][JSON_KEYS[kind]]
            assert total == len(found) and abs(count - found.sum()) <= rounded
        for key, kind in (("recall_by_snr", "injected"), ("recall_near_by_snr", "near")):
            planets = rows[rows.kind.str.startswith(kind)]
            for span, (share, total) in summary["surumler"][name].get(key, {}).items():
                low, high = map(float, span.split("-"))
                found = planets.found[planets.snr.between(low, high, inclusive="left")]
                assert abs(len(found) - total) <= rounded and found.mean() == pytest.approx(share, abs=0.003 if rounded else 6e-5), (key, span)


@both
def test_latest_exam_intervals(lang):
    versions, _ = read("final6")
    old, interim, new = versions.values()
    rows = table(lang, EXAMS["final6"][0])
    for cells, (_, *kinds) in zip(rows, EXAMS["final6"][1]):
        close(cells[-1:], [change(new, old, kinds)], 0.15)
    last = paragraph(lang, en="**The gain of the last change is small.**", tr="**Son değişikliğin kazancı küçük.**")
    close([last], [np.r_[change(new, interim, HARD), change(new, interim, BINARIES)]], 0.15)
    alarms = paragraph(lang, en="**False alarms rose a little**", tr="**Yanlış alarm biraz arttı.**")[:2]
    close([alarms], [[100 * v.found[v.kind == "empty"].mean() for v in (old, new)]])


@both
def test_intervals_of_earlier_exams(lang):
    versions, _ = read("final5")
    old, new = versions.values()
    gain = paragraph(lang, en="The gain was ", tr="Zor gezegenlerde kazanç ")[:4]  # çiftlerdeki azalma artı işaretle yazılmış
    close([gain], [np.r_[change(new, old, HARD)[1:], change(old, new, BINARIES)[1:]]], 0.15)
    versions, _ = read("final3")
    old, new = versions.values()
    difference = paragraph(lang, en="**Nothing is lost in the habitable zone.**", tr="**Yaşanabilir bölgede kayıp yok.**")[:2]
    close([difference], [change(new, old, ["injected"])[1:]], 0.15)
    versions, _ = read("final2")
    old, *_, new = versions.values()
    gain = paragraph(lang, en="**The gain is not luck.**", tr="**Kazanç rastlantı değil.**")
    close([gain[:4]], [np.r_[change(new, old, ["injected"])[1:], change(new, old, ["injected_hard"])[1:]]], 0.15)
    hard = new.kind == "injected_hard"
    assert {(new.found & ~old.found)[hard].sum(), (old.found & ~new.found)[hard].sum()} <= set(gain)


@both
def test_latest_exam_after_the_position_check(lang):
    summary = load_json("final6")["surumler"]
    rows = table(lang, EXAMS["final6"][0], 1)
    for cells, key in zip(rows, ("blends_on_neighbours", "blends_unresolved", "hard_planets"), strict=True):
        close(cells[1:], [[v["chain_percent"][key]] for v in summary.values()])
    questions = pd.read_csv(ROOT / "results/light_final6.csv")
    hard = questions[questions.kind.isin(HARD)]
    close(rows[2][1:], [[100 * hard[f"chain_{name.split()[0]}"].mean()] for name in summary])
    assert rows[2][0] == [len(hard)]


def test_network_rule_gives_the_published_exam():
    """Ağın kabul ettiği adaylar evaluate.py'den geçince README'deki oranlar çıkmalı. İkinci bir %1 eşiği %30,9 yerine %29,2 veriyordu."""
    rows = pd.read_csv(ROOT / "results/light_final6.csv")
    score = rows.score.where(rows.found_af496e0 > 0, -np.inf)
    kind = rows.kind.replace(dict(injected="", near="", injected_hard="injected", near_hard="near"))
    summary = summarize(rows.assign(kind=kind, score=score, match_score=score, alias_score=-np.inf, seconds=0.0), rounds=100, fixed=True)
    assert summary["recall"] == 741 / 2400 and summary["recall_near"] == [1387 / 2400, 2400]
    assert summary["false_alarms"] == [68, 4800]
    assert summary["grazing_accepted"] == [85, 1200] and summary["short_accepted"] == [18, 1200]


@both
def test_first_exam(lang):
    rows, saved = pd.read_csv(ROOT / "results/light_test.csv"), load_json("test")
    summary = summarize(rows)
    for key, value in summary.items():
        value, other = (np.hstack(list(x.values()) if isinstance(x, dict) else [x]) for x in (value, saved[key]))
        assert value == pytest.approx(other), key
    counts = [summary[key] for key in ("real_planets_found", "decoys_accepted", "grazing_accepted", "short_accepted")]
    share, planets, decoys, binaries, memory = [row[1] for row in table(lang, dict(en="First exam", tr="İlk sınav"))]
    close([share], [100 * np.array([summary["recall"], *summary["recall_95"]])], 0.5)
    close([planets, decoys, binaries], counts)
    close([memory], [[saved["peak_mb"]]], 0.5)

    score = np.where(rows.kind.isin(["injected", "planet"]), rows.match_score, rows.score)
    fixed = pd.Series(score > 11).groupby(rows.kind).sum()  # sürümün sabit eşiği 11,0
    assert [fixed[kind] for kind in ("planet", "decoy", "grazing", "short")] == [count for count, _ in counts]
    stars, _, threshold, eleven, recall = paragraph(lang, en="### First exam\n\n", tr="### İlk sınav\n\n")
    assert (stars, eleven) == (rows.tic.nunique(), 11) and threshold == pytest.approx(summary["threshold"], abs=0.005)
    assert recall == pytest.approx(100 * fixed["injected"] / summary["injections"], abs=0.5)


@both
def test_second_exam(lang):
    rows = pd.read_csv(ROOT / "results/light_final.csv").assign(seconds=0.0)
    saved = load_json("final")
    recall = [100 * summarize(rows[rows.core == core], rounds=1)["recall"] for core in ("eski", "yeni")]
    assert recall == pytest.approx([100 * saved[core]["recall"] for core in ("eski", "yeni")])
    text = paragraph(lang, en="### Second exam\n\n", tr="### İkinci sınav\n\n")
    close([text[:3]], [[rows.tic.nunique(), *recall]])


@both
def test_real_signals(lang):
    rows = table(lang, dict(en="On real false positives", tr="Gerçek sahte sinyallerde"))
    for column, name in ((2, "real"), (3, "real_centroid")):
        found = pd.read_csv(ROOT / f"results/{name}.csv").query("score > 8.5")
        groups = [found[(found.cool == cool) & (found.kind == kind)] for cool in (True, False) for kind in ("false", "planet")]
        rejected = [[(part.accepted == False).sum(), len(part)] for part in groups]  # noqa: E712
        close([row[column] for row in rows], rejected)
    close([row[4] for row in rows], [exact_interval(*pair) for pair in rejected], 0.5)
    signals = pd.read_csv(ROOT / "results/real.csv").query("cool and kind == 'false'")
    text = paragraph(lang, en="**There are few false positives around cool stars.**", tr="**Soğuk yıldızda sahte sayısı az.**")
    assert {len(signals), signals.found.isna().sum(), rejected[0][1]} <= set(text)


@both
def test_scan_counts(lang):
    """Karar sütunlarına değil ağın sınırlarına bakar: geçen, bilinen gezegen, bilinen aday, listelerde olmayan."""
    main, new = (load_tables(folder)[0].scan.sum() for folder in (DATA, DATA / "new"))
    first, second = section(lang, en="Results", tr="Sonuç"), section(lang, en="Second scan", tr="İkinci tarama")
    assert numbers(first, lang)[:2] == [main + new, main] and new in numbers(second, lang)

    found = pd.read_csv(ROOT / "results/vetted.csv")
    passed = found[accepted(found.assign(elsewhere=0.0), found.siblings)]
    unlisted = paragraph(lang, en="**No new planet has been proven.**", tr="**Yeni bir gezegen kanıtlanmadı.**")
    assert numbers(first.split("\n- ")[1], lang)[:3] == [len(passed), (passed.known_kind == "planet").sum(), (passed.known_kind == "candidate").sum()]
    assert unlisted[0] == passed.known.isna().sum()
    assert numbers(second.split("\n- ")[1], lang)[0] == accepted(pd.read_csv(ROOT / "results/new_candidates.csv")).sum()


@both
def test_sizes_of_the_data(lang):
    counts = [len(pd.read_csv(DATA / name)) for name in ("files.csv", "new/files.csv", "real/files.csv", "shared.csv")]
    with np.load(DATA / "shapes.npz") as shapes:
        counts.append((shapes["part"] == "a").sum())  # eğitimde kullanılan gerçek tutulma biçimleri
    assert set(counts) <= set(numbers(TEXT[lang], lang))


def test_turkish_split_table():
    """Bölümlerin yıldız sayıları. İngilizce README'de bu tablo yok."""
    stars, _ = load_tables()
    names = re.findall(r"`(\w+)`", re.search(r"^\| Grup \|.*", TEXT["tr"], flags=re.M)[0])
    rows = dict(re.findall(r"^\| `(quiet|planet|decoy)` \|(.*?)\| [A-ZİĞ]", TEXT["tr"], flags=re.M))
    assert set(rows) == {"quiet", "planet", "decoy"} and set(names) == set(stars.split) - {""}
    for group, row in rows.items():
        assert numbers(row, "tr") == [((stars.group == group) & (stars.split == name)).sum() for name in names]
