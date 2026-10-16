<img src="assets/icon.svg" width="64" height="64" alt="">

# Onchain Institutional Activity Detection

Research on detecting institutional activity on public blockchains.

- **Literature map and gaps:** [`docs/literature/review.md`](docs/literature/review.md)
- **LaTeX deep-dives:** [`research/`](research/), starting with G5 (calibrating on-chain proxies against spot-ETF flows), plus a feasibility MVP in [`src/onchain_inst/g5/`](src/onchain_inst/g5/) and `scripts/g5_*.py`
- **Entity taxonomy:** [`src/onchain_inst/taxonomy.py`](src/onchain_inst/taxonomy.py), which separates principals (funds, MMs, ETFs, treasuries) from intermediaries (CEX, custodians)
- **Per-address features:** [`src/onchain_inst/features.py`](src/onchain_inst/features.py), covering size, round lots, business-hours timing, fee aggressiveness, counterparties and flow imbalance
- **Literature baselines:** [`src/onchain_inst/baselines.py`](src/onchain_inst/baselines.py), with the OECD $1M proxy and a hand-weighted behavioural score
- **Ground-truth labels:** [`data/labels/`](data/labels/)

## Setup

```sh
uv sync
uv run pytest
```

## Input format

`address_features` expects a transfer table matching `onchain_inst.TRANSFER_SCHEMA`:
`tx_hash, block_time (UTC), from_addr, to_addr, value_usd, priority_fee_gwei`.
