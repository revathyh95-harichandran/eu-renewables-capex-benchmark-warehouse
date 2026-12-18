"""Run the whole pipeline end to end.

1. Write the seeded quote sheet.
2. Load the raw files and the quotes into DuckDB (dlt).
3. Build and test the dbt models (marts are written to bi/data/*.csv).
4. Score the flag (docs/evaluation.md) and draw the before/after image.

Usage:
  python scripts/run_pipeline.py --run-date 2026-12-18
"""

import argparse
import subprocess  # nosec B404 - runs only our own fixed commands
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON = sys.executable
DBT = str(Path(PYTHON).with_name("dbt"))


def step(args, cwd=ROOT):
    """Run one command and stop the pipeline if it fails (like a fuse)."""
    print(">>", " ".join(args))
    subprocess.run(args, cwd=cwd, check=True)  # nosec B603 - fixed argument list, no shell


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-date", default=date.today().isoformat())
    run_date = parser.parse_args().run_date

    step([PYTHON, "scripts/generate_quotes.py"])
    step([PYTHON, "ingestion/load.py", "--run-date", run_date])
    step([PYTHON, "ingestion/load.py", "--run-date", run_date, "--quotes"])
    step([DBT, "build", "--profiles-dir", "."], cwd=ROOT / "dbt_project")
    step([PYTHON, "scripts/evaluate_flags.py"])
    step([PYTHON, "scripts/make_before_after.py"])


if __name__ == "__main__":
    main()
