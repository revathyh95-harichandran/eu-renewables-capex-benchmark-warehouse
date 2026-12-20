# EU Renewables CAPEX Benchmark Warehouse

[![tests](https://github.com/revathyh95-harichandran/eu-renewables-capex-benchmark-warehouse/actions/workflows/tests.yml/badge.svg)](https://github.com/revathyh95-harichandran/eu-renewables-capex-benchmark-warehouse/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/Python-3.11-3776AB) ![dlt](https://img.shields.io/badge/dlt-ingestion-5A45FF) ![DuckDB](https://img.shields.io/badge/DuckDB-local%20%E2%82%AC0-FFF000) ![dbt](https://img.shields.io/badge/dbt-staging%20%E2%86%92%20marts%20%2B%20tests-FF694B) ![Power BI](https://img.shields.io/badge/Power%20BI-Import%20mode-F2C811)

**A renewables developer gets contractor quotes in mixed units and money years. I built a check that
says in seconds which quotes are too high, and why. It caught 19 of 20 planted overpriced quotes with
zero false alarms.**

| Power BI: are our EPC quotes fair against the market? | Before → After: raw quote sheet vs. benchmark mart |
|---|---|
| ![Power BI dashboard](docs/screenshots/dashboard.png) | ![Before and after](docs/screenshots/before_after.png) |

| | Before (raw quote sheet) | After (this warehouse) |
|---|---|---|
| Price units | EUR/kW, EUR/MW, kEUR totals, German decimal commas | One unit: **real 2024 EUR per MW** |
| Technology names | 19 spellings ("Photovoltaik", "Wind onshore", "Batteriespeicher") | **3** technologies |
| "Is this quote fair?" | Gut feeling | Gap vs. market median, flagged above **15 %** |
| Overpriced quotes found | Not tracked | **19 of 20** planted quotes, **0** false alarms (precision 1.00, recall 0.95) |
| Why a quote is high | Not visible | Cost block behind the gap: modules / turbines **+9.9** points on flagged quotes |
| Inflation | Mixed into the price change | Split out: German capital goods prices **+17.6 %** from 2019 to 2024 |

200 seeded synthetic quotes, benchmarked against IRENA 2024, NREL ATB 2024 and Eurostat price data.

**Stack:** Python (dlt, pdfplumber, pandas) · DuckDB · dbt (staging → intermediate → marts, tests) ·
Power BI (TMDL, DAX, Import mode) · pytest · GitHub Actions

**Problem:** a renewables developer gets EPC quotes for solar, onshore wind and battery sites and needs to see in seconds whether each price is fair against the market, and which cost block makes it high.

Built by **Revathy Harichandran** · [LinkedIn](https://www.linkedin.com/in/revathy-harichandran) · [GitHub](https://github.com/revathyh95-harichandran)

---

## KPIs
- CAPEX per MW by technology and year, in real EUR (price year 2024)
- Quote gap vs benchmark median (%) and share of quotes flagged as overpriced
- Cost-driver split of the gap (modules, inverters, mounting/BOS, grid connection, EPC margin)
- Nominal vs real cost change (how much of a change is inflation)

## Architecture
`files (IRENA PDF, NREL ATB CSV, Eurostat CSVs, quote sheet) -> dlt -> DuckDB -> dbt (staging -> intermediate -> marts) -> CSV -> Power BI`

| Layer | Where | What |
|---|---|---|
| Ingestion | `ingestion/load.py` | dlt pipeline into DuckDB schema `raw`. Reads IRENA chart labels and table rows from the PDF, filters ATB CAPEX rows. Every table is replaced on each run, so a re-run adds no duplicates. |
| Synthetic quotes | `scripts/generate_quotes.py` | Seeded quote sheet (seed 42) with mixed units, German decimal commas, many spellings and duplicate rows. |
| Staging | `dbt_project/models/staging/` | `stg_market_costs_irena`, `stg_market_costs_atb`, `stg_price_index`, `stg_quotes` |
| Intermediate | `int_costs_real_eur` | Units to EUR/MW, USD to EUR, indexed to 2024 euros, technology names mapped, duplicates removed |
| Marts | `mart_capex_benchmark`, `mart_quote_vs_benchmark`, `mart_quote_block_gaps` | Written as CSV to `bi/data/` so the report opens without a database driver |
| BI | `bi/renewables_capex_benchmark.pbix` | One-page Power BI report (Import mode from the CSVs) |

## CRISP-DM

**1. Business understanding.** A quote only tells you something when you compare it with the market in the same unit and the same money year. The goal is a quick "fair or too high?" answer per quote, plus the cost block behind a high price.

**2. Data understanding.** IRENA gives global weighted average installed costs per year (2024 USD/kW) and a Europe value for 2024. NREL ATB gives US CAPEX for 2022-2024 (2022 USD/kW) for several wind classes and a 4-hour battery. Eurostat gives the German capital goods price index and the USD/EUR rate. The quotes are synthetic and come in three units.

**3. Data preparation.** dbt maps 19 technology spellings to three technologies, parses German decimal commas, converts EUR/kW, EUR/MW and kEUR totals to EUR/MW, converts USD to EUR at the rate of each source's price year, and indexes everything to 2024 euros. Duplicate quotes are removed by quote ID.

**4. Modelling.** The benchmark for a technology and year is the median of all IRENA and ATB points, with a P25-P75 band. Each quote is matched to the same technology and the nearest benchmark year. Gap % = quote / benchmark median - 1. A quote is flagged when the gap is above 15 %. Each cost block is compared with its share of the benchmark to find the main driver.

**5. Evaluation.** About 10 % of the synthetic quotes were planted 15-40 % above the benchmark, with the extra cost in one or two blocks. The flag was scored against that truth for four thresholds (see results).

**6. Deployment.** One command runs the pipeline and writes the CSVs. Power BI loads the CSVs in Import mode. dbt tests act as a fuse: if a test fails, the run stops before the CSVs feed the report.

## Results
Numbers from `docs/evaluation.md` and the marts (seed 42):

| Threshold | Precision | Recall |
|---|---|---|
| 10 % | 0.59 | 1.00 |
| **15 % (chosen)** | **1.00** | **0.95** |
| 20 % | 1.00 | 0.60 |
| 25 % | 1.00 | 0.50 |

- 200 quotes checked, 19 flagged (9.5 %). The median gap over all quotes is +0.4 %. Flagged quotes sit at a median of +25.4 %.
- Flagged quotes are driven mostly by modules (+9.9 percentage points of the benchmark price on average), then inverters (+5.2), EPC margin (+5.0), mounting/BOS (+3.8) and grid connection (+2.2).
- 2024 benchmark medians in real EUR/MW: solar PV 719,697, onshore wind 1,734,733, battery storage (4 h) 1,347,681.
- Inflation matters: German capital goods prices rose 17.6 % from 2019 to 2024, so a 2019 price looks 17.6 % higher in 2024 euros.

## Limits
- The public benchmarks are global (IRENA) and US (ATB) averages, not German market prices.
- IRENA has a yearly series only for solar PV and onshore wind. Batteries have IRENA data for 2024 only, so 2022-2023 rest on ATB alone. ATB starts in 2022, which causes a visible step in the benchmark between 2021 and 2022.
- Battery costs assume a 4-hour system. Cost-block shares are assumptions, not measured data.
- The quotes are synthetic. The 15 % threshold fits them well partly because the planted quotes start at 15 %. Real quotes need their own check.

## How to run
```powershell
py -3.11 -m venv .venv; .venv\Scripts\pip install -r requirements.txt
Copy-Item dbt_project\profiles.yml.example dbt_project\profiles.yml
.venv\Scripts\python scripts\run_pipeline.py --run-date 2026-12-18
.venv\Scripts\python -m pytest -q tests
```
The raw files listed in `data/SOURCES.md` must be in `data/raw/` first. Then open `bi/renewables_capex_benchmark.pbix` in Power BI Desktop, set the `DataFolder` parameter (Transform data > Edit parameters) to the full path of `bi\data` in your copy of the repo, and refresh.

## Data sources
- IRENA, *Renewable Power Generation Costs in 2024*: https://www.irena.org/Publications
- NREL Annual Technology Baseline 2024 v3: https://oedi-data-lake.s3.amazonaws.com/ATB/electricity/csv/2024/v3.0.0/ATBe.csv
- Eurostat `sts_inpp_a` (producer prices, Germany, capital goods): https://ec.europa.eu/eurostat/databrowser/view/sts_inpp_a/default/table
- Eurostat `ert_bil_eur_a` (USD/EUR annual average): https://ec.europa.eu/eurostat/databrowser/view/ert_bil_eur_a/default/table

Details, editions and licence notes: [data/SOURCES.md](data/SOURCES.md).

---
- LinkedIn: https://www.linkedin.com/in/revathy-harichandran
- GitHub: https://github.com/revathyh95-harichandran
