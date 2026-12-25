"""Rapordaki şekilleri çizer: results/sekiller/*.png.

    pip install matplotlib
    python -m skysearcher.figures
"""
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .cases import DATA, load_raw
from .lightcurve import clean

RESULTS = DATA.parent / "results"
OUT = RESULTS / "sekiller"
BLUE, ORANGE, INK, MUTED, GRID, DOT = "#257de0", "#f47230", "#191919", "#666666", "#e4e4e4", "#c9c9c9"
plt.rcParams |= {
    "font.size": 11, "text.color": INK, "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
    "axes.edgecolor": GRID, "axes.spines.top": False, "axes.spines.right": False, "savefig.dpi": 160,
    "axes.titlesize": 12, "axes.titlelocation": "left", "figure.facecolor": "white", "savefig.bbox": "tight",
}


def recall_by_strength():
    """Son sınavda bulunan yapay gezegen oranı, sinyalin gücüne göre: önceki ve bu sürüm yan yana."""
    versions = json.loads((RESULTS / "light_final2.json").read_text(encoding="utf-8"))["surumler"]
    both = (("eski arama, eski veri", "Önceki sürüm", DOT), ("yeni arama, yeni veri", "Bu sürüm", BLUE))
    fig, ax = plt.subplots(figsize=(7, 3.8))
    for k, (name, label, color) in enumerate(both):
        parts = versions[name]["recall_by_snr"]
        share, count = np.array(list(parts.values())).T
        place = np.arange(len(parts)) + (k - 0.5) * 0.4
        ax.bar(place, 100 * share, width=0.37, color=color, label=label)
        for x, value in zip(place, share):
            ax.text(x, 100 * value + 2, f"%{100 * value:.0f}", ha="center", fontsize=10, bbox=dict(fc="white", ec="none", pad=0.6), zorder=3)
    for i, n in enumerate(count):
        ax.text(i, -17, f"{n:.0f} gezegen", ha="center", color=MUTED, fontsize=9.5)
    names = [k.replace("12-1000", "12 üstü").replace("0-5", "5 altı") for k in parts]
    ax.set(ylim=(0, 112), yticks=(0, 50, 100), yticklabels=("%0", "%50", "%100"), xticks=range(len(names)), xticklabels=names)
    ax.set_title("Bulunan yapay gezegenlerin oranı", pad=26)
    ax.legend(loc="lower left", bbox_to_anchor=(-0.01, 0.99), ncols=2, frameon=False, handlelength=1, handleheight=1)
    ax.set_xlabel("Sinyalin gürültüye oranı", labelpad=20)
    ax.tick_params(length=0)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    fig.savefig(OUT / "bulma_orani.png")


def folded_transits(chosen):
    """Seçilen adayların bütün transitleri üst üste. Gri: tek ölçümler, renkli: kısa aralıkların ortalaması."""
    fig, axes = plt.subplots(2, 2, figsize=(9.5, 6.4))
    for ax, (tic, period, title, color) in zip(axes.flat, chosen):
        found = pd.read_csv(RESULTS / "candidates.csv")
        found = found[found.tic == tic]
        c = found.iloc[(found.period / period - 1).abs().argmin()]
        lc = clean(load_raw(tic))
        hours = 24 * ((lc.time - c.t0 + c.period / 2) % c.period - c.period / 2)
        near = np.abs(hours) < 5
        x, y, w = hours[near], 1e6 * (lc.flux[near] - 1), 1 / lc.error[near] ** 2
        edges = np.linspace(-5, 5, 21)  # yarım saatlik aralıklar
        at = np.digitize(x, edges) - 1
        total = np.bincount(at, w, 20)
        mean, error = np.bincount(at, w * y, 20) / total, 1e6 / np.sqrt(total)
        reach = max(3.2 * np.abs(mean).max(), 6 * error.max())
        ax.axvspan(-c.hours / 2, c.hours / 2, color="#f3f3f3", lw=0)
        ax.plot(x, y, ".", ms=2.5, color=DOT, rasterized=True)
        ax.errorbar((edges[1:] + edges[:-1]) / 2, mean, error, fmt="o", ms=6, color=color, lw=1.5, mec="white", mew=0.8)
        ax.set(xlim=(-5, 5), ylim=(-reach, reach), title=title)
        step = 1000 if reach < 3000 else 2000 if reach < 7000 else 4000
        ax.set_yticks([k * step for k in range(-9, 10) if abs(k * step) < reach])
        ax.set_yticklabels([f"{t / 10000:+.1f}".replace(".", ",") if t else "0" for t in ax.get_yticks()])
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        ax.tick_params(length=0)
    for ax in axes[1]:
        ax.set_xlabel("Transitin ortasından uzaklık (saat)")
    for ax in axes[:, 0]:
        ax.set_ylabel("Parlaklık değişimi (%)")
    fig.tight_layout(h_pad=2)
    fig.savefig(OUT / "transitler.png")


def verdicts():
    """Eşiği geçen adayların inceleme sonucu."""
    count = pd.read_csv(RESULTS / "vetted.csv").verdict.value_counts().sort_values()
    fig, ax = plt.subplots(figsize=(7, 0.36 * len(count) + 0.8))
    kept = count.index.isin(("bilinen gezegen", "bilinen aday", "zayıf yeni sinyal"))
    ax.barh(count.index, count, height=0.6, color=np.where(kept, BLUE, DOT))
    for i, n in enumerate(count):
        ax.text(n + 0.3, i, str(n), va="center")
    ax.set(xticks=(), title=f"Eşiği geçen {count.sum()} sinyalin inceleme sonucu")
    ax.spines[["bottom", "left"]].set_visible(False)
    ax.tick_params(length=0, labelcolor=INK)
    fig.savefig(OUT / "inceleme.png")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    recall_by_strength()
    verdicts()
    folded_transits((
        (150428135, 37.42, "TOI-700 d, bilinen gezegen: 37,42 gün", BLUE),
        (405763009, 65.46, "TOI-2433.01, bilinen aday: 65,46 gün", BLUE),
        (286201103, 7.22, "TIC 286201103, zayıf sinyal: 7,22 gün", ORANGE),
        (198207255, 8.99, "TIC 198207255, zayıf sinyal: 8,99 gün", ORANGE),
    ))


if __name__ == "__main__":
    main()
