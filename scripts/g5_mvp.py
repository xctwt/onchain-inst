"""G5 feasibility MVP: do on-chain flows track disclosed institutional (spot-ETF) flows?

Target: daily net creations of all US spot-BTC ETFs (Farside, converted to BTC), trading day t.
On-chain regressors are measured on calendar day t+k, because the issuer buys at the day-t NAV and
the custodian moves coins once the creation settles.

Layer A  (2024-01 .. 2026-10): exchange net outflow from CoinMetrics' exchange labels.
Layer B  (2025-10 .. 2026-09): Santiment exchange flows (a second vendor's labels) and
         Santiment transaction volume by size (>=$1M, $100k-1M, <$100k): the CRS size buckets.
Layer C  (event sample):       our own size buckets from Blockchair dumps, if downloaded.

Every test asks whether on-chain data adds explanatory power *beyond* what returns, spot volume
and yesterday's flow already explain, since ETF flows chase returns and on-chain activity rises
with volatility. Placebo p-values come from circularly shifting the on-chain series.

    uv run python -I -X utf8 scripts/g5_mvp.py data research/literature-review/generated
"""

import argparse
import json
from datetime import date
from pathlib import Path

import numpy as np
import polars as pl

from onchain_inst.g5 import parse_farside
from onchain_inst.g5.stats import ols_hac, oos_r2

LEADS = [-1, 0, 1, 2]  # on-chain day relative to the ETF trade day
IN_KIND = date(2025, 7, 29)  # SEC order permitting in-kind creations/redemptions (release 2025-101)
CONTROLS = ["F_lag1", "ret", "ret_lag1", "ret_lag2", "absret", "log_spot_vol"]
ABS_CONTROLS = ["absF_lag1", "absret", "absret_lag1", "log_spot_vol"]
N_PLACEBO = 500
RNG = np.random.default_rng(20261016)


# ---------------------------------------------------------------- panel

def load_daily(data_dir: Path) -> pl.DataFrame:
    """Calendar-day on-chain and market series."""
    cm = pl.read_parquet(data_dir / "interim/g5/coinmetrics.parquet").sort("date").select(
        "date", "PriceUSD",
        ret=pl.col("PriceUSD").log().diff(),
        log_spot_vol=pl.col("volume_reported_spot_usd_1d").log(),
        netout_cm=(pl.col("FlowOutExNtv") - pl.col("FlowInExNtv")) / 1e3,  # thousand BTC
    )
    san_path = data_dir / "interim/g5/santiment.parquet"
    if san_path.exists():
        s = pl.read_parquet(san_path)
        s = s.select(
            "date",
            netout_san=(pl.col("exchange_outflow") - pl.col("exchange_inflow")) / 1e3,
            logv_1m_up=pl.col("whale_transaction_volume_1m_usd_to_inf").log(),
            logv_100k_1m=(pl.col("whale_transaction_volume_100k_usd_to_inf")
                          - pl.col("whale_transaction_volume_1m_usd_to_inf")).log(),
            logv_0_100k=(pl.col("transaction_volume_usd")
                         - pl.col("whale_transaction_volume_100k_usd_to_inf")).log(),
        )
        cm = cm.join(s, on="date", how="left")
    return cm


def build_panel(data_dir: Path, onchain: list[str], flow: str = "total") -> pl.DataFrame:
    """One row per US trading day; `flow` is a Farside column (all funds, or one ticker)."""
    flows = parse_farside((data_dir / "raw/farside/btc_all.html").read_text(encoding="utf8", errors="ignore"))
    daily = load_daily(data_dir)
    p = (flows.filter(pl.col("total") != 0).select("date", flow)  # exact 0 = US market holiday
         .join(daily, on="date", how="left")
         .with_columns(F=pl.col(flow) * 1e6 / pl.col("PriceUSD") / 1e3)  # thousand BTC
         .with_columns(F_lag1=pl.col("F").shift(1), absret=pl.col("ret").abs()))
    lagged = daily.select("date", ret_lag1=pl.col("ret").shift(1), ret_lag2=pl.col("ret").shift(2))
    p = p.join(lagged, on="date", how="left").with_columns(
        absF=pl.col("F").abs(), absF_lag1=pl.col("F_lag1").abs(), absret_lag1=pl.col("ret_lag1").abs())
    for x in onchain:
        for k in LEADS:
            shifted = daily.select(pl.col("date").dt.offset_by(f"{-k}d"), pl.col(x).alias(_lead(x, k)))
            p = p.join(shifted, on="date", how="left")
    return p


