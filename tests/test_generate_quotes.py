"""Tests for the seeded quote generator (no raw files needed)."""

import pandas as pd
import pytest

import generate_quotes as g

# A small made-up benchmark (real EUR/MW) and price index for the tests.
BENCHMARK = {(t, y): 1_000_000.0 for t in ["solar_pv", "onshore_wind"] for y in range(2019, 2025)}
BENCHMARK.update({("bess", y): 1_500_000.0 for y in range(2022, 2025)})
PPI = {2019: 97.7, 2020: 98.4, 2021: 100.0, 2022: 106.5, 2023: 112.3, 2024: 114.9}


def to_number(text):
    return float(text.replace(",", "."))


def real_eur_per_mw(row, column):
    """Undo the sheet's unit and year so a value can be compared to the benchmark."""
    value = to_number(row[column])
    capacity = to_number(row["capacity_mw"])
    factor = {"EUR/kW": 1000.0, "EUR/MW": 1.0, "kEUR": 1000.0 / capacity}[row["price_unit"]]
    year = int(row["quote_date"][:4])
    return value * factor * PPI[2024] / PPI[year]


@pytest.fixture(scope="module")
def sheet():
    return g.generate(BENCHMARK, PPI)


def test_same_seed_gives_same_sheet(sheet):
    pd.testing.assert_frame_equal(sheet, g.generate(BENCHMARK, PPI))


def test_size_and_duplicates(sheet):
    assert len(sheet) == g.N_QUOTES + g.N_DUPLICATES
    assert sheet["quote_id"].nunique() == g.N_QUOTES
    assert sheet.duplicated().sum() == g.N_DUPLICATES


def test_about_ten_percent_planted(sheet):
    unique = sheet.drop_duplicates("quote_id")
    assert (unique["is_planted_overprice"] == "1").sum() == 20


def test_messy_touches_present(sheet):
    assert set(sheet["price_unit"]) == {"EUR/kW", "EUR/MW", "kEUR"}
    assert sheet["price_total"].str.contains(",").any()
    assert sheet["technology"].nunique() >= 10


def test_blocks_add_up_to_total(sheet):
    for _, row in sheet.head(30).iterrows():
        blocks = sum(real_eur_per_mw(row, f"price_{b}") for b in g.BLOCKS)
        assert blocks == pytest.approx(real_eur_per_mw(row, "price_total"), rel=0.01)


def test_price_levels_match_design(sheet):
    unique = sheet.drop_duplicates("quote_id")
    tech_by_spelling = {s: t for t, spellings in g.SPELLINGS.items() for s in spellings}
    for _, row in unique.iterrows():
        tech = tech_by_spelling[row["technology"]]
        year = g.nearest_benchmark_year(BENCHMARK, tech, int(row["quote_date"][:4]))
        gap = real_eur_per_mw(row, "price_total") / BENCHMARK[(tech, year)] - 1
        if row["is_planted_overprice"] == "1":
            assert 0.10 <= gap <= 0.45
        else:
            assert -0.16 <= gap <= 0.15


def test_nearest_year_prefers_earlier_on_tie():
    bench = {("bess", 2022): 1.0, ("bess", 2024): 1.0}
    assert g.nearest_benchmark_year(bench, "bess", 2023) == 2022
    assert g.nearest_benchmark_year(bench, "bess", 2019) == 2022
