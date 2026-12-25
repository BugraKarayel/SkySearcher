"""Büyük taramanın grafikleri: python -m skysearcher.figures

Çıktı survey/figures klasörüne iki dilde yazılır (tr, en).
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

from . import native
from .cases import load_raw
from .catalog import HABITABLE
from .pixels import REACH, source
from .scan import SCORE_LIMIT
from .survey import RESULTS, SCRAMBLES, read_rows
from .vet import events

OUT = Path(__file__).resolve().parent.parent / "survey" / "figures"
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, MUTED, GRID = "#191919", "#666666", "#e4e4e4"
RAMP = LinearSegmentedColormap.from_list("blue", ["#ffffff", "#cce3fd", "#84b9f3", "#257de0", "#0e3d7e"])

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "text.color": INK, "axes.labelcolor": MUTED,
    "xtick.color": MUTED, "ytick.color": MUTED, "axes.edgecolor": GRID, "axes.spines.top": False,
    "axes.spines.right": False, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8,
    "axes.axisbelow": True, "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "legend.frameon": False, "savefig.dpi": 160, "savefig.bbox": "tight",
})

TEXT = {
    "tr": {
        "alarm_title": "Katalogda olmayan sinyaller gürültüden ayrılıyor mu?",
        "alarm_x": "Puan eşiği", "alarm_y": "Eşiği geçen sinyal sayısı",
        "new": "Katalogda olmayan sinyaller", "scrambled": "Karıştırılmış eğriler (yalnızca gürültü)",
        "inverted": "Ters çevrilmiş eğriler (yalnızca gürültü)", "limit": "tarama eşiği",
        "sense_title": "Tarama bir gezegeni ne sıklıkta bulur?", "sense_x": "Yıldızdan aldığı ışık (Dünya = 1)",
        "sense_y": "Yarıçap (Dünya = 1)", "sense_c": "Bulunan yapay gezegen",
        "map_title": "Taramada bulunan bilinen gezegenler ve öne çıkan sinyaller", "known": "Bilinen gezegen veya aday",
        "kept": "Öne çıkan yeni sinyal", "zone": "yaşanabilir bölge",
        "fold_x": "Transit ortasına uzaklık (saat)", "fold_y": "Parlaklık farkı (ppm)", "points": "Ölçümler",
        "binned": "Yarım saatlik ortalama", "each_x": "Transit ortası (gün, BKJD)", "each_y": "Derinlik (ppm)",
        "mean": "ortalama", "pix_x": "Doğu (yay saniyesi)", "pix_y": "Kuzey (yay saniyesi)",
        "pix_c": "Işık kaybını açıklama gücü (ki-kare)", "star": "hedef yıldız", "fold": "Üst üste konmuş transitler",
        "each": "Her transit ayrı ayrı", "pix": "Kararan kaynağın yeri", "days": "gün", "score": "puan",
    },
    "en": {
        "alarm_title": "Do the uncatalogued signals stand out from noise?",
        "alarm_x": "Score threshold", "alarm_y": "Signals above the threshold",
        "new": "Uncatalogued signals", "scrambled": "Scrambled curves (noise only)",
        "inverted": "Inverted curves (noise only)", "limit": "search threshold",
        "sense_title": "How often does the search find a planet?", "sense_x": "Light received (Earth = 1)",
        "sense_y": "Radius (Earth = 1)", "sense_c": "Injected planets recovered",
        "map_title": "Known planets recovered by the search, and standout signals", "known": "Known planet or candidate",
        "kept": "Standout new signal", "zone": "habitable zone",
        "fold_x": "Time from mid-transit (hours)", "fold_y": "Brightness change (ppm)", "points": "Measurements",
        "binned": "Half-hour average", "each_x": "Mid-transit time (days, BKJD)", "each_y": "Depth (ppm)",
        "mean": "average", "pix_x": "East (arcsec)", "pix_y": "North (arcsec)",
        "pix_c": "How well the lost light is explained (chi-square)", "star": "target star", "fold": "Transits stacked",
        "each": "Each transit separately", "pix": "Dimming source", "days": "days", "score": "score",
    },
}


def save(figure, name, lang):
    OUT.mkdir(parents=True, exist_ok=True)
    figure.savefig(OUT / f"{name}.{lang}.png", facecolor="white")
    plt.close(figure)


def alarm(found, inverted, scrambled, lang):
    t = TEXT[lang]
    new = found[found.catalog.isna()].score.to_numpy()
    x = np.linspace(SCORE_LIMIT, 14, 200)
    figure, ax = plt.subplots(figsize=(8, 4.6))
    for values, scale, color, label in ((new, 1, BLUE, t["new"]), (inverted.score.to_numpy(), 1, ORANGE, t["inverted"]),
                                        (scrambled.score.to_numpy(), SCRAMBLES, AQUA, t["scrambled"])):
        count = np.array([(values > v).sum() / scale for v in x])
        ax.step(x, np.where(count > 0, count, np.nan), color=color, lw=2, label=label, where="post")
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:g}")
    ax.set(title=t["alarm_title"], xlabel=t["alarm_x"], ylabel=t["alarm_y"], xlim=(SCORE_LIMIT, 14))
    ax.legend()
    save(figure, "false_alarms", lang)


def sensitivity(rows, lang):
    t = TEXT[lang]
    injected = pd.DataFrame([row["injected"] for row in rows if row.get("injected")])
    hit = injected.score > SCORE_LIMIT
    radius, light = np.geomspace(0.7, 1.7, 6), np.geomspace(*HABITABLE, 6)
    total = np.histogram2d(injected.radius, injected.insolation, (radius, light))[0]
    share = np.histogram2d(injected.radius[hit], injected.insolation[hit], (radius, light))[0] / total
    figure, ax = plt.subplots(figsize=(7.4, 4.8))
    ax.grid(False)
    image = ax.imshow(100 * share, origin="lower", cmap=RAMP, vmin=0, vmax=100, aspect="auto")
    for i in range(5):
        for j in range(5):
            ax.text(j, i, f"%{100 * share[i, j]:.0f}" if lang == "tr" else f"{100 * share[i, j]:.0f}%", ha="center",
                    va="center", color="white" if share[i, j] > 0.45 else INK)
    ax.set_xticks(np.arange(6) - 0.5, [f"{v:.2f}" for v in light])
    ax.set_yticks(np.arange(6) - 0.5, [f"{v:.2f}" for v in radius])
    ax.invert_xaxis()  # soğuk taraf sağda, gökbilimdeki alışıldık yön
    ax.set(title=t["sense_title"], xlabel=t["sense_x"], ylabel=t["sense_y"])
    figure.colorbar(image, label=t["sense_c"] + " (%)").outline.set_visible(False)
    save(figure, "sensitivity", lang)


def planets(found, kept, lang):
    t = TEXT[lang]
    known = found[found.catalog.isin(["CONFIRMED", "CANDIDATE"])]
    figure, ax = plt.subplots(figsize=(8, 4.8))
    ax.axvspan(*HABITABLE, color=AQUA, alpha=0.10, lw=0)
    ax.text(np.sqrt(HABITABLE[0] * HABITABLE[1]), 0.08, t["zone"], ha="center", va="bottom", color=MUTED)
    ax.scatter(known.insolation, known.radius, s=60, color=BLUE, ec="white", lw=1.5, label=t["known"])
    if len(kept):
        ax.scatter(kept.insolation, kept.radius, s=90, marker="D", color=ORANGE, ec="white", lw=1.5, label=t["kept"])
        for row in kept.itertuples():
            ax.annotate(str(row.kepid), (row.insolation, row.radius), (7, 5), textcoords="offset points", fontsize=8)
    ax.set_xscale("log")
    ax.set_xticks([0.2, 0.5, 1, 2], ["0.2", "0.5", "1", "2"])
    ax.minorticks_off()
    ax.set(title=t["map_title"], xlabel=t["sense_x"], ylabel=t["sense_y"], xlim=(3, 0.13), ylim=(0, 4))
    ax.legend(loc="upper left")
    save(figure, "planets", lang)


def sheet(row, power, lang):
    """Tek bir adayın karnesi: katlanmış eğri, tek tek transitler ve kaynağın yeri."""
    t = TEXT[lang]
    lc = native.clean(load_raw(row["kepid"]))
    figure, (a, b, c) = plt.subplots(1, 3, figsize=(16, 4.2), width_ratios=(1.25, 1.15, 1), gridspec_kw={"wspace": 0.28})
    phase = 24 * ((lc.time - row["t0"] + row["period"] / 2) % row["period"] - row["period"] / 2)
    reach = max(6.0, 3 * 24 * row["duration"])
    near = np.abs(phase) < reach
    ppm = 1e6 * (lc.flux[near] - 1)
    a.plot(phase[near], ppm, ".", ms=3, color="#a8a8a8", label=t["points"])
    edges = np.arange(-reach, reach + 0.25, 0.5)
    place = np.digitize(phase[near], edges)
    rows = [(edges[i - 1] + 0.25, ppm[place == i].mean(), ppm[place == i].std() / np.sqrt((place == i).sum()))
            for i in range(1, len(edges)) if (place == i).sum() > 2]
    a.errorbar(*np.array(rows).T, fmt="o", ms=5, color=BLUE, lw=1.2, label=t["binned"])
    spread = np.percentile(np.abs(ppm), 90)
    a.set(title=t["fold"], xlabel=t["fold_x"], ylabel=t["fold_y"], ylim=(-1.6 * spread, 1.4 * spread))
    a.legend(loc="lower right", fontsize=8, markerscale=1.5)
    e = events(lc, row["period"], row["t0"], row["duration"])
    b.errorbar(e.time, 1e6 * e.depth, 1e6 * e.error, fmt="o", ms=5, color=BLUE, lw=1.2)
    b.axhline(0, color=GRID, lw=1.2)
    b.axhline(row["depth_ppm"], color=MUTED, lw=1.5, ls=(0, (6, 4)))
    b.text(e.time.max(), row["depth_ppm"], f" {t['mean']} {row['depth_ppm']:.0f}", va="bottom", ha="right", color=MUTED, fontsize=8)
    b.set(title=t["each"], xlabel=t["each_x"], ylabel=t["each_y"])
    c.grid(False)
    image = c.imshow(power, origin="lower", cmap=RAMP, extent=(-REACH - 0.5, REACH + 0.5) * 2)
    c.plot(0, 0, "+", ms=14, mew=2, color=ORANGE)
    c.annotate(t["star"], (0, 0), (8, 8), textcoords="offset points", fontsize=8)
    c.invert_xaxis()  # gökyüzü görüntüsünde doğu soldadır
    c.set(title=t["pix"], xlabel=t["pix_x"], ylabel=t["pix_y"])
    figure.colorbar(image, ax=c, label=t["pix_c"]).outline.set_visible(False)
    figure.suptitle(f"KIC {row['kepid']}   P = {row['period']:.2f} {t['days']}, {t['score']} {row['score']:.1f}",
                    x=0.125, ha="left", y=1.02, fontsize=13, fontweight="bold")
    save(figure, f"KIC{row['kepid']}", lang)


def main():
    rows = [row for row in read_rows(RESULTS / "survey.jsonl") if row["searchable"]]
    found, inverted, scrambled = (pd.read_csv(RESULTS / f"candidates_{k}.csv") for k in ("found", "inverted", "scrambled"))
    kept = pd.read_csv(RESULTS / "candidates_kept.csv")
    maps = {row["kepid"]: source(row["kepid"], row["period"], row["t0"], row["duration"])[1] for row in kept.to_dict("records")}
    for lang in TEXT:
        alarm(found, inverted, scrambled, lang)
        sensitivity(rows, lang)
        planets(found, kept, lang)
        for row in kept.to_dict("records"):
            sheet(row, maps[row["kepid"]], lang)


if __name__ == "__main__":
    main()
