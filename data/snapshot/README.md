# Data snapshot used for the paper

These are the analysis inputs exactly as they were downloaded for the submitted version of the paper,
so every table, figure and number can be regenerated from a clean clone without any download:

```sh
uv run python -I -X utf8 scripts/reproduce_all.py --check
```

The fetch scripts in `scripts/` rebuild these files from the original sources. A fresh download will not
match byte-for-byte: Santiment's free tier only serves a window that moves with today's date, and
vendors revise past data.

| File | Contents | Source | Retrieved |
|---|---|---|---|
| `farside_flows.csv` | Daily net flows of each US spot-bitcoin ETF, US$ million (negative = outflow), Jan 11, 2024 to Oct 15, 2026 | Farside Investors, <https://farside.co.uk/bitcoin-etf-flow-all-data/>, parsed by `onchain_inst.g5.parse_farside` | 2026-10-16 |
| `interim/g5/coinmetrics.parquet` | Daily exchange inflow/outflow and exchange supply (BTC), reference price, reported spot volume, transaction and active-address counts | Coin Metrics Community API v4, <https://community-api.coinmetrics.io/v4> | 2026-10-16 |
| `interim/g5/santiment.parquet` | Daily exchange inflow/outflow, total transaction volume, and volume of transactions above $100k and $1M, Oct 17, 2025 to Sep 16, 2026 | Santiment GraphQL API (free tier), <https://api.santiment.net/graphql> | 2026-10-16 |
| `interim/g5/blockchair/*.parquet` | Per-day size-bucket summaries of all Bitcoin transactions for the 45 days around the 24 event days (not raw transactions) | Blockchair daily dumps, <https://gz.blockchair.com/bitcoin/transactions/>, summarized by `onchain_inst.g5.daily_size_buckets` | 2026-10-16 |
| `interim/g5/blockchair_event_days.csv` | The event days and their group (largest inflow, largest outflow, quiet) | derived from `farside_flows.csv` | 2026-10-16 |
| `interim/g5c/bitb_snapshots.parquet` | Bitwise BITB holdings and custody-address lists from 93 archived captures of the fund's website | Internet Archive Wayback Machine captures of <https://bitbetf.com/> | 2026-10-16 |
| `interim/g5c/bitb_deltas.parquet` | Every on-chain balance change of the 165 BITB custody addresses | Public Bitcoin blockchain via the mempool.space API, <https://mempool.space/docs/api> | 2026-10-16 |

The BITB address list itself is in [`../labels/bitb_custody.csv`](../labels/bitb_custody.csv).

Third-party data is included only in the reduced form needed to reproduce the paper, with attribution, for
non-commercial academic use. Check each provider's terms before reusing it for anything else.
