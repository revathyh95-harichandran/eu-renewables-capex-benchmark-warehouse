"""Double-run test: loading the same quote sheet twice gives no extra rows."""

import dlt

import generate_quotes as g
import load
from test_generate_quotes import BENCHMARK, PPI


def test_quotes_load_is_idempotent(tmp_path):
    csv_path = tmp_path / "quotes.csv"
    g.generate(BENCHMARK, PPI, n_quotes=20, n_duplicates=2).to_csv(csv_path, index=False)
    warehouse = tmp_path / "test.duckdb"

    for _ in range(2):
        load.run("2026-12-18", quotes_only=True, warehouse=warehouse, quotes_csv=csv_path,
                 pipeline_name="capex_benchmark_test")

    pipeline = dlt.pipeline(pipeline_name="capex_benchmark_test",
                            destination=dlt.destinations.duckdb(str(warehouse)),
                            dataset_name="raw")
    with pipeline.sql_client() as client:
        rows = client.execute_sql("select count(*) from quotes")[0][0]
    assert rows == 22
