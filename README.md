# Penguin ETL Pipeline

A containerized ETL pipeline that reads the Palmer Penguins dataset, cleans it, and saves the **average body mass (kg) and penguin count for each species and island** to a CSV file. If configured, it also loads the result into MongoDB Atlas.

## Architecture

![Architecture diagram](assets/architecture.svg)

| Stage | Function | What it does |
|---|---|---|
| Extract | `extract()` | Reads `data/penguins.csv` with pandas (`"NA"` becomes missing) and checks that the required columns exist. |
| Transform | `transform()` | (1) drops duplicate rows, (2) converts `body_mass_g` to a number, (3) rejects rows with a missing species, island, or body mass, or a non-positive mass, (4) converts grams to kilograms, (5) groups by species and island to count penguins and average the mass (rounded to 2 decimals). |
| Load | `load()` | Writes the summary to `output/avg_mass_by_species_island.csv`. |
| Load (optional) | `load_to_mongo()` | If `MONGO_URI` is set, replaces the documents in a MongoDB collection with the summary rows. Re-running doesn't create duplicates. |

All stages run in a single Docker container. The host's `./output` folder is bind-mounted to `/app/output`, so the result stays on your machine after the container exits.

## Data source

- **Palmer Penguins**: 344 penguins observed at Palmer Station, Antarctica, 2007–2009.
- File: [`penguins.csv`](https://raw.githubusercontent.com/allisonhorst/palmerpenguins/main/inst/extdata/penguins.csv), saved as a fixed copy in `data/penguins.csv`. No account or API key is needed.
- `data/test_sample.csv` is a hand-made 5-row file (with one duplicate and one row of `NA`s) used by the tests.

## Requirements and configuration

- Docker. Nothing else needs to be installed on the host.
- **No configuration is needed** for the CSV pipeline or the tests.
- Optional MongoDB loading uses environment variables (see [`.env.example`](.env.example) and [Load into MongoDB](#optional-load-into-mongodb-atlas)).
- You can optionally pass the input and output paths as arguments (see below).

## Quick start: run the published image (no build needed)

The image is published to the GitHub Container Registry:

```bash
docker run --rm -v "$(pwd)/output:/app/output" ghcr.io/dominicferacci/ds2022-final-project:v1.0
```

Run the tests from the published image:

```bash
docker run --rm ghcr.io/dominicferacci/ds2022-final-project:v1.0 pytest -v
```

## Build

```bash
docker build -t penguin-etl .
```

## Run the pipeline

macOS / Linux / WSL / Git Bash:

```bash
docker run --rm -v "$(pwd)/output:/app/output" penguin-etl
```

Windows PowerShell:

```powershell
docker run --rm -v "${PWD}/output:/app/output" penguin-etl
```

This runs `python -m src.pipeline data/penguins.csv output/avg_mass_by_species_island.csv`. To use other paths, add them to the end of the command, e.g. `... penguin-etl python -m src.pipeline <input.csv> <output.csv>`.

Example console output (run metrics: records read, duplicates removed, records rejected, rows written, elapsed time):

```
Pipeline complete
  records read:         344
  duplicates removed:   0
  records rejected:     2
  summary rows written: 5 -> output/avg_mass_by_species_island.csv
  MongoDB:              skipped (MONGO_URI not set)
  elapsed time:         0.007s
```

## Output

**Location:** `output/avg_mass_by_species_island.csv` on the host. A reference copy is in [`expected_output/`](expected_output/avg_mass_by_species_island.csv).

| species | island | penguin_count | avg_body_mass_kg |
|---|---|---|---|
| Adelie | Biscoe | 44 | 3.71 |
| Adelie | Dream | 56 | 3.69 |
| Adelie | Torgersen | 51 | 3.71 |
| Chinstrap | Dream | 68 | 3.73 |
| Gentoo | Biscoe | 123 | 5.08 |

## Optional: load into MongoDB Atlas

The pipeline also writes the same 5 summary rows as documents to MongoDB when `MONGO_URI` is set. The credentials are read only from environment variables and never stored in the code or the image.

1. Copy the template and fill in your connection string (from MongoDB Atlas → **Connect** → **Drivers**):
   ```bash
   cp .env.example .env
   ```
   | Variable | Required | Default | Purpose |
   |---|---|---|---|
   | `MONGO_URI` | yes, to enable | (unset, so the database step is skipped) | MongoDB connection string |
   | `MONGO_DB` | no | `penguin_etl` | Database name |
   | `MONGO_COLLECTION` | no | `avg_mass_by_species_island` | Collection name |

   `.env` is listed in `.gitignore`, so it is never committed.
2. Run with the env file:
   ```bash
   docker run --rm --env-file .env -v "$(pwd)/output:/app/output" penguin-etl
   ```
   The metrics then include a line like `MongoDB: 5 documents -> penguin_etl.avg_mass_by_species_island`.

In Atlas, make sure your current IP address is allowed under **Network Access**.

## Run the tests

```bash
docker run --rm penguin-etl pytest -v
```

pytest prints PASSED or FAILED for each test and exits with a non-zero status if any test fails. The tests don't need a database; the MongoDB tests use a fake collection object.

| Test | Input → expected outcome |
|---|---|
| `test_extract_known_file_gives_5_records_with_expected_fields` | `test_sample.csv` → 5 records with all 8 source columns |
| `test_transform_dedupes_converts_to_kg_and_averages` | 3000 g and 4000 g (plus a duplicate) → 1 duplicate removed, 2 penguins, 3.50 kg |
| `test_missing_or_invalid_mass_rows_are_rejected` | missing, `"heavy"`, -50 g, and missing species → 4 rejected, 1 valid row kept |
| `test_extract_missing_required_column_raises_clear_error` | CSV without `body_mass_g` → `ValueError` that names the column |
| `test_load_writes_csv_with_expected_fields_and_values` | known summary → saved CSV with the same columns and values |
| `test_full_pipeline_on_sample_produces_expected_output` | `test_sample.csv` → Adelie/Torgersen 2 penguins 3.50 kg; Gentoo/Biscoe 1 penguin 4.50 kg |
| `test_load_to_mongo_inserts_one_document_per_summary_row` | 2 summary rows → 2 documents with plain Python values |
| `test_load_to_mongo_rerun_replaces_old_documents` | stale document + two runs → exactly 2 documents, stale one removed |

## Extra credit implemented

| Item | Where |
|---|---|
| Run metrics (records read, rejected, written, elapsed time) | Printed by every run (see example above) |
| Image published to GitHub Container Registry with a version tag | `ghcr.io/dominicferacci/ds2022-final-project:v1.0` (see [Quick start](#quick-start-run-the-published-image-no-build-needed)) |
| Output also loaded into a database, credentials from environment variables | MongoDB Atlas, `.env.example` (see [Load into MongoDB](#optional-load-into-mongodb-atlas)) |

## Project structure

```
├── Dockerfile
├── requirements.txt          # pinned dependencies (pandas, pymongo, pytest)
├── pytest.ini
├── .env.example              # template for optional MongoDB settings
├── src/pipeline.py           # extract / transform / load / load_to_mongo / run
├── tests/test_pipeline.py
├── data/penguins.csv         # sample input
├── data/test_sample.csv      # small fixed input for the tests
├── expected_output/          # reference output
├── output/                   # pipeline writes here (mounted from host)
└── assets/architecture.svg   # ETL architecture image
```

## Credits

- **Data:** Horst AM, Hill AP, Gorman KB (2020). *palmerpenguins: Palmer Archipelago (Antarctica) penguin data.* R package. https://allisonhorst.github.io/palmerpenguins/. Data originally collected by Dr. Kristen Gorman and the Palmer Station LTER. License: CC0 1.0.
- **Libraries:** [pandas](https://pandas.pydata.org/) (BSD-3), [pymongo](https://pymongo.readthedocs.io/) (Apache-2.0), [pytest](https://pytest.org/) (MIT).
- **Code:** released under the MIT License (see `LICENSE`).
