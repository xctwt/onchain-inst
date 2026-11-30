# research/

- **`TODO.md`**: working notes and research steps beyond the paper.

## Regenerating the tables, figures and numbers

From the committed data snapshot (about 20 seconds):

```sh
uv run python -I -X utf8 scripts/reproduce_all.py           # writes to outputs/; add --check to verify the checksums
```

To rebuild from freshly downloaded data instead (results will differ slightly, see `data/snapshot/README.md`):

```sh
uv run python -I -X utf8 scripts/g5_fetch_aggregates.py data          # Coin Metrics + Santiment, ~1 min
uv run python -I -X utf8 scripts/g5_fetch_blockchair.py data/raw/farside/btc_all.html data   # ~4 h
uv run python -I -X utf8 scripts/g5_mvp.py data outputs
uv run python -I -X utf8 scripts/g5_robustness.py data outputs   # ~1 min
uv run python -I -X utf8 scripts/g5c_fetch_bitb.py data          # Wayback + mempool.space, ~1 h, resumable
uv run python -I -X utf8 scripts/g5c_visibility.py data outputs
uv run python -I -X utf8 scripts/g5_figures.py outputs
```

The Farside page must be saved first, with a browser User-Agent; plain requests get a 403:

```sh
curl -A "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0 Safari/537.36" \
  -H "Accept: text/html" https://farside.co.uk/bitcoin-etf-flow-all-data/ -o data/raw/farside/btc_all.html
```

Free-tier limits found on 2026-10-16:
- Santiment serves only a window ending ~30 days ago and starting ~1 year before that.
  Holder-distribution metrics are paid-only.
- Blockchair dumps are capped at ~100 kB/s, and a second concurrent connection gets HTTP 402.
