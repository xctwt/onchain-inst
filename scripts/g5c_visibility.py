"""G5c pilot: how much of Bitwise BITB's reported flow is visible in its published custody addresses?

    uv run python -I -X utf8 scripts/g5c_visibility.py data research/literature-review/generated

Inputs come from scripts/g5c_fetch_bitb.py (addresses, snapshots, on-chain deltas), the Farside
flow table and Coin Metrics prices. The window is limited to the period in which the issuer
published addresses, since later addresses are unknown.

V1  Levels: on-chain balance of all listed addresses vs. reported "Bitcoin in Trust" on each
    snapshot's as-of date; also our chain balance vs. the issuer's own per-wallet balances.
V2  Flows: daily on-chain net flow (BTC) on BITB's Farside flow converted to BTC, lags -1..+3.
    The sum of the coefficients is the visibility share; before vs. after in-kind (29 Jul 2025).
V3  Timing: share of the cumulative response by lag, and cumulative flows over the window.
"""

import argparse
import json
import sys
from datetime import timedelta
from pathlib import Path

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))  # -I drops the script directory
from g5_mvp import IN_KIND  # noqa: E402

from onchain_inst.g5 import load_farside  # noqa: E402
from onchain_inst.g5.stats import ols_hac  # noqa: E402
from onchain_inst.g5.visibility import daily_fund_balance, trading_window_flows  # noqa: E402

LAGS = [-1, 0, 1, 2, 3]  # on-chain calendar day relative to the ETF trade day


def load(data_dir: Path):
    lab = data_dir / "labels/bitb_custody.csv"
    if not lab.exists():  # the committed snapshot uses the repository's own label file
        lab = Path(__file__).resolve().parents[1] / "data/labels/bitb_custody.csv"
    labels = pl.read_csv(lab, try_parse_dates=True)
    snaps = pl.read_parquet(data_dir / "interim/g5c/bitb_snapshots.parquet")
    deltas = pl.read_parquet(data_dir / "interim/g5c/bitb_deltas.parquet")
    flows = load_farside(data_dir)
    price = pl.read_parquet(data_dir / "interim/g5/coinmetrics.parquet").select("date", "PriceUSD")
    return labels, snaps, deltas, flows, price


def _balance_on(bal: pl.DataFrame, day) -> float:
    """End-of-day balance (UTC) on `day`, carried forward from the last day with activity."""
    b = bal.filter(pl.col("day") <= day)
    return float(b["balance_btc"][-1]) if b.height else 0.0


def levels(snaps: pl.DataFrame, bal: pl.DataFrame) -> pl.DataFrame:
    """Reported holdings vs. on-chain balance at the end of the as-of day and of the day after."""
    s = (snaps.filter(pl.col("btc_in_trust").is_not_null())
         .unique("holdings_asof", keep="last").sort("holdings_asof"))
    rows = []
    for r in s.select("holdings_asof", "btc_in_trust").iter_rows(named=True):
        d = r["holdings_asof"]
        rows.append({"asof": d, "reported": r["btc_in_trust"],
                     "onchain_eod": _balance_on(bal, d), "onchain_next": _balance_on(bal, d + timedelta(days=1))})
    return pl.DataFrame(rows).with_columns(
        gap_eod=pl.col("reported") - pl.col("onchain_eod"),
        gap_next=pl.col("reported") - pl.col("onchain_next"))


