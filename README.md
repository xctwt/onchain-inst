Repository containing the code to reproduce figures/tables etc. from

  Caught on Chain? Checking On-Chain Signals of Institutional Activity against Bitcoin ETF Flows

  (CSCI 435 Research Track 2026)

Can we observe any 'footprint' of the US Spot Bitcoin ETF (SB-ETF) daily inflows/outflows in the public domain of the Bitcoin blockchain?

*   Known outflows from CEXes (centralised exchanges, on ETF day+1) are significantly (p<0.002) correlated with the SB-ETF flow, controlling for price, traded volume and flow(t-1). No correlation with published magnitude of un-signed txns.
*   For one SB-ETF (Bitwise:BITB) that has released their cold storage wallet addresses, ~100% of the ETF flow can be observed on-chain (primarily day+1).

All analysis is performed via the scripts in this repository. Input data (data/snapshot/) is ~700 KB and includes provenance & date-retrieved (16-Oct-2026). Data span 11-Jan-2024 to 15-Oct-2026.

## Quick start (clean clone, a few minutes including install)

Needs Python 3.11 or newer (tested with 3.12.15) and either [uv](https://docs.astral.sh/uv/) (tested with
0.12.22) or pip.

```sh
git clone https://github.com/xctwt/onchain-inst.git
cd onchain-inst

uv sync                                                        # or: python -m venv .venv, activate it, pip install -r requirements.txt
uv run pytest                                                  # 14 unit tests
uv run python -I -X utf8 scripts/reproduce_all.py --check     # rebuild all outputs and verify them
```

`--check` reruns the whole analysis from the committed data snapshot in a temporary folder, compares every
output with the checksums in `scripts/expected_outputs.sha256`, and should print
`16 of 16 outputs match the recorded checksums`. Without `--check`, the outputs are written to `outputs/`
(or to the folder given with `--out`). With pip instead of uv, drop the `uv run` prefix.

## What runs where

| Step | Script | Writes |
|---|---|---|
| All-ETF test: exchange flows and size buckets vs. ETF flows, placebo and out-of-sample tests | `scripts/g5_mvp.py` | `tab_g5_signed`, `tab_g5_size`, `tab_g5_layer_c`, `g5_numbers.tex` |
| Robustness: in-kind rule change, per-fund results, settings, pre-trade event study | `scripts/g5_robustness.py` | `tab_g5_robust`, `tab_g5_pretrade`, `g5_robust_numbers.tex` |
| BITB custody tracking: holdings check, daily visibility, 4 pm ET alignment, missing-label simulation | `scripts/g5c_visibility.py` | `tab_g5c`, `tab_g5c_nav`, `g5c_numbers.tex` |
| Figures, drawn from the three `*_results.json` files | `scripts/g5_figures.py` | `fig_lag_profile.pdf`, `fig_bitb_holdings.pdf`, `fig_event_study.pdf` |
| All of the above, in order | `scripts/reproduce_all.py` | |

All outputs go to `outputs/`: the tables as LaTeX, the numbers quoted in the paper as LaTeX macros
(`*_numbers.tex`), the full results as JSON, and the figures as PDF.

Random seeds are fixed in the code: `20261016` for the placebo draws (`g5_mvp.py`) and the missing-label
simulation (`g5c_visibility.py`), and `20261120` for the event-study bootstrap (`g5_robustness.py`).

## Data

To download fresh data instead, run the fetch scripts (`scripts/g5_fetch_*.py`, `scripts/g5c_fetch_bitb.py`)
as described in [`research/README.md`](research/README.md), then pass `data` instead of `data/snapshot` to the
analysis scripts. Fresh data will not match the paper exactly: Santiment's free tier serves a window that
moves with the current date, and the Blockchair download takes about four hours.

## Repository layout

| Path | Contents |
|---|---|
| [`scripts/`](scripts/) | Data download (`g5_fetch_*`, `g5c_fetch_bitb.py`), analysis, figures, `reproduce_all.py` and the output checksums |
| [`src/onchain_inst/`](src/onchain_inst/) | Library code; the paper's analysis code is in `g5/` (Farside parser, size buckets, BITB reconstruction, regressions with Newey–West errors) |
| [`data/snapshot/`](data/snapshot/) | Committed analysis inputs for the paper |
| [`data/labels/`](data/labels/) | BITB custody addresses with source and validity dates |
| [`notebooks/`](notebooks/) | `results_overview.ipynb`: the main results as tables and plots, read from `outputs/` (open with `uv run --with jupyter jupyter notebook notebooks/results_overview.ipynb`) |
| [`docs/literature/`](docs/literature/) | Broader literature notes |
| [`tests/`](tests/) | Unit tests (`uv run pytest`) |

## Reused software

The analysis code is our own. It depends on these libraries, used unmodified:

| Library | Use | License |
|---|---|---|
| [NumPy](https://numpy.org/) | regressions, bootstrap | BSD-3-Clause |
| [Polars](https://pola.rs/) | data frames | MIT |
| [Matplotlib](https://matplotlib.org/) | figures | Matplotlib License (PSF-based) |
| [pytest](https://pytest.org/) | tests | MIT |

Exact versions are pinned in `uv.lock` and `requirements.txt`.

## License

- Code: [MIT](LICENSE).
- `data/snapshot/` contains third-party data in reduced form for reproducing the paper; see its README for
  sources and terms. Address labels in `data/labels/` are compiled from the issuer's public disclosures.
