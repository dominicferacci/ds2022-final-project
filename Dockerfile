FROM python:3.12-slim

# Links the published GHCR package to this repository
LABEL org.opencontainers.image.source="https://github.com/dominicferacci/ds2022-final-project" \
      org.opencontainers.image.description="Containerized ETL pipeline for the Palmer Penguins dataset" \
      org.opencontainers.image.licenses="MIT"

WORKDIR /app
ENV PYTHONPATH=/app \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Install dependencies first so this layer is cached between code changes
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY pytest.ini .
COPY src/ src/
COPY data/ data/
COPY tests/ tests/

# Default: run the full pipeline on the bundled sample data.
# Mount ./output from the host so results persist after the container exits.
CMD ["python", "-m", "src.pipeline", "data/penguins.csv", "output/avg_mass_by_species_island.csv"]
