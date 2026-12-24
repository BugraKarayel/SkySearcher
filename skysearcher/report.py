"""Yöntemleri aynı örneklerde yan yana koyar.

    python -m skysearcher.report results/bls_dev.csv results/tls_events_dev.csv

Yalnızca bütün dosyalarda bulunan örnekler sayılır. Her yöntem kendi eşiğini kendi
gezegensiz eğrilerinden alır. İlk dosya referanstır, farklar ona göre verilir.
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from .evaluate import threshold

KEY = ["kepid", "kind", "index"]


def common_cases(tables):
    shared = set.intersection(*(set(map(tuple, t[KEY].values)) for t in tables))
    return [t[[tuple(row) in shared for row in t[KEY].values]].reset_index(drop=True) for t in tables]


def hits(table, rate, stars=None):
    """Bulunan yapay gezegenler. `stars` verilirse o yıldızlar (tekrarlı olabilir) kullanılır."""
    empty = table[table.kind == "empty"].groupby("kepid").score.apply(np.array)
    injected = table[table.kind == "injected"].groupby("kepid").match_score.apply(np.array)
    stars = injected.index if stars is None else stars
    cut = threshold(np.concatenate(empty[stars].values), rate)
    return np.concatenate(injected[stars].values) > cut


def compare_methods(tables, names, rates=(0.01, 0.05), rounds=1000):
    tables = common_cases(tables)
    stars = tables[0][tables[0].kind == "injected"].kepid.unique()
    rows = []
    for table, name in zip(tables, names):
        row = {"yöntem": name, "saniye": table.drop_duplicates(KEY).seconds.median()}
        for rate in rates:
            rng = np.random.default_rng(0)  # her yöntemde aynı yıldızlar çekilsin
            picks = [rng.choice(stars, len(stars)) for _ in range(rounds)]
            own = np.array([hits(table, rate, pick).mean() for pick in picks])
            base = np.array([hits(tables[0], rate, pick).mean() for pick in picks])
            label = f"%{100 * rate:g} yanlış alarmda"
            low, high = np.percentile(own, [2.5, 97.5])
            row[label] = f"%{100 * hits(table, rate).mean():.0f} (%{100 * low:.0f}-{100 * high:.0f})"
            if table is not tables[0]:
                low, high = np.percentile(own - base, [2.5, 97.5])
                row[f"fark, {label}"] = f"{100 * low:+.0f} ile {100 * high:+.0f} puan arası"
        injected = table[table.kind == "injected"]
        row["eşiksiz en iyi aday doğru"] = f"%{100 * np.isfinite(injected.match_score).mean():.0f}"
        cut = threshold(table[table.kind == "empty"].score, rates[0])
        for kind, column, label in (("planet", "match_score", "gerçek gezegen"), ("decoy", "score", "yutulan sahte")):
            part = table[table.kind == kind]
            row[label] = f"{(part[column] > cut).sum()}/{len(part)}"
        rows.append(row)
    counts = tables[0].drop_duplicates(KEY).kind.value_counts().to_dict()
    return pd.DataFrame(rows).set_index("yöntem").T.fillna(""), counts


def main():
    parser = argparse.ArgumentParser(description="Sonuç dosyalarını aynı örneklerde karşılaştırır.")
    parser.add_argument("files", nargs="+")
    files = parser.parse_args().files
    table, counts = compare_methods([pd.read_csv(f) for f in files], [Path(f).stem for f in files])
    print("Ortak örnekler:", counts)
    print(table.to_string())


if __name__ == "__main__":
    main()
