"""ETL pipeline: average Palmer Penguins body mass (kg) by species and island.

Stages
------
extract   -- read the raw CSV into a DataFrame
transform -- remove duplicates, coerce types, reject invalid rows,
             convert grams to kilograms, and aggregate by species/island
load      -- write the summary table to a CSV file

Usage
-----
    python -m src.pipeline [INPUT_CSV] [OUTPUT_CSV]
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import pandas as pd

DEFAULT_INPUT = "data/penguins.csv"
DEFAULT_OUTPUT = "output/avg_mass_by_species_island.csv"

# Columns a record must have (non-missing) to be kept
REQUIRED_COLUMNS = ["species", "island", "body_mass_g"]
OUTPUT_COLUMNS = ["species", "island", "penguin_count", "avg_body_mass_kg"]


def extract(path: str | Path) -> pd.DataFrame:
    """Read the raw penguin CSV.

    The source file encodes missing values as the string "NA", which pandas
    converts to NaN by default.

    Raises:
        FileNotFoundError: if the input file does not exist.
        ValueError: if a required column is absent.
    """
    df = pd.read_csv(path)
    missing = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing:
        raise ValueError(f"Input is missing required column(s): {missing}")
    return df


def transform(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Clean the raw records and summarize body mass by species and island.

    Steps:
        1. Drop exact duplicate rows.
        2. Convert body_mass_g to numeric; non-numeric values become NaN.
        3. Reject rows with a missing species, island, or body mass,
           or a body mass that is not positive.
        4. Add body_mass_kg = body_mass_g / 1000.
        5. Group by species and island: count penguins and average mass (kg, 2 dp).

    Returns:
        (summary DataFrame, stats dict with duplicates_removed and rejected)
    """
    deduped = df.drop_duplicates()
    duplicates_removed = len(df) - len(deduped)

    cleaned = deduped.assign(
        body_mass_g=pd.to_numeric(deduped["body_mass_g"], errors="coerce")
    )
    is_valid = cleaned[REQUIRED_COLUMNS].notna().all(axis=1) & (cleaned["body_mass_g"] > 0)
    valid = cleaned[is_valid]
    rejected = len(cleaned) - len(valid)

    valid = valid.assign(body_mass_kg=valid["body_mass_g"] / 1000)

    summary = (
        valid.groupby(["species", "island"], as_index=False)
        .agg(penguin_count=("body_mass_kg", "size"),
             avg_body_mass_kg=("body_mass_kg", "mean"))
        .round({"avg_body_mass_kg": 2})
        .sort_values(["species", "island"])
        .reset_index(drop=True)
    )[OUTPUT_COLUMNS]

    stats = {"duplicates_removed": duplicates_removed, "rejected": rejected}
    return summary, stats


def load(df: pd.DataFrame, path: str | Path) -> Path:
    """Write the summary DataFrame to CSV, creating the parent folder if needed."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, lineterminator="\n")  # same line endings on every OS
    return path


def run(input_path: str | Path = DEFAULT_INPUT,
        output_path: str | Path = DEFAULT_OUTPUT) -> pd.DataFrame:
    """Run extract -> transform -> load and print run metrics."""
    start = time.perf_counter()

    raw = extract(input_path)
    summary, stats = transform(raw)
    saved = load(summary, output_path)

    elapsed = time.perf_counter() - start
    print("Pipeline complete")
    print(f"  records read:        {len(raw)}")
    print(f"  duplicates removed:  {stats['duplicates_removed']}")
    print(f"  records rejected:    {stats['rejected']}")
    print(f"  summary rows written: {len(summary)} -> {saved}")
    print(f"  elapsed time:        {elapsed:.3f}s")
    return summary


if __name__ == "__main__":
    args = sys.argv[1:]
    run(args[0] if len(args) > 0 else DEFAULT_INPUT,
        args[1] if len(args) > 1 else DEFAULT_OUTPUT)
