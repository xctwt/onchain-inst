<img src="assets/icon.svg" width="64" height="64" alt="">

# Caught on Chain?

Code and data for the paper **"Caught on Chain? Checking On-Chain Signals of Institutional Activity against
Bitcoin ETF Flows"** by [Team member 1] and [Team member 2] (CSCI 435 Research Track, 2026).
<!-- TODO(authors): fill in the team members' names. -->

The paper asks whether the daily money flows that US spot-bitcoin ETFs disclose leave a visible trace in
public Bitcoin blockchain data:

- Bitcoin leaving exchanges on the ETF trade day and the day after explains part of the daily ETF flow beyond
  prices, trading volume and the previous day's flow, and the match beats 500 time-shifted placebo runs.
  Unsigned transaction-size buckets explain nothing.
- For one fund, Bitwise BITB, which published its custody addresses, the whole reported flow shows up
  on-chain, almost all of it the next trading day.

Every table, figure and number in the paper is written by a script in this repository.

## Quick start (clean clone, a few minutes including install)

Needs Python 3.11 or newer (tested with 3.12.15) and either [uv](https://docs.astral.sh/uv/) (tested with
0.12.22) or pip.

```sh
git clone https://github.com/xctwt/onchain-inst.git
cd onchain-inst

uv sync                                                        # or: python -m venv .venv, activate it, pip install -r requirements.txt
uv run pytest                                                  # 14 unit tests
uv run python -I -X utf8 scripts/reproduce_all.py --check     # rebuild all outputs and compare with the committed ones
```

`--check` reruns the whole analysis from the committed data snapshot in a temporary folder and should print
`16 of 16 committed outputs reproduced byte-for-byte`. Without `--check`, the outputs are rewritten in
`research/literature-review/generated/`. With pip instead of uv, drop the `uv run` prefix.

Then build the PDF:

```sh
cd research/literature-review
tectonic -X compile main.tex       # Tectonic 0.17; or: latexmk -pdf main.tex; or upload the folder to Overleaf
```

## What runs where

| Step | Script | Writes |
|---|---|---|
| All-ETF test: exchange flows and size buckets vs. ETF flows, placebo and out-of-sample tests | `scripts/g5_mvp.py` | `tab_g5_signed`, `tab_g5_size`, `tab_g5_layer_c`, `g5_numbers.tex` |
| Robustness: in-kind rule change, per-fund results, settings, pre-trade event study | `scripts/g5_robustness.py` | `tab_g5_robust`, `tab_g5_pretrade`, `g5_robust_numbers.tex` |
| BITB custody tracking: holdings check, daily visibility, 4 pm ET alignment, missing-label simulation | `scripts/g5c_visibility.py` | `tab_g5c`, `tab_g5c_nav`, `g5c_numbers.tex` |
| Figures, drawn from the three `*_results.json` files | `scripts/g5_figures.py` | `fig_lag_profile.pdf`, `fig_bitb_holdings.pdf`, `fig_event_study.pdf` |
| All of the above, in order | `scripts/reproduce_all.py` | |

All outputs go to `research/literature-review/generated/`. The paper reads its numbers from the
`*_numbers.tex` macro files, so the text cannot drift from the tables.

Random seeds are fixed in the code: `20261016` for the placebo draws (`g5_mvp.py`) and the missing-label
simulation (`g5c_visibility.py`), and `20261120` for the event-study bootstrap (`g5_robustness.py`).

## Data

The analysis inputs used for the paper are committed in [`data/snapshot/`](data/snapshot/) (about 0.7 MB),
with their sources and retrieval date (October 16, 2026). The sample runs from January 11, 2024 to
October 15, 2026.

To download fresh data instead, run the fetch scripts (`scripts/g5_fetch_*.py`, `scripts/g5c_fetch_bitb.py`)
as described in [`research/README.md`](research/README.md), then pass `data` instead of `data/snapshot` to the
analysis scripts. Fresh data will not match the paper exactly: Santiment's free tier serves a window that
moves with the current date, and the Blockchair download takes about four hours.

## Repository layout

| Path | Contents |
|---|---|
| [`research/literature-review/`](research/literature-review/) | The paper (LaTeX, IEEE conference template) and its script-generated tables, figures and numbers |
| [`scripts/`](scripts/) | Data download (`g5_fetch_*`, `g5c_fetch_bitb.py`), analysis, figures, `reproduce_all.py` |
| [`src/onchain_inst/`](src/onchain_inst/) | Library code; the paper's analysis code is in `g5/` (Farside parser, size buckets, BITB reconstruction, regressions with Newey–West errors) |
| [`data/snapshot/`](data/snapshot/) | Committed analysis inputs for the paper |
| [`data/labels/`](data/labels/) | BITB custody addresses with source and validity dates |
| [`notebooks/`](notebooks/) | Exploratory analysis (not needed for the paper) |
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
| [IEEEtran](https://ctan.org/pkg/ieeetran) | paper template | LPPL 1.3 |

Exact versions are pinned in `uv.lock` and `requirements.txt`.

## License

- Code: [MIT](LICENSE).
- Paper text and figures in `research/`: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- `data/snapshot/` contains third-party data in reduced form for reproducing the paper; see its README for
  sources and terms. Address labels in `data/labels/` are compiled from the issuer's public disclosures.
