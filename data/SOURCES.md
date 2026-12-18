# Data sources

All raw files sit in `data/raw/` on my machine and are **not committed** (size and licence).
Download date for all files: **2026-12-18**.

| File | Source and edition | What I use | Size | Licence note |
|---|---|---|---|---|
| `irena_renewable_power_generation_costs_2024.pdf` | IRENA, *Renewable Power Generation Costs in 2024* (published 2025). Publications page: https://www.irena.org/Publications | Global weighted average total installed cost, 2010-2024, for onshore wind (Figure 2.5, p. 69) and utility-scale solar PV (Figure 3.2, p. 92); Europe weighted average 2024 (Tables 2.1 and 3.1); global battery storage project cost 2024 (p. 181). All in 2024 USD. | 51.5 MB | IRENA allows use and sharing of its publications with acknowledgement of IRENA as the source. Only extracted numbers are used, the PDF is not redistributed. |
| `ATBe_2024_v3.csv` | NREL Annual Technology Baseline (ATB) 2024, v3.0.0, electricity, from the Open Energy Data Initiative (OEDI) data lake: https://oedi-data-lake.s3.amazonaws.com/ATB/electricity/csv/2024/v3.0.0/ATBe.csv | `CAPEX` rows, Moderate scenario, Market case, years 2022-2024, for `UtilityPV`, `LandbasedWind` and `Utility-Scale Battery Storage` (4-hour). 2022 USD per kW. | 98.5 MB | Published on OEDI under CC BY 4.0. Too large to commit. |
| `eurostat_ppi_germany.csv` | Eurostat `sts_inpp_a`, producer prices in industry, annual, Germany, MIG capital goods, index 2021 = 100: https://ec.europa.eu/eurostat/databrowser/view/sts_inpp_a/default/table | Price index to turn euros of any year into euros of 2024. | 5 KB | Eurostat data may be reused with acknowledgement of the source. |
| `eurostat_usd_eur_rates.csv` | Eurostat `ert_bil_eur_a`, euro exchange rates, annual average, US dollar: https://ec.europa.eu/eurostat/databrowser/view/ert_bil_eur_a/default/table | US dollars per euro, to convert IRENA and ATB values to euros. | 6 KB | Eurostat data may be reused with acknowledgement of the source. |
| `data/synthetic/procurement_quotes.csv` | Synthetic quotes from a seeded script (`scripts/generate_quotes.py`, seed 42). No real contractor or project. | 200 EPC quotes plus 6 duplicate rows. A 10-row sample is committed in `data/sample/`. | 30 KB | Own synthetic data. |

## Assumptions
- **Battery size:** IRENA reports battery cost per kWh. I assume a 4-hour system (1 MW = 4 MWh), so USD/kW = USD/kWh x 4. The ATB row used is also the 4-hour system.
- **Cost-block shares** in `dbt_project/seeds/cost_block_shares.csv` are assumptions for the synthetic quotes. The IRENA PV breakdown is only published as charts without numbers, so it is not used as data.
- **Money:** every value is converted with the USD/EUR rate of its price year, then indexed to 2024 with the German capital goods price index.