def wallet_check(snaps: pl.DataFrame, deltas: pl.DataFrame) -> pl.DataFrame:
    """Check the chain code against the issuer's own per-wallet balances.

    Those balances were refreshed at some point before the capture, so each snapshot is compared with
    our end-of-day balances of the same addresses 0-3 days earlier, and the best-matching day is kept.
    """
    per_addr = deltas.with_columns(day=pl.col("time").dt.date())
    rows = []
    listed = snaps.filter(pl.col("n_wallets") > 0, pl.col("wallets_asof").is_not_null()).unique("wallets_asof")
    for r in listed.select("wallets_asof", "wallets").iter_rows(named=True):
        ws = {w["address"]: w["balance"] for w in json.loads(r["wallets"]) if w["balance"] is not None}
        if not ws:
            continue
        best = None
        for k in range(4):
            ours = (per_addr.filter(pl.col("address").is_in(list(ws)), pl.col("day") <= r["wallets_asof"] - timedelta(days=k))
                    .group_by("address").agg(pl.col("delta_sat").sum() / 1e8))
            ours = dict(zip(ours["address"], ours["delta_sat"]))
            n_exact = sum(abs(ws[a] - ours.get(a, 0.0)) < 1e-6 for a in ws)
            if best is None or n_exact > best["n_exact"]:
                best = {"asof": r["wallets_asof"], "lag_days": k, "n_wallets": len(ws), "n_exact": n_exact,
                        "issuer_sum": sum(ws.values()), "ours_sum": sum(ours.get(a, 0.0) for a in ws)}
        rows.append(best)
    return pl.DataFrame(rows).sort("asof")


def v1_levels(snaps: pl.DataFrame, deltas: pl.DataFrame, bal: pl.DataFrame, start) -> dict:
    lv = levels(snaps, bal).filter(pl.col("asof") >= start)
    ck = wallet_check(snaps, deltas).filter(pl.col("asof") > start)
    ck = ck.with_columns(diff=pl.col("issuer_sum") - pl.col("ours_sum"))
    return {
        "n_dates": lv.height,
        "wallet_exact_share": float(ck["n_exact"].sum() / ck["n_wallets"].sum()),
        "wallet_snapshots_all_exact": int((ck["n_exact"] == ck["n_wallets"]).sum()),
        # reported holdings already include day-d creations that only reach custody on day d+1
        "share_dates_settle_next": float(((lv["gap_eod"].abs() >= 1) & (lv["gap_next"].abs() < 1)).mean()),
        "median_abs_gap_eod": float(lv["gap_eod"].abs().median()),
        "median_abs_gap_next": float(lv["gap_next"].abs().median()),
        "share_dates_within_1btc_next": float((lv["gap_next"].abs() < 1).mean()),
        "max_abs_gap_next": float(lv["gap_next"].abs().max()),
        "levels": lv.with_columns(pl.col("asof").cast(pl.Utf8)).to_dicts(),
        "wallet_check_n": ck.height,
        "wallet_check_max_abs_diff": float(ck["diff"].abs().max()) if ck.height else None,
        "wallet_check": ck.with_columns(pl.col("asof").cast(pl.Utf8)).to_dicts(),
    }


def flow_panel(flows: pl.DataFrame, price: pl.DataFrame, bal: pl.DataFrame, start, end) -> pl.DataFrame:
    f = (flows.filter(pl.col("total") != 0)  # exact 0 = US market holiday
         .select("date", "bitb").join(price, on="date", how="left")
         .with_columns(F=pl.col("bitb") * 1e6 / pl.col("PriceUSD"))  # BTC
         .filter(pl.col("date").is_between(start, end)))
    onchain = bal.select(pl.col("day").alias("date"), pl.col("flow_btc"))
    for k in LAGS:
        f = f.join(onchain.select(pl.col("date").dt.offset_by(f"{-k}d"), pl.col("flow_btc").alias(f"oc{k:+d}")),
                   on="date", how="left")
    return f.with_columns(pl.col(f"oc{k:+d}").fill_null(0.0) for k in LAGS)


def _visibility(p: pl.DataFrame) -> dict:
    """Regress each on-chain lag on F separately; sum of slopes = share of F that shows up on-chain."""
    d = p.drop_nulls("F")
    out = {"n": d.height, "by_lag": {}}
    total = 0.0
    for k in LAGS:
        r = ols_hac(d[f"oc{k:+d}"].to_numpy(), d.select("F").to_numpy(), ["F"], lags=5)
        out["by_lag"][f"{k:+d}"] = {"b": float(r.beta[1]), "t": float(r.t[1]), "r2": r.r2}
        total += float(r.beta[1]) if k >= 0 else 0.0
    out["share_t0_t3"] = total
    # window sums: flows of days t..t+3 against F_t, one regression (same estimand, one SE)
    win = d.with_columns(oc_win=pl.sum_horizontal([f"oc{k:+d}" for k in LAGS if k >= 0]))
    r = ols_hac(win["oc_win"].to_numpy(), win.select("F").to_numpy(), ["F"], lags=5)
    out["share_window"] = {"b": float(r.beta[1]), "t": float(r.t[1]), "r2": r.r2}
    return out


