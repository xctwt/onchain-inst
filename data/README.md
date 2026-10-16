# data/

Raw and derived data are gitignored. Expected layout:

- `raw/` – direct exports (e.g. transfers from an archive node, Dune, Allium, BigQuery `crypto_ethereum`)
- `interim/` – normalised transfer tables matching `onchain_inst.features.TRANSFER_SCHEMA`
- `processed/` – per-address feature tables and label joins
- `labels/` – ground-truth label sets (commit these; they are small and are the main research asset)
