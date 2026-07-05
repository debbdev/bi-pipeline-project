#!/usr/bin/env bash
set -euo pipefail

cleanup() {
  echo "❌ Pipeline failed at $(date). Cleaning up temporary/partial data..."
}


trap cleanup ERR

echo "Starting data pipeline..."

python notebooks_or_scripts/01_extract.py
python notebooks_or_scripts/02_clean.py
python notebooks_or_scripts/03_feature_engineering.py
python notebooks_or_scripts/04_export.py

echo "Pipeline completed successfully!"