def v2_flows(p: pl.DataFrame) -> dict:
    res = {"full": _visibility(p)}
    if p.filter(pl.col("date") < IN_KIND).height > 40:
        res["pre_inkind"] = _visibility(p.filter(pl.col("date") < IN_KIND))
    if p.filter(pl.col("date") >= IN_KIND).height > 40:
        res["post_inkind"] = _visibility(p.filter(pl.col("date") >= IN_KIND))
    # big days only: is the share higher when flows are large (lumpy custody transfers)?
    q = p["F"].abs().quantile(0.8)
    res["big_days"] = _visibility(p.filter(pl.col("F").abs() >= q))
    res["big_day_threshold_btc"] = float(q)
    return res


def v3_cumulative(p: pl.DataFrame, bal: pl.DataFrame, start, end) -> dict:
    """Net reported flow over trading days start+1..end vs. the on-chain balance change over the same span.

    Both sides settle one day late, so the balance is read at the end of start+1 and end+1.
    """
    one = timedelta(days=1)
    return {"start": str(start), "end": str(end), "cum_reported_btc": float(p["F"].sum()),
            "cum_onchain_btc": _balance_on(bal, end + one) - _balance_on(bal, start + one),
            "corr_daily_t1": float(np.corrcoef(p["F"].to_numpy(), p["oc+1"].to_numpy())[0, 1])}


def v4_partial_labels(deltas: pl.DataFrame, flows: pl.DataFrame, price: pl.DataFrame, start, end,
                      shares=(0.1, 0.25, 0.5, 0.75), draws: int = 50, seed: int = 20261016) -> dict:
    """G5b on known labels: keep a random subset of addresses, as a vendor with partial coverage would.

    Moves between a kept and a dropped address now look like external flows, so missing labels add
    noise as well as losing flow.
    """
    rng = np.random.default_rng(seed)
    addrs = deltas["address"].unique().sort().to_list()
    out = {}
    for drop in shares:
        sh, r2 = [], []
        for _ in range(draws):
            keep = rng.choice(addrs, size=round(len(addrs) * (1 - drop)), replace=False).tolist()
            bal = daily_fund_balance(deltas.filter(pl.col("address").is_in(keep)))
            s = _visibility(flow_panel(flows, price, bal, start, end))["share_window"]
            sh.append(s["b"])
            r2.append(s["r2"])
        out[f"{drop:.2f}"] = {"share_mean": float(np.mean(sh)), "share_p10": float(np.quantile(sh, 0.1)),
                              "share_p90": float(np.quantile(sh, 0.9)), "r2_mean": float(np.mean(r2))}
    return out


V5_LAGS = [-1, 0, 1, 2, 3]  # trading-day offsets


