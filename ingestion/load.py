"""Load the public cost sources and the synthetic quotes into DuckDB with dlt.

Sources (all files sit in data/raw/, nothing is downloaded here):
  - IRENA Renewable Power Generation Costs in 2024 (PDF)
  - NREL Annual Technology Baseline 2024 v3 (CSV)
  - Eurostat producer price index, Germany, capital goods (CSV)
  - Eurostat USD/EUR annual average exchange rate (CSV)
  - Synthetic procurement quotes from scripts/generate_quotes.py (CSV)

Every table is loaded with write_disposition="replace", so running the
script twice gives the same tables (no duplicate rows from re-runs).

Usage:
  python ingestion/load.py --run-date 2026-12-18            # market data
  python ingestion/load.py --run-date 2026-12-18 --quotes   # quotes only
"""

import argparse
import re
from datetime import date
from pathlib import Path

import dlt
import pandas as pd
import pdfplumber

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
WAREHOUSE = ROOT / "data" / "warehouse.duckdb"

IRENA_PDF = RAW / "irena_renewable_power_generation_costs_2024.pdf"
ATB_CSV = RAW / "ATBe_2024_v3.csv"
PPI_CSV = RAW / "eurostat_ppi_germany.csv"
FX_CSV = RAW / "eurostat_usd_eur_rates.csv"
QUOTES_CSV = ROOT / "data" / "synthetic" / "procurement_quotes.csv"

# Battery costs in IRENA are per kWh of storage. We compare per kW of power,
# so we assume a 4-hour system (1 MW of power holds 4 MWh of energy).
BESS_HOURS = 4


# ---------------------------------------------------------------------------
# IRENA: read chart labels and table rows from the PDF.
# ---------------------------------------------------------------------------

def _whole(pattern, text):
    """True when the whole text matches the pattern."""
    return re.match(f"(?:{pattern})\\Z", text) is not None


def _chart_labels_by_year(page):
    """Return {year: value} for a line chart whose data labels sit above years.

    The PDF text comes out in top-to-bottom order, not year order. To be
    safe we match each number label to the year label with the closest
    horizontal position (x coordinate) on the page.
    """
    words = sorted(page.extract_words(), key=lambda w: (round(w["top"]), w["x0"]))

    # Find the row of year labels (2010 ... 2024) on the x axis.
    years = [w for w in words if _whole(r"20(1\d|2[0-4])", w["text"])]
    tops = [round(w["top"]) for w in years]
    axis_top = max(set(tops), key=tops.count)
    year_x = {
        int(w["text"]): (w["x0"] + w["x1"]) / 2
        for w in years
        if abs(w["top"] - axis_top) < 3
    }

    # Collect number labels such as "1 041" (two tokens) or "691" (one token).
    labels = []
    i = 0
    while i < len(words):
        w = words[i]
        nxt = words[i + 1] if i + 1 < len(words) else None
        is_split_number = (
            nxt is not None
            and _whole(r"\d{1,2}", w["text"])
            and _whole(r"\d{3}", nxt["text"])
            and abs(nxt["top"] - w["top"]) < 2
            and nxt["x0"] - w["x1"] < 6
        )
        if is_split_number:
            labels.append((int(w["text"] + nxt["text"]), (w["x0"] + nxt["x1"]) / 2, w["top"]))
            i += 2
            continue
        if _whole(r"\d{3}", w["text"]):
            labels.append((int(w["text"]), (w["x0"] + w["x1"]) / 2, w["top"]))
        i += 1

    # Keep only labels that sit right above a year (axis ticks sit far left).
    result = {}
    for value, x, top in labels:
        if top >= axis_top:
            continue
        year = min(year_x, key=lambda y: abs(year_x[y] - x))
        if abs(year_x[year] - x) < 3:
            result[year] = value
    return result


def _table_row(text, row_name):
    """Return the numbers of one table row, e.g. 'Europe 2 080 2 859 ...'."""
    for line in text.splitlines():
        if line.startswith(row_name + " "):
            return [int(n.replace(" ", "")) for n in re.findall(r"\d{1,2} \d{3}|\d{3,4}", line)]
    raise ValueError(f"Row {row_name!r} not found")


def read_irena(pdf_path):
    """Extract IRENA total installed costs (2024 USD per kW) as rows."""
    rows = []
    with pdfplumber.open(pdf_path) as pdf:
        # Figure 2.5 (page 69): onshore wind global weighted average by year.
        # Figure 3.2 (page 92): utility-scale solar PV global weighted average.
        charts = {"onshore wind": 69, "solar pv": 92}
        for tech, page_no in charts.items():
            for year, value in _chart_labels_by_year(pdf.pages[page_no - 1]).items():
                rows.append({"technology_raw": tech, "region": "Global", "cost_year": year,
                             "value_usd_per_kw": value, "price_year": 2024, "source_page": page_no})

        # Tables 2.1 (page 71) and 3.1 (page 95): Europe weighted average 2024.
        # Row layout: 5th pct, weighted avg, 95th pct (first year), then the same for 2024.
        for tech, page_no in {"onshore wind": 71, "solar pv": 95}.items():
            europe = _table_row(pdf.pages[page_no - 1].extract_text(), "Europe")
            rows.append({"technology_raw": tech, "region": "Europe", "cost_year": 2024,
                         "value_usd_per_kw": europe[4], "price_year": 2024, "source_page": page_no})

        # Page 181: global total installed battery project cost in 2024 (USD/kWh).
        text = pdf.pages[180].extract_text()
        match = re.search(r"to USD (\d{1,2} \d{3}|\d{2,3})/kWh", text)
        usd_per_kwh = int(match.group(1).replace(" ", ""))
        rows.append({"technology_raw": "battery storage", "region": "Global", "cost_year": 2024,
                     "value_usd_per_kw": usd_per_kwh * BESS_HOURS, "price_year": 2024,
                     "source_page": 181})
    return rows


