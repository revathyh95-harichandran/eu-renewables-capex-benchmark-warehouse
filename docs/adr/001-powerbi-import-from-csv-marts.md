# ADR-001: Power BI reads CSV marts in Import mode, written only after dbt tests pass

- **Status:** Accepted
- **Date:** 2026-12-19
- **Author:** Revathy Harichandran

## 1. Context — what problem am I solving?

The benchmark lives in a local DuckDB file. The Power BI report has to open on any laptop that
clones the repo, without a database server, a driver or a login. The numbers on the report must
also be numbers that passed the dbt tests, not half-built tables.

## 2. Everyday analogy

Think of a price list in a shop window. The shop owner checks the prices in the back office,
then prints the list and hangs it up. Customers read the printed list. They never walk into the
back office.

Here DuckDB is the back office, the dbt tests are the check, and the CSV files are the printed list.

## 3. Options I considered

| Option | How it works | Pros | Cons |
|--------|--------------|------|------|
| A. Power BI connects to DuckDB | ODBC driver to the `.duckdb` file | Always the latest tables | Every reader needs the driver installed; the file is locked while Power BI reads it |
| **B. dbt writes the marts as CSV, Power BI imports them** | dbt-duckdb `external` materialization writes `bi/data/*.csv`; Power BI loads them in Import mode | Opens anywhere; the CSVs are small enough to commit, so the report works right after a clone | Data is as fresh as the last pipeline run |
| C. Parquet instead of CSV | Same as B with Parquet files | Smaller, typed | Harder to read on GitHub; the marts have only ~1,200 rows, so size does not matter |

## 4. Decision

I chose **Option B**. The marts are written to `bi/data/` as CSV and the report loads them in
Import mode through one `DataFolder` parameter. `scripts/run_pipeline.py` runs every step with
`check=True`, so a failed step stops the run (like a fuse).

## 5. Trade-offs

- **Gain:** the report opens with no database, no driver and no secrets; visuals are fast; the
  committed CSVs show the exact numbers in the README.
- **Give up:** no live connection. After a new run, the report needs a manual refresh in
  Power BI Desktop.
- **Honest limit:** `dbt build` runs staging and intermediate tests before the marts, so a failure
  there stops the CSVs from being written. Tests on the marts themselves run after the mart file
  is written. If one of those fails, the run stops, but the new CSV is already on disk.

## 6. Cost & GDPR impact

- **Cost:** €0. DuckDB, dbt and Power BI Desktop run locally.
- **GDPR / DSGVO:** no personal data. The quotes are synthetic and the market data is public.