def v5_nav_aligned(deltas: pl.DataFrame, flows: pl.DataFrame, price: pl.DataFrame, start, end) -> dict:
    """V5: trading-day windows at the 4 pm ET cutoff, per-lag and distributed-lag regressions.

    Per-lag: W_{i+k} on F_i (comparable to V2 but in trading days). Distributed lag: W_i on F_{i+1}, F_i,
    ..., F_{i-3} jointly, so autocorrelated flows are not double-counted; the sum of the F_i..F_{i-3}
    coefficients is the visibility share, with one HAC standard error. F_{i+1} is a placebo (future flow).
    """
    f = (flows.filter(pl.col("total") != 0).select("date", "bitb").join(price, on="date", how="left")
         .with_columns(F=pl.col("bitb") * 1e6 / pl.col("PriceUSD")).sort("date"))
    w = trading_window_flows(deltas, f["date"].to_list())
    p = f.join(w, on="date", how="left")
    for k in V5_LAGS:
        p = p.with_columns(pl.col("flow_btc").shift(-k).alias(f"W{k:+d}"), pl.col("F").shift(k).alias(f"F{-k:+d}"))
    p = p.filter(pl.col("date").is_between(start, end)).drop_nulls(
        ["F", *(f"W{k:+d}" for k in V5_LAGS), *(f"F{-k:+d}" for k in V5_LAGS)])

    out = {"n": p.height, "by_lag": {}}
    for k in V5_LAGS:
        r = ols_hac(p[f"W{k:+d}"].to_numpy(), p.select("F").to_numpy(), ["F"], lags=5)
        out["by_lag"][f"{k:+d}"] = {"b": float(r.beta[1]), "t": float(r.t[1]), "r2": r.r2}
    win = p.with_columns(W_win=pl.sum_horizontal([f"W{k:+d}" for k in V5_LAGS if k >= 0]))
    r = ols_hac(win["W_win"].to_numpy(), win.select("F").to_numpy(), ["F"], lags=5)
    out["share_window"] = {"b": float(r.beta[1]), "t": float(r.t[1]), "r2": r.r2}

    # distributed lag: on-chain window i on reported flows of trading days i+1 (placebo), i, ..., i-3
    xs = [f"F{-k:+d}" for k in V5_LAGS]  # F+1 (lead), F+0, F-1, F-2, F-3
    dl = ols_hac(p["W+0"].to_numpy(), p.select(xs).to_numpy(), xs, lags=5)
    share, se = dl.lincomb({x: 1.0 for x in xs if x != "F+1"})
    out["distributed_lag"] = {"r2": dl.r2, "share": share, "share_se": se, "share_t": share / se,
                              "coef": {nm: {"b": float(b), "t": float(t)} for nm, b, t in
                                       zip(dl.names, dl.beta, dl.t) if nm != "const"}}
    return out


# ---------------------------------------------------------------- latex

def tex_table(v1: dict, v2: dict) -> str:
    cols = [(k, nm) for k, nm in (("full", "Full window"), ("pre_inkind", "Cash creations"),
                                  ("post_inkind", "In-kind allowed"), ("big_days", "Largest 20\\% of days"))
            if k in v2]
    lines = [r"\begin{table*}[!t]\centering\small",
             r"\caption{Bitwise BITB custody tracking. Daily on-chain net flow into the issuer-published custody "
             r"addresses (BTC) on the fund's reported daily flow (Farside, converted to BTC), one regression per "
             r"on-chain day. Coefficients with Newey--West (5 lags) $t$-statistics. The visibility share is the "
             r"slope of the summed flow on days $t\ldots t+3$.}\label{tab:g5c}",
             r"\begin{tabular}{l" + "c" * len(cols) + "}", r"\toprule",
             " & " + " & ".join(rf"\makecell{{{nm}}}" for _, nm in cols) + r" \\", r"\midrule"]
    for k in LAGS:
        lag = f"{k:+d}"
        lines.append(rf"On-chain day $t{lag if k else ''}$ & "
                     + " & ".join(f"{v2[c]['by_lag'][lag]['b']:.3f}" for c, _ in cols) + r" \\")
        lines.append(" & " + " & ".join(f"({v2[c]['by_lag'][lag]['t']:.2f})" for c, _ in cols) + r" \\[2pt]")
    lines += [r"\midrule",
              r"Visibility share, days $t\ldots t+3$ & "
              + " & ".join(f"{v2[c]['share_window']['b']:.3f}" for c, _ in cols) + r" \\",
              " & " + " & ".join(f"({v2[c]['share_window']['t']:.2f})" for c, _ in cols) + r" \\",
              r"$R^2$ & " + " & ".join(f"{v2[c]['share_window']['r2']:.3f}" for c, _ in cols) + r" \\",
              r"Trading days & " + " & ".join(str(v2[c]["n"]) for c, _ in cols) + r" \\",
              r"\bottomrule", r"\end{tabular}", r"\end{table*}"]
    return "\n".join(lines) + "\n"


