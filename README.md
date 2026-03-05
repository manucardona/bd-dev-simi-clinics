# Affordable Care at the Corner: Do Pharmacy-Adjacent Clinics Improve Health and Reduce Public Burden?

## Motivation
Mexico’s health system leaves millions without adequate coverage, with over 20% of the population uninsured and nearly half of total health spending paid out-of-pocket. In response, low-cost “pharmacy-adjacent clinics” pioneered by Farmacias Similares, have grown into a large parallel primary care system, now delivering more outpatient visits than the public IMSS system.

## Research question
Does the expansion of low-cost “pharmacy-adjacent clinics” (Farmacias Similares and Farmacias del Ahorro) improve population health outcomes and reduce saturation in the public health system in Mexico?

## Data sources
- INEGI DENUE API (establishments + coordinates + fecha de alta)
- (Planned) Administrative health outcomes and/or population covariates (TBD)

## Repo structure
- `src/` pipeline modules
- `data/raw/` immutable downloads
- `data/processed/` analysis-ready tables
- `notebooks/` exploration + visuals
- `reports/` proposal + writeup + slides

## Reproduce
1. Create config: `cp configs/config.example.yaml configs/config.yaml` and add token.
2. Install env:
   - bash
   - uv venv --python 3.11
   - source .venv/bin/activate
   - uv pip install -e ".[dev]"
3. Run pipeline
   - python -m src.pipeline.run_extract