def _lead(x: str, k: int) -> str:
    return f"{x}_t{k:+d}".replace("+0", "0")


# ---------------------------------------------------------------- tests

def incremental(p: pl.DataFrame, y: str, controls: list[str], extra: list[str], lags: int = 5) -> dict:
    """Fit y ~ controls and y ~ controls + extra on a common sample; placebo by circular shifts."""
    d = p.drop_nulls([y, *controls, *extra])
    Y, C, E = d[y].to_numpy(), d.select(controls).to_numpy(), d.select(extra).to_numpy()
    base = ols_hac(Y, C, controls, lags)
    full = ols_hac(Y, np.column_stack([C, E]), [*controls, *extra], lags)
    gain = full.r2 - base.r2
    n = len(Y)
    placebo = []
    for _ in range(N_PLACEBO):  # shift by >= 30 days so the true alignment is never reproduced
        s = int(RNG.integers(30, n - 30))
        placebo.append(ols_hac(Y, np.column_stack([C, np.roll(E, s, axis=0)]), []).r2 - base.r2)
    return {
        "n": n, "start": str(d["date"].min()), "end": str(d["date"].max()),
        "r2_base": base.r2, "r2_full": full.r2, "delta_r2": gain,
        "placebo_p": float((np.array(placebo) >= gain).mean()),
        "placebo_p95": float(np.quantile(placebo, 0.95)),
        "coef": {nm: {"b": float(b), "t": float(t)} for nm, b, t in zip(full.names, full.beta, full.t)},
    }


def out_of_sample(p: pl.DataFrame, y: str, controls: list[str], extra: list[str], split: date) -> dict:
    d = p.drop_nulls([y, *controls, *extra])
    tr, te = d.filter(pl.col("date") < split), d.filter(pl.col("date") >= split)
    yt, ye = tr[y].to_numpy(), te[y].to_numpy()
    base = ols_hac(yt, tr.select(controls).to_numpy(), controls)
    full = ols_hac(yt, tr.select([*controls, *extra]).to_numpy(), [*controls, *extra])
    pb, pf = base.predict(te.select(controls).to_numpy()), full.predict(te.select([*controls, *extra]).to_numpy())
    return {"split": str(split), "n_train": tr.height, "n_test": te.height,
            "oos_r2_base_vs_mean": oos_r2(ye, pb, np.full_like(ye, yt.mean())),
            "oos_r2_full_vs_base": oos_r2(ye, pf, pb)}


def by_year(p: pl.DataFrame, y: str, controls: list[str], extra: list[str]) -> dict:
    out = {}
    for yr in sorted(p["date"].dt.year().unique().to_list()):
        sub = p.filter(pl.col("date").dt.year() == yr)
        d = sub.drop_nulls([y, *controls, *extra])
        if d.height < 60:
            continue
        r = ols_hac(d[y].to_numpy(), d.select([*controls, *extra]).to_numpy(), [*controls, *extra])
        base = ols_hac(d[y].to_numpy(), d.select(controls).to_numpy(), controls)
        out[yr] = {"n": d.height, "delta_r2": r.r2 - base.r2,
                   **{nm: {"b": float(b), "t": float(t)} for nm, b, t in zip(r.names, r.beta, r.t) if nm in extra}}
    return out