def tex_table_v5(v2: dict, v5: dict) -> str:
    """Calendar-day (UTC) alignment vs. 4 pm ET trading-day windows, plus the distributed-lag fit."""
    cal, nav, dl = v2["full"], v5, v5["distributed_lag"]
    lines = [r"\begin{table*}[!t]\centering\small",
             r"\caption{BITB visibility under two time alignments. Left: on-chain flow on UTC calendar day $t+k$ "
             r"(Table~\ref{tab:g5c}). Right: on-chain flow in the trading-day window ending at 4 pm ET on trading "
             r"day $t+k$ (weekends and holidays roll into the next window). Each row is a separate regression on the "
             r"fund's reported flow $F_t$ (BTC); the window share sums days $t\ldots t+3$. The distributed-lag panel "
             r"regresses the window-$t$ flow on $F_{t+1},F_t,\ldots,F_{t-3}$ jointly; its visibility share is the sum "
             r"of the $F_t\ldots F_{t-3}$ coefficients and $F_{t+1}$ is a placebo. Newey--West (5 lags) $t$-statistics "
             r"in parentheses.}\label{tab:g5c-nav}",
             r"\begin{tabular}{lcccc}", r"\toprule",
             r" & \multicolumn{2}{c}{UTC calendar days} & \multicolumn{2}{c}{4 pm ET trading windows} \\",
             r"\cmidrule(lr){2-3}\cmidrule(lr){4-5}",
             r"Day & slope ($t$) & $R^2$ & slope ($t$) & $R^2$ \\", r"\midrule"]
    for k in LAGS:
        a, b = cal["by_lag"][f"{k:+d}"], nav["by_lag"][f"{k:+d}"]
        lines.append(rf"$t{k:+d}$".replace("+0", "") + f" & {a['b']:.3f} ({a['t']:.2f}) & {a['r2']:.3f} & "
                     f"{b['b']:.3f} ({b['t']:.2f}) & {b['r2']:.3f}" + r" \\")
    a, b = cal["share_window"], nav["share_window"]
    lines += [r"\midrule",
              rf"Window share, $t\ldots t+3$ & {a['b']:.3f} ({a['t']:.2f}) & {a['r2']:.3f} & "
              rf"{b['b']:.3f} ({b['t']:.2f}) & {b['r2']:.3f} \\",
              rf"Trading days & \multicolumn{{2}}{{c}}{{{cal['n']}}} & \multicolumn{{2}}{{c}}{{{nav['n']}}} \\",
              r"\midrule",
              r"\multicolumn{5}{l}{\emph{Distributed lag, 4 pm ET windows}} \\"]
    for x, nm in (("F+1", r"$F_{t+1}$ (placebo)"), ("F+0", r"$F_t$"), ("F-1", r"$F_{t-1}$"),
                  ("F-2", r"$F_{t-2}$"), ("F-3", r"$F_{t-3}$")):
        c = dl["coef"][x]
        lines.append(rf"{nm} & & & {c['b']:.3f} ({c['t']:.2f}) & \\")
    lines += [rf"Visibility share (sum) & & & {dl['share']:.3f} ({dl['share_t']:.2f}) & {dl['r2']:.3f} \\",
              r"\bottomrule", r"\end{tabular}", r"\end{table*}"]
    return "\n".join(lines) + "\n"


