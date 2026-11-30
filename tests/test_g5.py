from datetime import date, datetime, timezone

import polars as pl

from onchain_inst.g5 import bucket_labels, daily_size_buckets, parse_farside
from onchain_inst.g5.buckets import BLOCKCHAIR_COLUMNS, read_blockchair

FARSIDE = """<table><tr><th>Date</th><th>IBIT</th><th>GBTC</th><th>Total</th></tr>
<tr><td>11 Jan 2024</td><td>111.7</td><td>(95.1)</td><td>16.6</td></tr>
<tr><td>12 Jan 2024</td><td>1,386</td><td>-</td><td>1,386.0</td></tr>
<tr><td>Total</td><td>1,497.7</td><td>(95.1)</td><td>1,402.6</td></tr></table>"""


def test_parse_farside():
    f = parse_farside(FARSIDE)
    assert f["date"].to_list() == [date(2024, 1, 11), date(2024, 1, 12)]
    assert f["gbtc"].to_list() == [-95.1, None]
    assert f["total"].to_list() == [16.6, 1386.0]


def test_daily_size_buckets(tmp_path):
    rows = [  # time, is_coinbase, in, out, output_total (sats), output_total_usd, fee_usd, cdd
        ("2025-03-11 00:01:00", 1, 1, 2, 3e8, 250_000.0, 0.0, 0.0),        # coinbase: dropped
        ("2025-03-11 15:00:00", 0, 2, 1, 2e10, 20_000_000.0, 5.0, 100.0),   # 200 BTC, US session
        ("2025-03-11 03:00:00", 0, 1, 2, 1.5e5, 150.0, 1.0, 0.0),
        ("2025-03-11 16:00:00", 0, 1, 2, 6e6, 5_000.0, 1.0, 1.0),
    ]
    tsv = tmp_path / "d.tsv"
    lines = ["\t".join(BLOCKCHAIR_COLUMNS)] + ["\t".join(str(v) for v in r) for r in rows]
    tsv.write_text("\n".join(lines) + "\n")

    d = daily_size_buckets(read_blockchair(tsv)).row(0, named=True)
    small, big = bucket_labels()[0], bucket_labels()[4]
    assert (small, big) == ("0_10k", "10m_100m")
    assert d["n_tx"] == 3
    assert d["n_0_10k"] == 2 and d["usd_0_10k"] == 5_150.0 and d["usd_us_0_10k"] == 5_000.0
    assert d["n_10m_100m"] == 1 and d["usd_us_10m_100m"] == 20_000_000.0
    assert d["n_round_btc_10m_up"] == 1 and d["cdd_10m_up"] == 100.0
    assert d["n_100m_up"] == 0


def test_bucket_edges_are_left_closed():
    edges = [9_999.99, 10_000.0, 999_999.0, 1_000_000.0, 100_000_000.0, None]
    txs = pl.DataFrame({
        "time": [datetime(2025, 3, 11, 3, tzinfo=timezone.utc)] * len(edges),
        "is_coinbase": [0] * len(edges),
        "output_total": [1.0] * len(edges),
        "output_total_usd": edges,
        "cdd_total": [0.0] * len(edges),
    })
    d = daily_size_buckets(txs).row(0, named=True)
    assert [d[f"n_{b}"] for b in bucket_labels()] == [1, 1, 1, 1, 0, 1]  # the null row lands in no bucket
    assert d["n_tx"] == len(edges)


def test_hac_lincomb_matches_single_coefficient():
    import numpy as np

    from onchain_inst.g5.stats import ols_hac

    rng = np.random.default_rng(0)
    X = rng.normal(size=(300, 2))
    y = 1.0 + 0.5 * X[:, 0] + 0.25 * X[:, 1] + rng.normal(size=300)
    r = ols_hac(y, X, ["a", "b"], lags=3)
    est, se = r.lincomb({"a": 1.0})
    assert abs(est - r.beta[1]) < 1e-12 and abs(se - r.se[1]) < 1e-12
    est2, se2 = r.lincomb({"a": 1.0, "b": 1.0})
    assert abs(est2 - (r.beta[1] + r.beta[2])) < 1e-12 and se2 > 0


def test_table_labels_are_math_not_code_names():
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    from g5_mvp import controls_note, var_label

    assert var_label("netout_cm_t+1") == r"$\mathit{NetOut}^{\mathrm{CM}}_{t+1}$"
    assert var_label("netout_cm_t0") == r"$\mathit{NetOut}^{\mathrm{CM}}_{t}$"
    assert var_label("netout_san_t-1") == r"$\mathit{NetOut}^{\mathrm{San}}_{t-1}$"
    assert var_label("F_lag1") == r"$F_{t-1}$"
    note = controls_note(["F_lag1", "ret", "log_spot_vol"], ["F_lag1"])
    assert note.endswith(r"Not shown: $r_t$, $\log V_t$.")
    assert controls_note(["F_lag1"], []).endswith(r"$F_{t-1}$ (coefficients not shown).")


def test_load_farside_prefers_snapshot_csv(tmp_path):
    from onchain_inst.g5 import load_farside

    (tmp_path / "raw/farside").mkdir(parents=True)
    (tmp_path / "raw/farside/btc_all.html").write_text(FARSIDE)
    from_html = load_farside(tmp_path)
    from_html.write_csv(tmp_path / "farside_flows.csv")
    (tmp_path / "raw/farside/btc_all.html").unlink()  # the CSV alone must be enough
    from_csv = load_farside(tmp_path)
    assert from_csv.equals(from_html)
    assert from_csv.schema == from_html.schema
