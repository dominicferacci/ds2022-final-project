"""Automated tests for the penguin ETL pipeline.

data/test_sample.csv has 5 rows:
  - 2 distinct Adelie/Torgersen penguins (3750 g, 3250 g)
  - 1 exact duplicate of the 3250 g Adelie row
  - 1 Gentoo/Biscoe penguin (4500 g)
  - 1 Gentoo/Biscoe row with every measurement "NA"
Expected summary: Adelie/Torgersen -> 2 penguins, 3.50 kg; Gentoo/Biscoe -> 1 penguin, 4.50 kg.
"""

import pandas as pd
import pytest

from src.pipeline import extract, load, load_to_mongo, run, transform

SAMPLE = "data/test_sample.csv"

EXPECTED_SUMMARY = pd.DataFrame({
    "species": ["Adelie", "Gentoo"],
    "island": ["Torgersen", "Biscoe"],
    "penguin_count": [2, 1],
    "avg_body_mass_kg": [3.50, 4.50],
})


def test_extract_known_file_gives_5_records_with_expected_fields():
    """Extraction: the 5-row sample yields 5 records and all source columns."""
    df = extract(SAMPLE)
    assert len(df) == 5
    assert list(df.columns) == [
        "species", "island", "bill_length_mm", "bill_depth_mm",
        "flipper_length_mm", "body_mass_g", "sex", "year",
    ]
    assert df.loc[0, "species"] == "Adelie"
    assert df.loc[0, "body_mass_g"] == 3750


def test_transform_dedupes_converts_to_kg_and_averages():
    """Transformation: duplicate counted once; 3000 g and 4000 g average to 3.50 kg."""
    raw = pd.DataFrame({
        "species": ["Adelie", "Adelie", "Adelie"],
        "island": ["Dream", "Dream", "Dream"],
        "body_mass_g": [3000, 4000, 4000],
        "year": [2007, 2008, 2008],  # third row is an exact duplicate of the second
    })
    summary, stats = transform(raw)
    assert stats["duplicates_removed"] == 1
    assert summary.loc[0, "penguin_count"] == 2
    assert summary.loc[0, "avg_body_mass_kg"] == 3.50


def test_missing_or_invalid_mass_rows_are_rejected():
    """Invalid data: missing, non-numeric, and negative masses are rejected and counted."""
    raw = pd.DataFrame({
        "species": ["Adelie", "Gentoo", "Gentoo", "Chinstrap", None],
        "island": ["Dream", "Biscoe", "Biscoe", "Dream", "Dream"],
        "body_mass_g": [3000, None, "heavy", -50, 3500],
    })
    summary, stats = transform(raw)
    assert stats["rejected"] == 4
    assert summary.to_dict("records") == [
        {"species": "Adelie", "island": "Dream", "penguin_count": 1, "avg_body_mass_kg": 3.0}
    ]


def test_extract_missing_required_column_raises_clear_error(tmp_path):
    """Invalid data: a file without body_mass_g raises a ValueError naming the column."""
    bad = tmp_path / "bad.csv"
    bad.write_text("species,island\nAdelie,Dream\n")
    with pytest.raises(ValueError, match="body_mass_g"):
        extract(bad)


def test_load_writes_csv_with_expected_fields_and_values(tmp_path):
    """Loading: saved CSV has the expected columns and values (and creates folders)."""
    out = tmp_path / "nested" / "summary.csv"
    load(EXPECTED_SUMMARY, out)
    saved = pd.read_csv(out)
    assert list(saved.columns) == ["species", "island", "penguin_count", "avg_body_mass_kg"]
    assert saved.to_dict("records") == EXPECTED_SUMMARY.to_dict("records")


def test_full_pipeline_on_sample_produces_expected_output(tmp_path, monkeypatch):
    """Complete pipeline: test_sample.csv -> the two expected summary rows on disk."""
    monkeypatch.delenv("MONGO_URI", raising=False)  # CSV only; no database needed
    out = tmp_path / "summary.csv"
    run(SAMPLE, out)
    pd.testing.assert_frame_equal(pd.read_csv(out), EXPECTED_SUMMARY)


class FakeCollection:
    """Stands in for a pymongo Collection so the database tests need no server."""

    def __init__(self, existing=None):
        self.docs = list(existing or [])

    def delete_many(self, query):
        self.docs.clear()

    def insert_many(self, docs):
        self.docs.extend(dict(d) for d in docs)


def test_load_to_mongo_inserts_one_document_per_summary_row():
    """Database load: 2 summary rows -> 2 documents with native Python values."""
    coll = FakeCollection()
    inserted = load_to_mongo(EXPECTED_SUMMARY, coll)
    assert inserted == 2
    assert coll.docs == [
        {"species": "Adelie", "island": "Torgersen", "penguin_count": 2, "avg_body_mass_kg": 3.5},
        {"species": "Gentoo", "island": "Biscoe", "penguin_count": 1, "avg_body_mass_kg": 4.5},
    ]
    # pymongo cannot encode numpy types, so values must be plain Python ints
    assert type(coll.docs[0]["penguin_count"]) is int


def test_load_to_mongo_rerun_replaces_old_documents():
    """Database load: re-running replaces stale documents instead of duplicating them."""
    coll = FakeCollection(existing=[{"species": "old", "island": "old"}])
    load_to_mongo(EXPECTED_SUMMARY, coll)
    load_to_mongo(EXPECTED_SUMMARY, coll)
    assert len(coll.docs) == 2
    assert {"species": "old", "island": "old"} not in coll.docs