def layer_c(data_dir: Path) -> dict | None:
    """Event sample: are large-bucket shares higher on big-flow days than on quiet days?"""
    files = sorted((data_dir / "interim/g5/blockchair").glob("*.parquet"))
    if not files:
        return None
    b = pl.concat([pl.read_parquet(f) for f in files], how="diagonal")
    big = ["10m_100m", "100m_up"]
    b = b.with_columns(
        share_usd_10m_up=pl.sum_horizontal([f"usd_{k}" for k in big]) / pl.col("usd_total"),
        share_usd_1m_10m=pl.col("usd_1m_10m") / pl.col("usd_total"),
        log_n_10m_up=pl.sum_horizontal([f"n_{k}" for k in big]).log(),
        us_share_10m_up=pl.sum_horizontal([f"usd_us_{k}" for k in big]) / pl.sum_horizontal([f"usd_{k}" for k in big]),
        round_share_10m_up=pl.col("n_round_btc_10m_up") / pl.sum_horizontal([f"n_{k}" for k in big]),
    )
    events = pl.read_csv(data_dir / "interim/g5/blockchair_event_days.csv", try_parse_dates=True)
    metrics = ["share_usd_10m_up", "share_usd_1m_10m", "log_n_10m_up", "us_share_10m_up", "round_share_10m_up"]
    out = {"n_days": b.height}
    for k in (0, 1):
        e = events.with_columns(day=pl.col("date").dt.offset_by(f"{k}d")).join(b, on="day", how="inner")
        res = {"n": {g: int((e["group"] == g).sum()) for g in ("inflow", "outflow", "quiet")}}
        for m in metrics:
            means = {g: float(e.filter(pl.col("group") == g)[m].mean() or np.nan) for g in ("inflow", "outflow", "quiet")}
            res[m] = {**means,
                      "p_big_vs_quiet": _perm_p(e, m, ("inflow", "outflow"), ("quiet",)),
                      "p_in_vs_out": _perm_p(e, m, ("inflow",), ("outflow",))}
        out[f"t{k:+d}"] = res
    return out


def _perm_p(e: pl.DataFrame, m: str, a: tuple, b: tuple, n: int = 5000) -> float:
    d = e.filter(pl.col("group").is_in([*a, *b])).drop_nulls(m)
    x, ga = d[m].to_numpy(), d["group"].is_in(list(a)).to_numpy()
    if ga.sum() < 3 or (~ga).sum() < 3:
        return float("nan")
    obs = abs(x[ga].mean() - x[~ga].mean())
    perm = [abs(x[s].mean() - x[~s].mean()) for s in (RNG.permutation(ga) for _ in range(n))]
    return float((np.array(perm) >= obs).mean())


# ---------------------------------------------------------------- latex

def _fmt_p(p: float) -> str:
    return f"$<${1 / N_PLACEBO:.3f}" if p == 0 else f"{p:.3f}"


_BASE_LABELS = {
    "F_lag1": r"$F_{t-1}$", "absF_lag1": r"$|F_{t-1}|$", "ret": r"$r_t$", "ret_lag1": r"$r_{t-1}$",
    "ret_lag2": r"$r_{t-2}$", "ret_lag3": r"$r_{t-3}$", "absret": r"$|r_t|$", "absret_lag1": r"$|r_{t-1}|$",
    "absret_lag2": r"$|r_{t-2}|$", "log_spot_vol": r"$\log V_t$", "log_spot_vol_lag1": r"$\log V_{t-1}$",
}
_ONCHAIN_LABELS = {"netout_cm": r"\mathit{NetOut}^{\mathrm{CM}}", "netout_san": r"\mathit{NetOut}^{\mathrm{San}}",
                   "logv_1m_up": r"\log\mathit{Vol}^{>\$1\mathrm{M}}",
                   "logv_100k_1m": r"\log\mathit{Vol}^{\$100\mathrm{k}\text{--}1\mathrm{M}}",
                   "logv_0_100k": r"\log\mathit{Vol}^{<\$100\mathrm{k}}"}


