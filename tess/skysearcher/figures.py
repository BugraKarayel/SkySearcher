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


def versions():
    """Son sınavda önceki (yayındaki) ve bu sürümün sonuçları."""
    results = list(json.loads((RESULTS / "light_final6.json").read_text(encoding="utf-8"))["surumler"].values())
    return results[0], results[-1]


def recall_by_strength():
    """Son sınavda bulunan yapay gezegen oranı, sinyalin gücüne göre: önceki ve bu sürüm, iki ayrı bölgede."""
    regions = (("recall_by_snr", "Yaşanabilir bölge"), ("recall_near_by_snr", "Hemen içi: Dünya'nın 1,5-6 katı ışık"))
    fig, axes = plt.subplots(1, 2, figsize=(12, 3.8), sharey=True)
    for ax, (key, title) in zip(axes, regions):
        for k, (version, label, color) in enumerate(zip(versions(), ("Önceki sürüm", "Bu sürüm"), (DOT, BLUE))):
            parts = {snr: part for snr, part in version[key].items() if part[1] >= 10}  # birkaç gezegenin oranı bir şey söylemez
            share, count = np.array(list(parts.values())).T
            place = np.arange(len(parts)) + (k - 0.5) * 0.4
            ax.bar(place, 100 * share, width=0.37, color=color, label=label)
            for x, value in zip(place, share):
                ax.text(x, 100 * value + 2, f"%{100 * value:.0f}", ha="center", fontsize=9.5)
        for i, n in enumerate(count):
            ax.text(i, -17, f"{n:.0f} gezegen", ha="center", color=MUTED, fontsize=9.5)
        names = [k.replace("12-1000", "12 üstü").replace("0-5", "5 altı") for k in parts]
        ax.set(ylim=(0, 112), yticks=(0, 50, 100), yticklabels=("%0", "%50", "%100"), xticks=range(len(names)), xticklabels=names)
        ax.set_title(title, pad=12)
        ax.set_xlabel("Sinyalin gürültüye oranı", labelpad=20)
        ax.tick_params(length=0)
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
    axes[0].legend(loc="upper left", framealpha=1, edgecolor="none", handlelength=1, handleheight=1)
    fig.tight_layout(w_pad=2)
    fig.savefig(OUT / "bulma_orani.png")


def accepted_binaries():
    """Son sınavda gezegen sanılan yapay çift yıldızlar, türüne göre: önceki ve bu sürüm."""
    kinds = (("blend_accepted", "Komşu\nçift yıldız"), ("shape_accepted", "Gerçek tutulma\nbiçimi"),
             ("grazing_accepted", "Sıyıran\nçift yıldız"), ("short_accepted", "Kısa periyotlu\nçift yıldız"))
    fig, ax = plt.subplots(figsize=(8, 3.8))
    for k, (version, label, color) in enumerate(zip(versions(), ("Önceki sürüm", "Bu sürüm"), (DOT, BLUE))):
        share = [100 * version[key][0] / version[key][1] for key, _ in kinds]
        place = np.arange(len(kinds)) + (k - 0.5) * 0.4
        ax.bar(place, share, width=0.37, color=color, label=label)
        for x, value in zip(place, share):
            ax.text(x, value + 1, f"%{value:.0f}" if value >= 10 else f"%{value:.1f}".replace(".", ","), ha="center", fontsize=9.5)
    ax.set(yticks=(), xticks=range(len(kinds)), xticklabels=[name for _, name in kinds])
    ax.set_title("Gezegen sanılan çift yıldızlar (az olan iyi)", pad=12)
    ax.spines["left"].set_visible(False)
    ax.tick_params(length=0, labelcolor=INK)
    ax.legend(loc="upper right", framealpha=1, edgecolor="none", handlelength=1, handleheight=1)
    fig.savefig(OUT / "cift_yildizlar.png")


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
    ax.set(xticks=(), title=f"İncelenen {count.sum()} sinyalin sonucu")
    ax.spines[["bottom", "left"]].set_visible(False)
    ax.tick_params(length=0, labelcolor=INK)
    fig.savefig(OUT / "inceleme.png")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    recall_by_strength()
    accepted_binaries()
    verdicts()
    folded_transits((
        (150428135, 37.42, "TOI-700 d, bilinen gezegen: 37,42 gün", BLUE),
        (189017508, 5.675, "TIC 189017508, listede olmayan sinyal: 5,67 gün", ORANGE),
        (437259912, 11.538, "TIC 437259912, listede olmayan sinyal: 11,54 gün", ORANGE),
        (153065527, 21.536, "TOI-406, listede olmayan sinyal: 21,54 gün", ORANGE),
    ))


if __name__ == "__main__":
    main()
