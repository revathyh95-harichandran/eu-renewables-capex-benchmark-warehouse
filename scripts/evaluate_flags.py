"""Score the overpriced flag against the planted truth.

Reads the exported quote mart (bi/data/mart_quote_vs_benchmark.csv) and,
for several gap thresholds, counts how many planted overpriced quotes the
flag catches (recall) and how many flagged quotes are really planted
(precision). Writes the table to docs/evaluation.md.

Usage:
  python scripts/evaluate_flags.py
"""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
MART_CSV = ROOT / "bi" / "data" / "mart_quote_vs_benchmark.csv"
OUT_MD = ROOT / "docs" / "evaluation.md"
THRESHOLDS = [10, 15, 20, 25]


def score(gap_pct, truth, threshold):
    """Return precision, recall and the confusion counts for one threshold."""
    flagged = gap_pct > threshold
    tp = int((flagged & truth).sum())
    fp = int((flagged & ~truth).sum())
    fn = int((~flagged & truth).sum())
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"threshold_pct": threshold, "flagged": tp + fp, "true_pos": tp, "false_pos": fp,
            "false_neg": fn, "precision": precision, "recall": recall, "f1": f1}


def evaluate(quotes, thresholds=THRESHOLDS):
    """Score every threshold; return a DataFrame, one row per threshold."""
    truth = quotes["is_planted_overprice"].astype(bool)
    return pd.DataFrame([score(quotes["gap_pct"], truth, t) for t in thresholds])


def pick_threshold(results):
    """Best F1 (balance of precision and recall); a tie goes to the lower threshold."""
    best = results.sort_values(["f1", "threshold_pct"], ascending=[False, True]).iloc[0]
    return int(best["threshold_pct"])


def write_report(quotes, results, chosen):
    lines = [
        "# Flag evaluation",
        "",
        f"Quotes checked: {len(quotes)} (after removing duplicates). "
        f"Planted overpriced: {int(quotes['is_planted_overprice'].sum())}.",
        "",
        "A quote is flagged when its real EUR/MW sits more than the threshold above the "
        "benchmark median (same technology, nearest year).",
        "",
        "| Threshold | Flagged | True pos. | False pos. | Missed | Precision | Recall | F1 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in results.itertuples():
        lines.append(f"| {r.threshold_pct} % | {r.flagged} | {r.true_pos} | {r.false_pos} | "
                     f"{r.false_neg} | {r.precision:.2f} | {r.recall:.2f} | {r.f1:.2f} |")
    row = results[results.threshold_pct == chosen].iloc[0]
    lines += [
        "",
        f"**Chosen threshold: {chosen} %.** It has the best balance of precision and recall "
        f"(F1 {row.f1:.2f}): it catches {int(row.true_pos)} of {int(row.true_pos + row.false_neg)} "
        f"planted quotes with {int(row.false_pos)} false alarm(s).",
        "",
        "Caveat: planted quotes were built 15-40 % above the benchmark, so a 15 % threshold "
        "is expected to fit them well. On real quotes the threshold should be re-checked "
        "against quotes that procurement has already reviewed.",
        "",
        "Numbers come from `python scripts/evaluate_flags.py` on the seeded quote sheet (seed 42).",
        "",
    ]
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")


def main():
    quotes = pd.read_csv(MART_CSV)
    results = evaluate(quotes)
    chosen = pick_threshold(results)
    write_report(quotes, results, chosen)
    print(results.round(2).to_string(index=False))
    print(f"Chosen threshold: {chosen} %")


if __name__ == "__main__":
    main()