def var_label(v: str) -> str:
    """Printable math label for a regressor name such as `netout_cm_t+1` or `ret_lag1`."""
    if v in _BASE_LABELS:
        return _BASE_LABELS[v]
    for stem, sym in _ONCHAIN_LABELS.items():
        if v.startswith(stem + "_t"):
            k = v[len(stem) + 2:] or "0"
            return rf"${sym}_{{t{'' if k == '0' else k}}}$"
    return rf"\texttt{{{v.replace('_', r'\_')}}}"


def controls_note(controls: list[str], shown: list[str]) -> str:
    """Sentence listing every control, flagging the ones the table does not print."""
    hidden = [c for c in controls if c not in shown]
    s = "All regressions include a constant and the controls " + ", ".join(var_label(c) for c in controls)
    if len(hidden) == len(controls):
        return s + " (coefficients not shown)."
    s += "."
    if hidden:
        s += " Not shown: " + ", ".join(var_label(c) for c in hidden) + "."
    return s


def tex_incremental(rows: list[tuple[str, dict]], show: list[str], label: str, caption: str) -> str:
    cols = "l" + "c" * len(rows)
    env = "table*" if len(rows) > 2 else "table"  # wide tables span both IEEE columns
    lines = [rf"\begin{{{env}}}[!t]\centering\small", rf"\caption{{{caption}}}\label{{{label}}}",
             rf"\begin{{tabular}}{{{cols}}}", r"\toprule",
             " & " + " & ".join(rf"\makecell{{{name}}}" for name, _ in rows) + r" \\", r"\midrule"]
    for v in show:  # coefficient, with its t-statistic on the row below
        b = [f"{r['coef'][v]['b']:.3f}" if v in r["coef"] else "" for _, r in rows]
        t = [f"({r['coef'][v]['t']:.2f})" if v in r["coef"] else "" for _, r in rows]
        lines.append(var_label(v) + " & " + " & ".join(b) + r" \\")
        lines.append(" & " + " & ".join(t) + r" \\[2pt]")
    lines.append(r"\midrule")
    for key, nm, f in (("n", "$N$", "{:d}"), ("r2_base", "$R^2$ controls only", "{:.3f}"),
                       ("r2_full", "$R^2$ with on-chain", "{:.3f}"), ("delta_r2", r"$\Delta R^2$", "{:.3f}"),
                       ("placebo_p95", r"placebo 95th pct.\ of $\Delta R^2$", "{:.3f}"),
                       ("placebo_p", "placebo $p$", "{:.3f}")):
        lines.append(nm + " & " + " & ".join(_fmt_p(r[key]) if key == "placebo_p" else f.format(r[key])
                                             for _, r in rows) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}", rf"\end{{{env}}}"]
    return "\n".join(lines) + "\n"


def tex_layer_c(c: dict) -> str:
    names = {"share_usd_10m_up": r"USD share of txs $\geq$\$10M", "share_usd_1m_10m": r"USD share, \$1M--10M",
             "log_n_10m_up": r"log count of txs $\geq$\$10M", "us_share_10m_up": r"US-session share of $\geq$\$10M USD",
             "round_share_10m_up": r"whole-BTC share of $\geq$\$10M txs"}
    lines = [r"\begin{table*}[!t]\centering\small",
             r"\caption{Layer C: Blockchair size buckets on extreme-flow and quiet ETF days. "
             r"Group means; $p$-values from 5{,}000 label permutations.}\label{tab:g5-layer-c}",
             r"\begin{tabular}{llccccc}", r"\toprule",
             r"Day & Metric & Inflow & Outflow & Quiet & $p$ (big vs.\ quiet) & $p$ (in vs.\ out) \\", r"\midrule"]
    for k in ("t+0", "t+1"):
        r = c[k]
        lines.append(rf"\multicolumn{{7}}{{l}}{{\emph{{On-chain day ${k.replace('+0', '')}$; "
                     rf"$n$ = {r['n']['inflow']}/{r['n']['outflow']}/{r['n']['quiet']}}}}} \\")
        for m, nm in names.items():
            v = r[m]
            lines.append(f" & {nm} & {v['inflow']:.3f} & {v['outflow']:.3f} & {v['quiet']:.3f} & "
                         f"{v['p_big_vs_quiet']:.3f} & {v['p_in_vs_out']:.3f}" + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table*}"]
    return "\n".join(lines) + "\n"