# ---------------------------------------------------------------------------
# NREL ATB: keep only the CAPEX rows we need (the full file is ~100 MB).
# ---------------------------------------------------------------------------

def read_atb(csv_path):
    """Return ATB CAPEX rows (USD per kW, 2022 dollars) for the three technologies."""
    columns = ["core_metric_parameter", "core_metric_case", "scenario", "technology",
               "techdetail", "core_metric_variable", "value"]
    df = pd.read_csv(csv_path, usecols=columns, low_memory=False, encoding="utf-8")

    keep = (
        (df["core_metric_parameter"] == "CAPEX")
        & (df["core_metric_case"] == "Market")
        & (df["scenario"] == "Moderate")
        & (df["core_metric_variable"].between(2019, 2024))
        & (
            df["technology"].isin(["UtilityPV", "LandbasedWind"])
            | ((df["technology"] == "Utility-Scale Battery Storage")
               & (df["techdetail"] == "4Hr Battery Storage"))
        )
    )
    df = df[keep]

    # The same CAPEX repeats for each finance case; keep one row per detail.
    df = (df.groupby(["technology", "techdetail", "core_metric_variable"], as_index=False)["value"]
            .first())
    df = df.rename(columns={"technology": "technology_raw", "core_metric_variable": "cost_year",
                            "value": "value_usd_per_kw"})
    df["price_year"] = 2022
    return df.to_dict(orient="records")


# ---------------------------------------------------------------------------
# Eurostat: price index and exchange rate (simple annual series).
# ---------------------------------------------------------------------------

def read_eurostat(csv_path, value_name):
    """Return [{year, value_name}] from a Eurostat SDMX-CSV download."""
    df = pd.read_csv(csv_path, encoding="utf-8")
    df = df[["TIME_PERIOD", "OBS_VALUE"]].dropna()
    df.columns = ["year", value_name]
    return df.to_dict(orient="records")


def read_quotes(csv_path):
    """Return the raw quote sheet as text, exactly as it was written."""
    df = pd.read_csv(csv_path, dtype=str, encoding="utf-8", keep_default_na=False)
    return df.to_dict(orient="records")


# ---------------------------------------------------------------------------
# dlt pipeline
# ---------------------------------------------------------------------------

def add_run_date(rows, run_date):
    """Stamp each row with the run date so we know which load it came from."""
    for row in rows:
        row["run_date"] = run_date
    return rows


def run(run_date, quotes_only=False, warehouse=WAREHOUSE, quotes_csv=QUOTES_CSV,
        pipeline_name="capex_benchmark"):
    pipeline = dlt.pipeline(
        pipeline_name=pipeline_name,
        destination=dlt.destinations.duckdb(str(warehouse)),
        dataset_name="raw",
    )

    if quotes_only:
        resources = [dlt.resource(add_run_date(read_quotes(quotes_csv), run_date),
                                  name="quotes", write_disposition="replace",
                                  columns={c: {"data_type": "text"} for c in
                                           pd.read_csv(quotes_csv, nrows=0).columns})]
    else:
        resources = [
            dlt.resource(add_run_date(read_irena(IRENA_PDF), run_date),
                         name="irena_costs", write_disposition="replace"),
            dlt.resource(add_run_date(read_atb(ATB_CSV), run_date),
                         name="atb_capex", write_disposition="replace"),
            dlt.resource(add_run_date(read_eurostat(PPI_CSV, "ppi_index"), run_date),
                         name="price_index", write_disposition="replace"),
            dlt.resource(add_run_date(read_eurostat(FX_CSV, "usd_per_eur"), run_date),
                         name="fx_rates", write_disposition="replace"),
        ]

    info = pipeline.run(resources)
    print(info)
    return info


def main():
    parser = argparse.ArgumentParser(description="Load cost sources into DuckDB.")
    parser.add_argument("--run-date", default=date.today().isoformat(),
                        help="Load date in YYYY-MM-DD format.")
    parser.add_argument("--quotes", action="store_true", help="Load only the quote sheet.")
    args = parser.parse_args()
    date.fromisoformat(args.run_date)  # fail early on a bad date
    run(args.run_date, quotes_only=args.quotes)


if __name__ == "__main__":
    main()
