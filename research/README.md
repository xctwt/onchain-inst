# research/

LaTeX write-ups. The Markdown map in `docs/literature/review.md` covers the whole field; the documents
here go deeper on one gap at a time.

- **`literature-review/`**: G5 ("Caught on Tape" for crypto). Covers the equity template, the closest crypto
  work, a precise statement of the gap, and a feasibility MVP.
- **`TODO.md`**: open tasks, citations still to verify, and next research steps.

## Build

```sh
cd research/literature-review
tectonic -X compile main.tex      # or: latexmk -pdf main.tex
```

Uses only standard packages (booktabs, makecell, natbib, hyperref, enumitem). Builds without overfull boxes
under Tectonic 0.17 (Windows binary from the GitHub releases page; no TeX distribution needed).

## Regenerating the MVP tables

`literature-review/generated/` is written by the MVP and committed so the PDF builds without data.

```sh
uv run python -I -X utf8 scripts/g5_fetch_aggregates.py data          # Coin Metrics + Santiment, ~1 min
uv run python -I -X utf8 scripts/g5_fetch_blockchair.py data/raw/farside/btc_all.html data   # ~4 h
uv run python -I -X utf8 scripts/g5_mvp.py data research/literature-review/generated
uv run python -I -X utf8 scripts/g5_robustness.py data research/literature-review/generated   # ~1 min
uv run python -I -X utf8 scripts/g5c_fetch_bitb.py data          # Wayback + mempool.space, ~1 h, resumable
uv run python -I -X utf8 scripts/g5c_visibility.py data research/literature-review/generated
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
