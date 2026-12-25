"""İncelemenin sonucunu paylaşılacak tablolara çevirir: python -m skysearcher.publish

survey/candidates.csv : eşiği geçen bütün sinyaller, katalogdaki karşılıkları ve kararları
survey/stars.csv      : taranan her yıldız için veri miktarı, gürültü ve en yüksek puan
survey/summary.json   : rapordaki sayılar
"""
import json

import numpy as np
import pandas as pd

from .catalog import HABITABLE
from .figures import OUT
from .scan import SCORE_LIMIT
from .survey import RESULTS, SCRAMBLES, read_rows, survey_stars

FOLDER = OUT.parent
STANDS_OUT = 2.0  # bütün taramada, bu puanı gürültüden geçmesi beklenen sinyal sayısı en çok bu kadar olmalı
COLUMNS = [
    "kepid", "decision", "score", "period", "t0", "duration", "snr", "radius", "insolation", "duration_ratio", "depth_ppm",
    "transits", "strongest_share", "snr_without_best", "odd_even", "near_gap", "relation", "catalog", "catalog_name",
    "other_star", "neighbours", "pixel_east", "pixel_north", "pixel_offset", "pixel_target_worse_by", "pixel_pixel_snr",
    "pixel_target_snr", "false_alarm", "scrambles", "noise_above", "reasons",
]


def noise_above(score, *tables):
    """Bütün taramada, yalnızca gürültüden bu puanı geçmesi beklenen sinyal sayısı.

    İki tahminin ortalaması: ters çevrilmiş eğriler ve karıştırılmış eğriler (kopya başına).
    """
    return float(np.mean([(values > score).sum() / copies for values, copies in tables]))


def decide(row):
    if row["catalog"] in ("CONFIRMED", "CANDIDATE", "FALSE POSITIVE"):
        return {"CONFIRMED": "bilinen gezegen", "CANDIDATE": "bilinen aday", "FALSE POSITIVE": "bilinen sahte"}[row["catalog"]]
    if isinstance(row["reasons"], str) and row["reasons"]:
        return "elendi"
    return "öne çıkan sinyal" if row["noise_above"] <= STANDS_OUT else "zayıf sinyal"


def main():
    stars, rows = survey_stars(), read_rows(RESULTS / "survey.jsonl")
    found, inverted, scrambled = (pd.read_csv(RESULTS / f"candidates_{k}.csv") for k in ("found", "inverted", "scrambled"))
    new = pd.read_csv(RESULTS / "candidates_new.csv")
    key = ["kepid", "period"]
    seen = new.set_index(key).index
    table = pd.concat([found[~found.set_index(key).index.isin(seen)], new], ignore_index=True)
    noise = (inverted[inverted.reasons.isna()].score.to_numpy(), 1), (scrambled.score.to_numpy(), SCRAMBLES)
    table["noise_above"] = [noise_above(s, *noise) for s in table.score]
    table["decision"] = [decide(row) for row in table.to_dict("records")]
    table = table.reindex(columns=COLUMNS).sort_values("score", ascending=False)
    FOLDER.mkdir(exist_ok=True)
    table.to_csv(FOLDER / "candidates.csv", index=False, float_format="%.6g")
    table[table.decision == "öne çıkan sinyal"].to_csv(RESULTS / "candidates_kept.csv", index=False)

    best = [dict(kepid=r["kepid"], searchable=r["searchable"], points=r.get("points"), span_days=r.get("span"),
                 noise_ppm=r.get("noise"), best_score=max((c["score"] for c in r.get("found", [])), default=None),
                 error=r.get("error")) for r in rows]
    stars = stars[["kepid", "teff", "radius", "mass", "kepmag", "quarters", "period_min", "period_max"]]
    stars.merge(pd.DataFrame(best), on="kepid", how="left").to_csv(FOLDER / "stars.csv", index=False, float_format="%.6g")

    searched = [r for r in rows if r["searchable"]]
    injected = pd.DataFrame([r["injected"] for r in searched if r.get("injected")])
    hit = injected.score > SCORE_LIMIT
    summary = {
        "stars": len(stars), "downloaded": len(rows), "searched": len(searched), "signals": len(table),
        "stars_with_signal": int(table.kepid.nunique()), "decisions": table.decision.value_counts().to_dict(),
        "rejected_because": table[table.decision == "elendi"].reasons.value_counts().to_dict(),
        "above": {str(cut): {"uncatalogued": int((gather_new(table).score > cut).sum()),
                             "kept": int((table[table.decision.isin(["öne çıkan sinyal", "zayıf sinyal"])].score > cut).sum()),
                             "inverted": int((noise[0][0] > cut).sum()),
                             "scrambled": float((noise[1][0] > cut).sum() / SCRAMBLES)}
                  for cut in (SCORE_LIMIT, 9.6, 10, 10.5, 11, 11.5, 12)},
        "injected": len(injected), "injected_found": float(hit.mean()),
        "injected_found_by_snr": {f"{a}-{b}": [float(hit[here].mean()), int(here.sum())] for a, b in
                                  ((0, 5), (5, 7), (7, 10), (10, 15), (15, 10000))
                                  if (here := injected.snr.between(a, b, inclusive="left")).any()},
        "injected_found_earth_size_habitable": float(hit[injected.radius.between(0.8, 1.25)
                                                         & injected.insolation.between(*HABITABLE)].mean()),
        "radius_ratio_median": float((injected.found_radius / injected.radius)[hit].median()),
    }
    (FOLDER / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


def gather_new(table):
    """Katalogda hiç karşılığı olmayan sinyaller, elenenler dahil."""
    return table[table.catalog.isna()]


if __name__ == "__main__":
    main()
