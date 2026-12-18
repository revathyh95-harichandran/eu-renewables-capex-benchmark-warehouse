"""Create a synthetic EPC quote sheet with a fixed seed.

The quotes are priced around the market benchmark median (real EUR per MW,
price year 2024) and then written out the way a real procurement sheet
often looks: mixed units, German decimal commas, technology names spelled
several ways and a few duplicate rows.

About 10 % of quotes are planted as overpriced (15-40 % above the
benchmark, with the extra cost sitting in one or two cost blocks). The
truth is stored in the column is_planted_overprice so the flag in the
warehouse can be scored later.

Usage:
  python scripts/generate_quotes.py            # writes data/synthetic/procurement_quotes.csv
"""

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ingestion"))

import load  # noqa: E402  (shared readers for the raw files)

PRICE_YEAR = 2024
SEED = 42
N_QUOTES = 200
N_DUPLICATES = 6
PLANTED_SHARE = 0.10
QUOTE_YEARS = list(range(2019, PRICE_YEAR + 1))
OUT_CSV = ROOT / "data" / "synthetic" / "procurement_quotes.csv"

BLOCKS = ["modules", "inverters", "mounting_bos", "grid_connection", "epc_margin"]

# Typical share of each cost block in the total price. These are assumptions
# for the synthetic sheet (also used as dbt seed cost_block_shares.csv).
# For wind, "modules" means the turbine; for batteries, the battery packs.
BLOCK_SHARES = {
    "solar_pv":     {"modules": 0.35, "inverters": 0.08, "mounting_bos": 0.25,
                     "grid_connection": 0.12, "epc_margin": 0.20},
    "onshore_wind": {"modules": 0.70, "inverters": 0.05, "mounting_bos": 0.12,
                     "grid_connection": 0.06, "epc_margin": 0.07},
    "bess":         {"modules": 0.55, "inverters": 0.12, "mounting_bos": 0.10,
                     "grid_connection": 0.10, "epc_margin": 0.13},
}

# Ways the same technology shows up in a hand-typed sheet.
SPELLINGS = {
    "solar_pv": ["Solar PV", "solar", "PV", "Photovoltaik", "Solar-PV", "utility PV"],
    "onshore_wind": ["Onshore Wind", "Wind onshore", "Wind (onshore)", "WEA", "onshore_wind"],
    "bess": ["BESS", "Battery Storage", "Batteriespeicher", "battery", "Li-ion storage"],
}
TECH_WEIGHTS = {"solar_pv": 0.45, "onshore_wind": 0.35, "bess": 0.20}
SIZE_RANGE_MW = {"solar_pv": (5, 150), "onshore_wind": (10, 150), "bess": (5, 100)}
UNITS = {"EUR/kW": 0.40, "EUR/MW": 0.30, "kEUR": 0.30}


# ---------------------------------------------------------------------------
# Step 1: market benchmark median per technology and year (real EUR/MW).
# Same rule as the dbt models: every IRENA value plus every distinct ATB
# value is one benchmark point; the median of the points is the benchmark.
# ---------------------------------------------------------------------------

TECH_MAP = {
    "solar pv": "solar_pv", "onshore wind": "onshore_wind", "battery storage": "bess",
    "UtilityPV": "solar_pv", "LandbasedWind": "onshore_wind",
    "Utility-Scale Battery Storage": "bess",
}


def to_real_eur_per_mw(usd_per_kw, price_year, ppi, fx):
    """USD/kW in a price year -> EUR/MW in PRICE_YEAR money."""
    eur_per_mw = usd_per_kw * 1000 / fx[price_year]
    return eur_per_mw * ppi[PRICE_YEAR] / ppi[price_year]


def compute_benchmark():
    """Return ({(technology, year): median real EUR/MW}, ppi dict)."""
    ppi = {int(r["year"]): r["ppi_index"] for r in load.read_eurostat(load.PPI_CSV, "ppi_index")}
    fx = {int(r["year"]): r["usd_per_eur"] for r in load.read_eurostat(load.FX_CSV, "usd_per_eur")}

    points = pd.DataFrame(load.read_irena(load.IRENA_PDF) + load.read_atb(load.ATB_CSV))
    points = points[points["cost_year"].between(QUOTE_YEARS[0], PRICE_YEAR)]
    points["technology"] = points["technology_raw"].map(TECH_MAP)
    points["source"] = np.where(points["technology_raw"].str.islower(), "IRENA", "NREL ATB")
    points["eur_per_mw_real"] = [
        to_real_eur_per_mw(v, int(p), ppi, fx)
        for v, p in zip(points["value_usd_per_kw"], points["price_year"])
    ]
    points = points.drop_duplicates(["source", "technology", "cost_year", "eur_per_mw_real"])
    medians = points.groupby(["technology", "cost_year"])["eur_per_mw_real"].median()
    return {(t, int(y)): float(v) for (t, y), v in medians.items()}, ppi


