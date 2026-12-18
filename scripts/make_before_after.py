"""Draw docs/screenshots/before_after.png.

Left: 10 raw quote rows as they arrive (mixed units, spellings, commas).
Right: the same quotes in mart_quote_vs_benchmark (real EUR/MW, gap, flag).
"""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW_CSV = ROOT / "data" / "synthetic" / "procurement_quotes.csv"
MART_CSV = ROOT / "bi" / "data" / "mart_quote_vs_benchmark.csv"
SAMPLE_CSV = ROOT / "data" / "sample" / "quotes_sample.csv"
OUT_PNG = ROOT / "docs" / "screenshots" / "before_after.png"

NEUTRAL = "#5B6770"
ACCENT = "#D55E00"  # colour-blind safe orange, used only for flagged rows


def pick_rows(raw, mart):
    """Pick 10 rows that show the mess: every unit, German commas, flagged ones."""
    flagged = mart.loc[mart["is_flagged"], "quote_id"].head(3).tolist()
    commas = raw.loc[raw["price_total"].str.contains(","), "quote_id"].head(3).tolist()
    picked = list(dict.fromkeys(flagged + commas))
    for unit in ["EUR/kW", "EUR/MW", "kEUR"]:
        picked += raw.loc[raw["price_unit"] == unit, "quote_id"].head(2).tolist()
    picked = list(dict.fromkeys(picked))[:10]
    return sorted(picked)


def draw_table(ax, frame, title, highlight=None):
    ax.axis("off")
    ax.set_title(title, loc="left", fontsize=13, fontweight="bold", color="#222222")
    table = ax.table(cellText=frame.values, colLabels=frame.columns, loc="upper left",
                     cellLoc="left", colLoc="left")
    table.auto_set_font_size(False)
    table.set_fontsize(9)
    table.scale(1, 1.45)
    for (r, _), cell in table.get_celld().items():
        cell.set_edgecolor("#DDDDDD")
        if r == 0:
            cell.set_text_props(fontweight="bold", color="white")
            cell.set_facecolor(NEUTRAL)
        elif highlight is not None and highlight[r - 1]:
            cell.set_text_props(color=ACCENT, fontweight="bold")
    table.auto_set_column_width(list(range(len(frame.columns))))


def main():
    raw = pd.read_csv(RAW_CSV, dtype=str, keep_default_na=False)
    mart = pd.read_csv(MART_CSV)
    ids = pick_rows(raw, mart)

    before = raw[raw["quote_id"].isin(ids)].drop_duplicates("quote_id")
    before = before[["quote_id", "technology", "quote_date", "capacity_mw", "price_unit", "price_total"]]
    SAMPLE_CSV.parent.mkdir(parents=True, exist_ok=True)
    raw[raw["quote_id"].isin(ids)].drop_duplicates("quote_id").to_csv(SAMPLE_CSV, index=False)

    after = mart.set_index("quote_id").loc[ids].reset_index()
    flags = after["is_flagged"].tolist()
    after = pd.DataFrame({
        "quote_id": after["quote_id"],
        "technology": after["technology"],
        "year": after["quote_year"],
        "EUR/MW (real 2024)": after["quote_eur_per_mw_real"].map(lambda v: f"{v:,.0f}"),
        "benchmark EUR/MW": after["benchmark_median_eur_per_mw"].map(lambda v: f"{v:,.0f}"),
        "gap %": after["gap_pct"].map(lambda v: f"{v:+.1f}"),
        "flag": ["overpriced" if f else "ok" for f in flags],
        "main driver": [b if f else "" for b, f in zip(after["biggest_block_above_benchmark"], flags)],
    })

    fig, (left, right) = plt.subplots(1, 2, figsize=(19, 3.6), gridspec_kw={"width_ratios": [1, 1.45]})
    draw_table(left, before, "Before: raw quote sheet")
    draw_table(right, after, "After: mart_quote_vs_benchmark", highlight=flags)
    fig.text(0.01, 0.02, "Synthetic quotes from a seeded script. Benchmark: IRENA 2024 + NREL ATB 2024, "
             "indexed to 2024 EUR with the Eurostat German producer price index.",
             fontsize=8.5, color=NEUTRAL)
    OUT_PNG.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_PNG, dpi=150, bbox_inches="tight")
    print(f"Wrote {OUT_PNG}")


if __name__ == "__main__":
    main()