def tex_macros(res: dict) -> str:
    """Numbers quoted in the prose, so the text cannot drift from the tables on a rerun."""
    m = {}
    for key, tag in (("A_full_cm", "Full"), ("A_pre_inkind", "Pre"), ("A_post_inkind", "Post"),
                     ("B_cm_same_window", "BCm"), ("B_san", "BSan"), ("B_size_abs", "Size")):
        r = res[key]
        m |= {f"g{tag}N": f"{r['n']:,}".replace(",", "{,}"), f"g{tag}RBase": f"{r['r2_base']:.3f}",
              f"g{tag}RFull": f"{r['r2_full']:.3f}", f"g{tag}DR": f"{r['delta_r2']:.3f}",
              f"g{tag}PNF": f"{r['placebo_p95']:.3f}",
              # share of the variance the controls leave unexplained that on-chain data pick up
              f"g{tag}Resid": f"{100 * r['delta_r2'] / (1 - r['r2_base']):.1f}",
              f"g{tag}P": f"$p<{1 / N_PLACEBO:.3f}$" if r["placebo_p"] == 0 else f"$p={r['placebo_p']:.3f}$"}
    for k, tag in ((-1, "Lag"), (0, "Zero"), (1, "One"), (2, "Two")):
        c = res["A_full_cm"]["coef"][_lead("netout_cm", k)]
        m |= {f"gFullB{tag}": f"{c['b']:.3f}", f"gFullT{tag}": f"{c['t']:.2f}"}
    m["gOosR"] = f"{res['A_oos_cm']['oos_r2_full_vs_base']:.3f}"
    m["gOosSplit"] = res["A_oos_cm"]["split"]
    m["gOosNTest"] = str(res["A_oos_cm"]["n_test"])
    for yr, r in res["A_by_year_cm"].items():
        w = {"2024": "Ya", "2025": "Yb", "2026": "Yc"}.get(str(yr))
        if w:
            m[f"g{w}DR"] = f"{r['delta_r2']:.3f}"
            m[f"g{w}TOne"] = f"{r[_lead('netout_cm', 1)]['t']:.2f}"
    return "% generated by scripts/g5_mvp.py; do not edit\n" + "".join(
        rf"\newcommand{{\{k}}}{{{v}}}" + "\n" for k, v in m.items())


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data_dir", type=Path)
    ap.add_argument("out_dir", type=Path)
    args = ap.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)

    onchain = ["netout_cm", "netout_san", "logv_1m_up", "logv_100k_1m", "logv_0_100k"]
    p = build_panel(args.data_dir, onchain)
    cm_leads = [_lead("netout_cm", k) for k in LEADS]
    san_leads = [_lead("netout_san", k) for k in LEADS]
    size_vars = [_lead(x, k) for x in ("logv_1m_up", "logv_100k_1m", "logv_0_100k") for k in (0, 1)]
    santi_window = p.drop_nulls(san_leads)

    res = {
        "A_full_cm": incremental(p, "F", CONTROLS, cm_leads),
        "A_pre_inkind": incremental(p.filter(pl.col("date") < IN_KIND), "F", CONTROLS, cm_leads),
        "A_post_inkind": incremental(p.filter(pl.col("date") >= IN_KIND), "F", CONTROLS, cm_leads),
        "A_oos_cm": out_of_sample(p, "F", CONTROLS, cm_leads, date(2025, 7, 1)),
        "A_by_year_cm": by_year(p, "F", CONTROLS, cm_leads),
        "B_cm_same_window": incremental(santi_window, "F", CONTROLS, cm_leads),
        "B_san": incremental(santi_window, "F", CONTROLS, san_leads),
        "B_size_abs": incremental(santi_window, "absF", ABS_CONTROLS, size_vars),
        "C_events": layer_c(args.data_dir),
    }
    (args.out_dir / "g5_mvp_results.json").write_text(json.dumps(res, indent=2, default=str))

    signed_shown = ["F_lag1", "ret", "absret"]
    (args.out_dir / "tab_g5_signed.tex").write_text(tex_incremental(
        [("CM\\\\full sample", res["A_full_cm"]),
         ("CM\\\\cash creations\\\\to Jul 28, 2025", res["A_pre_inkind"]),
         ("CM\\\\in-kind allowed\\\\from Jul 29, 2025", res["A_post_inkind"]),
         ("CM\\\\Santiment\\\\window", res["B_cm_same_window"]),
         ("San\\\\Santiment\\\\window", res["B_san"])],
        [*signed_shown, *cm_leads, *san_leads], "tab:g5-signed",
        r"Signed test. Daily spot-ETF net creations $F_t$ (thousand BTC) on controls and exchange net outflows "
        r"$\mathit{NetOut}_{t+k}$ (thousand BTC) on calendar days $t-1\ldots t+2$, under Coin Metrics (CM) or "
        r"Santiment (San) exchange labels. $r_t$ is the daily log return and $V_t$ reported spot volume (USD). "
        + controls_note(CONTROLS, signed_shown) +
        r" Coefficients, with Newey--West (5 lags) $t$-statistics in parentheses. "
        r"Placebo: on-chain block circularly shifted by $\geq$30 days, 500 draws."))
    (args.out_dir / "tab_g5_size.tex").write_text(tex_incremental(
        [("$|F_t|$ on size buckets\\\\Santiment window", res["B_size_abs"])],
        [*ABS_CONTROLS, *size_vars], "tab:g5-size",
        r"Unsigned size-bucket test (the CRS analog). Absolute ETF flow $|F_t|$ on log USD transaction volume "
        r"by transaction size (Santiment), days $t$ and $t+1$. "
        + controls_note(ABS_CONTROLS, [*ABS_CONTROLS]) +
        r" Newey--West (5 lags) $t$-statistics in parentheses."))
    if res["C_events"]:
        (args.out_dir / "tab_g5_layer_c.tex").write_text(tex_layer_c(res["C_events"]))
    (args.out_dir / "g5_numbers.tex").write_text(tex_macros(res))

    a, o = res["A_full_cm"], res["A_oos_cm"]
    print(f"A  full sample  n={a['n']}  dR2={a['delta_r2']:.3f}  placebo p={a['placebo_p']:.3f}")
    for v in cm_leads:
        print(f"     {v:<14} b={a['coef'][v]['b']:+.3f}  t={a['coef'][v]['t']:+.2f}")
    print(f"A  OOS from {o['split']}: R2(full vs controls) = {o['oos_r2_full_vs_base']:.3f}")
    for yr, r in res["A_by_year_cm"].items():
        print(f"   {yr}: n={r['n']} dR2={r['delta_r2']:.3f} " +
              " ".join(f"{v[-4:]}:{r[v]['t']:+.1f}" for v in cm_leads))
    for key in ("A_pre_inkind", "A_post_inkind", "B_cm_same_window", "B_san", "B_size_abs"):
        r = res[key]
        print(f"{key:<18} n={r['n']} dR2={r['delta_r2']:.3f} placebo p={r['placebo_p']:.3f}")
    if res["C_events"]:
        print(json.dumps(res["C_events"], indent=1))


if __name__ == "__main__":
    main()
