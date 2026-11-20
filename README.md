<img src="assets/icon.svg" width="64" height="64" alt="">

# Onchain Institutional Activity Detection

Research code and data for detecting institutional activity on public blockchains, and for checking
on-chain proxies of that activity against what institutions are known to have done.

## Paper

**Caught on Chain? Calibrating On-Chain Proxies of Institutional Activity against Disclosed Institutional Flows.**
[Student Name] and [Professor Name], 2026. arXiv: *forthcoming*.
<!-- TODO(author): fill in names and the arXiv link once assigned. -->

The paper reviews how equity-market research validated trade-size proxies against disclosed holdings,
surveys the closest crypto work, and runs a feasibility study on US spot-bitcoin ETFs:

- Exchange net outflows on the ETF trade date and the next day explain daily ETF creations beyond returns,
  volume and lagged flows, and the gain holds out of sample. Unsigned transaction-size buckets find nothing.
- For one fund (BITB), the custody addresses it disclosed show roughly all of its reported flow on-chain.

LaTeX source: [`research/literature-review/`](research/literature-review/). Build notes and the commands that
regenerate every table: [`research/README.md`](research/README.md).

## Repository layout

| Path | Contents |
|---|---|
| [`research/literature-review/`](research/literature-review/) | The paper (LaTeX). `generated/` holds the tables and numbers written by the scripts, committed so the PDF builds without data |
| [`scripts/`](scripts/) | Data download (`g5_fetch_*`, `g5c_fetch_bitb.py`) and analysis (`g5_mvp.py`, `g5_robustness.py`, `g5c_visibility.py`) |
| [`src/onchain_inst/`](src/onchain_inst/) | Library: entity taxonomy, per-address features, literature baselines, and the ETF-calibration code in `g5/` |
| [`data/labels/`](data/labels/) | Ground-truth address labels with sources and validity dates (e.g. BITB custody addresses) |
| [`docs/literature/review.md`](docs/literature/review.md) | Broader literature map and the full list of research gaps |
| [`tests/`](tests/) | Unit tests |

## Setup

```sh
uv sync
uv run pytest
```

## Reproducing the results

Raw vendor data (Farside, Blockchair, Coin Metrics, Santiment, mempool.space, SEC EDGAR) is not redistributed.
The fetch scripts download it into `data/raw/`, which is gitignored. See [`research/README.md`](research/README.md)
for the exact commands, run times, and free-tier limits. The full Blockchair event sample takes about four hours.

## Library input format

`address_features` expects a transfer table matching `onchain_inst.TRANSFER_SCHEMA`:
`tx_hash, block_time (UTC), from_addr, to_addr, value_usd, priority_fee_gwei`.

## Citation

See [`CITATION.cff`](CITATION.cff), or use GitHub's "Cite this repository" button.

## License

- Code: [MIT](LICENSE).
- Paper text and figures in `research/`: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- Address labels in `data/labels/` are compiled from public issuer disclosures; each row cites its source.