def nearest_benchmark_year(benchmark, technology, year):
    """Closest year with a benchmark for this technology (earlier year wins a tie)."""
    years = sorted(y for t, y in benchmark if t == technology)
    return min(years, key=lambda y: (abs(y - year), y))


# ---------------------------------------------------------------------------
# Step 2: price each quote and split it into cost blocks.
# ---------------------------------------------------------------------------

def split_fair(rng, total, shares):
    """Split a fair total into blocks with a little noise per block."""
    raw = np.array([shares[b] * (1 + rng.normal(0, 0.04)) for b in BLOCKS])
    return dict(zip(BLOCKS, raw / raw.sum() * total))


def split_overpriced(rng, base, shares, excess):
    """Fair blocks, plus all the extra cost placed in one or two blocks."""
    blocks = split_fair(rng, base * rng.normal(1.0, 0.02), shares)
    n_hot = rng.choice([1, 2])
    hot = rng.choice(BLOCKS, size=n_hot, replace=False,
                     p=[shares[b] for b in BLOCKS])
    weights = rng.dirichlet(np.ones(n_hot) * 3)
    for block, w in zip(hot, weights):
        blocks[block] += base * excess * w
    return blocks, list(hot)


def fair_factor(rng):
    """Price level of a fair quote vs benchmark: mostly within +/-10 %."""
    if rng.random() < 0.85:
        return float(np.clip(rng.normal(1.0, 0.045), 0.90, 1.10))
    # A few fair quotes sit just outside the band (cheap or slightly high).
    return float(rng.choice([rng.uniform(0.85, 0.90), rng.uniform(1.10, 1.14)]))


def generate(benchmark, ppi, seed=SEED, n_quotes=N_QUOTES, n_duplicates=N_DUPLICATES):
    """Return the messy quote sheet as a DataFrame of text columns."""
    rng = np.random.default_rng(seed)
    techs = list(TECH_WEIGHTS)
    n_planted = round(n_quotes * PLANTED_SHARE)
    planted_ids = set(rng.choice(n_quotes, size=n_planted, replace=False).tolist())

    rows = []
    for i in range(n_quotes):
        tech = rng.choice(techs, p=list(TECH_WEIGHTS.values()))
        year = int(rng.choice(QUOTE_YEARS))
        low, high = SIZE_RANGE_MW[tech]
        capacity_mw = round(float(rng.uniform(low, high)), 1)
        base_real = benchmark[(tech, nearest_benchmark_year(benchmark, tech, year))]

        if i in planted_ids:
            excess = float(rng.uniform(0.15, 0.40))
            blocks_real, _ = split_overpriced(rng, base_real, BLOCK_SHARES[tech], excess)
        else:
            blocks_real = split_fair(rng, base_real * fair_factor(rng), BLOCK_SHARES[tech])

        # Quotes are in the money of their own year (nominal EUR).
        to_nominal = ppi[year] / ppi[PRICE_YEAR]
        blocks_eur_per_mw = {b: v * to_nominal for b, v in blocks_real.items()}

        unit = rng.choice(list(UNITS), p=list(UNITS.values()))
        german_format = rng.random() < 0.25

        def fmt(eur_per_mw):
            if unit == "EUR/kW":
                value = round(eur_per_mw / 1000, 2)
            elif unit == "EUR/MW":
                value = round(eur_per_mw, 0)
            else:  # kEUR for the whole site
                value = round(eur_per_mw * capacity_mw / 1000, 1)
            text = f"{value}"
            return text.replace(".", ",") if german_format else text

        row = {
            "quote_id": f"Q{i + 1:04d}",
            "site_name": f"Site {i + 1:03d}",
            "contractor": f"Contractor {chr(65 + int(rng.integers(0, 8)))}",
            "technology": str(rng.choice(SPELLINGS[tech])),
            "quote_date": f"{year}-{int(rng.integers(1, 13)):02d}-{int(rng.integers(1, 29)):02d}",
            "capacity_mw": f"{capacity_mw}".replace(".", ",") if german_format else f"{capacity_mw}",
            "price_unit": unit,
        }
        for block in BLOCKS:
            row[f"price_{block}"] = fmt(blocks_eur_per_mw[block])
        row["price_total"] = fmt(sum(blocks_eur_per_mw.values()))
        row["is_planted_overprice"] = "1" if i in planted_ids else "0"
        rows.append(row)

    sheet = pd.DataFrame(rows)

    # A few rows were pasted twice, as happens in shared sheets.
    dupes = sheet.sample(n=n_duplicates, random_state=seed)
    sheet = pd.concat([sheet, dupes]).sort_values("quote_id", kind="stable").reset_index(drop=True)
    return sheet


def main():
    parser = argparse.ArgumentParser(description="Write the synthetic quote sheet.")
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--out", type=Path, default=OUT_CSV)
    args = parser.parse_args()

    benchmark, ppi = compute_benchmark()
    sheet = generate(benchmark, ppi, seed=args.seed)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    sheet.to_csv(args.out, index=False, encoding="utf-8")
    print(f"Wrote {len(sheet)} rows to {args.out}")


if __name__ == "__main__":
    main()