def tex_macros(v1: dict, v2: dict, v3: dict, v4: dict, n_addr: int, n_snap: int, v5: dict) -> str:
    m = {"gcNAddr": str(n_addr), "gcNSnap": str(n_snap), "gcNLevels": str(v1["n_dates"]),
         "gcGapEod": f"{v1['median_abs_gap_eod']:.1f}", "gcGapNext": f"{v1['median_abs_gap_next']:.1f}",
         "gcWithinOne": f"{100 * v1['share_dates_within_1btc_next']:.0f}",
         "gcMaxGap": f"{v1['max_abs_gap_next']:,.0f}".replace(",", "{,}"),
         "gcStart": v3["start"], "gcEnd": v3["end"],
         "gcCumRep": f"{v3['cum_reported_btc']:,.0f}".replace(",", "{,}"),
         "gcCumOc": f"{v3['cum_onchain_btc']:,.0f}".replace(",", "{,}"),
         "gcShare": f"{v2['full']['share_window']['b']:.2f}", "gcShareT": f"{v2['full']['share_window']['t']:.1f}",
         "gcBigShare": f"{v2['big_days']['share_window']['b']:.2f}",
         "gcWalletN": str(v1["wallet_check_n"]), "gcWalletAll": str(v1["wallet_snapshots_all_exact"]),
         "gcWalletExact": f"{100 * v1['wallet_exact_share']:.1f}",
         "gcSettleNext": f"{100 * v1['share_dates_settle_next']:.0f}",
         "gcCumPct": f"{100 * v3['cum_onchain_btc'] / v3['cum_reported_btc']:.1f}",
         "gcCorr": f"{v3['corr_daily_t1']:.2f}", "gcNDays": str(v2["full"]["n"])}
    m["gcFullRsq"] = f"{v2['full']['share_window']['r2']:.2f}"
    for drop, tag in (("0.25", "Quarter"), ("0.50", "Half"), ("0.75", "ThreeQ")):
        r = v4[drop]
        m |= {f"gcDrop{tag}Share": f"{r['share_mean']:.2f}", f"gcDrop{tag}Lo": f"{r['share_p10']:.2f}",
              f"gcDrop{tag}Hi": f"{r['share_p90']:.2f}", f"gcDrop{tag}Rsq": f"{r['r2_mean']:.2f}"}
    for k, nm in ((-1, "Lag"), (0, "Zero"), (1, "One"), (2, "Two"), (3, "Three")):
        m[f"gcB{nm}"] = f"{v2['full']['by_lag'][f'{k:+d}']['b']:.2f}"
    for k, tag in (("pre_inkind", "Pre"), ("post_inkind", "Post")):
        if k in v2:
            s = v2[k]["share_window"]
            m |= {f"gc{tag}Share": f"{s['b']:.2f}", f"gc{tag}ShareSE": f"{s['b'] / s['t']:.2f}",
                  f"gc{tag}N": str(v2[k]["n"]),
                  f"gc{tag}BZero": f"{v2[k]['by_lag']['+0']['b']:.2f}",
                  f"gc{tag}BOne": f"{v2[k]['by_lag']['+1']['b']:.2f}", f"gc{tag}TOne": f"{v2[k]['by_lag']['+1']['t']:.1f}",
                  f"gc{tag}BTwo": f"{v2[k]['by_lag']['+2']['b']:.2f}"}
    dl = v5["distributed_lag"]
    m |= {"gcCalOneRsq": f"{v2['full']['by_lag']['+1']['r2']:.2f}",
          "gcNavN": str(v5["n"]),
          "gcNavOne": f"{v5['by_lag']['+1']['b']:.2f}", "gcNavOneRsq": f"{v5['by_lag']['+1']['r2']:.2f}",
          "gcNavShare": f"{v5['share_window']['b']:.2f}", "gcNavShareT": f"{v5['share_window']['t']:.1f}",
          "gcNavRsq": f"{v5['share_window']['r2']:.2f}",
          "gcDlShare": f"{dl['share']:.2f}", "gcDlShareSE": f"{dl['share_se']:.2f}", "gcDlRsq": f"{dl['r2']:.2f}",
          "gcDlLeadB": f"{dl['coef']['F+1']['b']:.2f}", "gcDlLeadT": f"{dl['coef']['F+1']['t']:.2f}",
          "gcDlZeroB": f"{dl['coef']['F+0']['b']:.2f}", "gcDlOneB": f"{dl['coef']['F-1']['b']:.2f}"}
    return "% generated by scripts/g5c_visibility.py; do not edit\n" + "".join(
        rf"\newcommand{{\{k}}}{{{v}}}" + "\n" for k, v in m.items())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data_dir", type=Path)
    ap.add_argument("out_dir", type=Path)
    args = ap.parse_args()

    labels, snaps, deltas, flows, price = load(args.data_dir)
    bal = daily_fund_balance(deltas)
    # Start once the published addresses hold the whole fund: before mid-February 2024 the coins sat in
    # earlier, never-published addresses, and moving them in would look like a huge inflow.
    lv = levels(snaps, bal)
    start = lv.filter(pl.col("gap_next").abs() < 1)["asof"].min()
    end = snaps.filter(pl.col("n_wallets") > 0)["wallets_asof"].drop_nulls().max()

    v1 = v1_levels(snaps, deltas, bal, start)
    p = flow_panel(flows, price, bal, start + timedelta(days=1), end)
    v2 = v2_flows(p)
    v3 = v3_cumulative(p, bal, start, end)
    v4 = v4_partial_labels(deltas, flows, price, start + timedelta(days=1), end)
    v5 = v5_nav_aligned(deltas, flows, price, start + timedelta(days=1), end)
    res = {"n_addresses": labels.height, "n_snapshots": snaps.height, "V1_levels": v1, "V2_flows": v2, "V3": v3,
           "V4_partial_labels": v4, "V5_nav_aligned": v5}
    (args.out_dir / "g5c_results.json").write_text(json.dumps(res, indent=2, default=str))
    (args.out_dir / "tab_g5c.tex").write_text(tex_table(v1, v2))
    (args.out_dir / "tab_g5c_nav.tex").write_text(tex_table_v5(v2, v5))
    (args.out_dir / "g5c_numbers.tex").write_text(tex_macros(v1, v2, v3, v4, labels.height, snaps.height, v5))

    print(f"window {start}..{end}; {labels.height} addresses, {snaps.height} snapshots")
    print(f"V1 levels n={v1['n_dates']} median|gap| eod={v1['median_abs_gap_eod']:.2f} next={v1['median_abs_gap_next']:.2f} "
          f"within1={v1['share_dates_within_1btc_next']:.2f} max={v1['max_abs_gap_next']:.1f}; "
          f"wallet check n={v1['wallet_check_n']} exact wallets={v1['wallet_exact_share']:.3f} "
          f"all-exact snapshots={v1['wallet_snapshots_all_exact']}")
    for k, r in v2.items():
        if isinstance(r, dict):
            print(f"V2 {k:<12} n={r['n']} share(t..t+3)={r['share_window']['b']:+.3f} (t={r['share_window']['t']:.1f}) "
                  + " ".join(f"{lag}:{c['b']:+.2f}({c['t']:+.1f})" for lag, c in r["by_lag"].items()))
    print(f"V3 cum reported={v3['cum_reported_btc']:.0f} cum onchain={v3['cum_onchain_btc']:.0f} corr(F, oc+1)={v3['corr_daily_t1']:.2f}")
    for drop, r in v4.items():
        print(f"V4 drop {drop}: share mean={r['share_mean']:.3f} [p10 {r['share_p10']:.3f}, p90 {r['share_p90']:.3f}] "
              f"R2 mean={r['r2_mean']:.3f}")
    dl = v5["distributed_lag"]
    print(f"V5 NAV windows n={v5['n']} share(t..t+3)={v5['share_window']['b']:+.3f} (t={v5['share_window']['t']:.1f}) "
          f"R2={v5['share_window']['r2']:.3f} [calendar R2={v2['full']['share_window']['r2']:.3f}] "
          + " ".join(f"{lag}:{c['b']:+.2f}({c['t']:+.1f}) R2={c['r2']:.2f}" for lag, c in v5["by_lag"].items()))
    print(f"V5 distributed lag share={dl['share']:.3f} se={dl['share_se']:.3f} R2={dl['r2']:.3f} "
          + " ".join(f"{k}:{c['b']:+.3f}({c['t']:+.1f})" for k, c in dl["coef"].items()))


if __name__ == "__main__":
    main()
