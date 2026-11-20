"""Robustness checks for the G5 MVP signed test (Layer A, CoinMetrics exchange net outflow).

R1  In-kind break vs. a trend: +-180-day windows around 29 Jul 2025, a scan of placebo break dates,
    and a full-sample regression with post-in-kind and linear-trend interactions.
R2  Per fund: IBIT, FBTC, GBTC, ARKB separately (they use different custodians).
R3  Specification: day-of-week dummies, two more lagged on-chain days, HAC lags 5/10/20.
R4  Out-of-sample: expanding and rolling (250 trading days) windows, refit every day.
R5  Pre-trade outflows: do the negative day t-2/t-1 coefficients survive volatility controls, and do
    coins move onto exchanges before the largest creation days (event study)?

    uv run python -I -X utf8 scripts/g5_robustness.py data research/literature-review/generated
"""

import argparse
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))  # -I drops the script directory
from g5_mvp import (CONTROLS, IN_KIND, LEADS, _fmt_p, _lead, build_panel, controls_note,  # noqa: E402
                    incremental, load_daily, var_label)

from onchain_inst.g5.stats import ols_hac, oos_r2  # noqa: E402

X = "netout_cm"
LEADS_X = [_lead(X, k) for k in LEADS]
KEY = [_lead(X, 0), _lead(X, 1)]  # the settlement days that carry the signal
SHOW = [_lead(X, -1), *KEY]  # printed in the robustness table
VOL_CONTROLS = ["absret_lag1", "absret_lag2", "ret_lag3", "log_spot_vol_lag1"]
EVENT_DAYS = [-3, -2, -1, 0, 1, 2]
WINDOW = timedelta(days=180)
FUNDS = {"ibit": "Coinbase", "fbtc": "Fidelity", "gbtc": "Coinbase", "arkb": "Coinbase"}  # custodian at launch


def _fit(d: pl.DataFrame, extra: list[str], lags: int = 5):
    return ols_hac(d["F"].to_numpy(), d.select([*CONTROLS, *extra]).to_numpy(), [*CONTROLS, *extra], lags)


def _key_sum(d: pl.DataFrame) -> float:
    """BTC of ETF creation per BTC of exchange outflow, summed over days t and t+1."""
    r = _fit(d, LEADS_X)
    return float(sum(r.beta[r.names.index(v)] for v in KEY))


# ---------------------------------------------------------------- R1 in-kind

def r1_inkind(p: pl.DataFrame) -> dict:
    d = p.drop_nulls(["F", *CONTROLS, *LEADS_X])
    pre = d.filter(pl.col("date").is_between(IN_KIND - WINDOW, IN_KIND, closed="left"))
    post = d.filter(pl.col("date").is_between(IN_KIND, IN_KIND + WINDOW, closed="left"))
    windows = {k: incremental(w, "F", CONTROLS, LEADS_X) for k, w in (("pre", pre), ("post", post))}

    # placebo break dates: the same +-180-day comparison at every week with full windows on both sides
    lo, hi = d["date"].min() + WINDOW, d["date"].max() - WINDOW
    scan = []
    for b in (lo + timedelta(days=7 * i) for i in range((hi - lo).days // 7 + 1)):
        w0 = d.filter(pl.col("date").is_between(b - WINDOW, b, closed="left"))
        w1 = d.filter(pl.col("date").is_between(b, b + WINDOW, closed="left"))
        scan.append({"break": b, "jump": _key_sum(w1) - _key_sum(w0)})
    s = pl.DataFrame(scan)
    true_jump = _key_sum(post) - _key_sum(pre)

    # one regression: does a post-in-kind shift survive a linear trend in the slope?
    years = (d["date"] - IN_KIND).dt.total_days() / 365.25
    post_d = (d["date"] >= IN_KIND).cast(pl.Float64)
    inter = d.with_columns(*(pl.col(v).mul(post_d).alias(f"{v}_x_post") for v in KEY),
                           *(pl.col(v).mul(years).alias(f"{v}_x_trend") for v in KEY))
    names = [*LEADS_X, *(f"{v}_x_post" for v in KEY), *(f"{v}_x_trend" for v in KEY)]
    r = _fit(inter.with_columns(post=post_d), ["post", *names])
    return {
        "windows": windows,
        "jump_true": true_jump,
        "jump_rank_share": float((s["jump"] >= true_jump).mean()),  # share of breaks with a jump at least as big
        "n_breaks": s.height,
        "max_jump_break": str(s.sort("jump")["break"][-1]),
        "max_jump": float(s["jump"].max()),
        "interaction": {nm: {"b": float(b), "t": float(t)} for nm, b, t in zip(r.names, r.beta, r.t)
                        if "_x_" in nm},
    }


# ---------------------------------------------------------------- R2 per fund

def r2_funds(data_dir: Path) -> dict:
    out = {}
    for fund, custodian in FUNDS.items():
        p = build_panel(data_dir, [X], flow=fund)
        out[fund] = {"custodian": custodian, **incremental(p, "F", CONTROLS, LEADS_X)}
    return out


# ---------------------------------------------------------------- R3 specification

def r3_spec(p: pl.DataFrame, data_dir: Path) -> dict:
    out = {f"hac{lags}": incremental(p, "F", CONTROLS, LEADS_X, lags=lags) for lags in (5, 10, 20)}

    dow = [f"dow{i}" for i in range(2, 6)]  # Tue..Fri vs. Monday
    pd_ = p.with_columns(*(pl.col("date").dt.weekday().eq(i).cast(pl.Float64).alias(f"dow{i}") for i in range(2, 6)))
    out["dow"] = incremental(pd_, "F", [*CONTROLS, *dow], LEADS_X)

    # on-chain days t-3 and t-2: if they mattered, the t/t+1 result would be a level effect, not settlement
    daily = build_panel(data_dir, [X]).select("date")
    extra = []
    for k in (-3, -2):
        v = _lead(X, k)
        extra.append(v)
        shifted = load_daily(data_dir).select(pl.col("date").dt.offset_by(f"{-k}d"), pl.col(X).alias(v))
        daily = daily.join(shifted, on="date", how="left")
    out["more_lags"] = incremental(p.join(daily, on="date", how="left"), "F", CONTROLS, [*extra, *LEADS_X])
    return out


# ---------------------------------------------------------------- R4 out-of-sample

def r4_oos(p: pl.DataFrame, start: date = date(2025, 1, 1), rolling: int = 250) -> dict:
    d = p.drop_nulls(["F", *CONTROLS, *LEADS_X]).sort("date")
    y = d["F"].to_numpy()
    C, E = d.select(CONTROLS).to_numpy(), d.select(LEADS_X).to_numpy()
    first = int((d["date"] < start).sum())
    out = {}
    for name, width in (("expanding", None), (f"rolling{rolling}", rolling)):
        pb, pf = [], []
        for i in range(first, len(y)):
            lo = 0 if width is None else max(0, i - width)
            b = ols_hac(y[lo:i], C[lo:i], [], 0)
            f = ols_hac(y[lo:i], np.column_stack([C, E])[lo:i], [], 0)
            pb.append(b.predict(C[i:i + 1])[0])
            pf.append(f.predict(np.column_stack([C, E])[i:i + 1])[0])
        yt, pb, pf = y[first:], np.array(pb), np.array(pf)
        halves = np.array([f"{t.year}H{1 + (t.month > 6)}" for t in d["date"][first:]])
        out[name] = {
            "n_test": len(yt), "start": str(start),
            "oos_r2_full_vs_base": oos_r2(yt, pf, pb),
            "by_half": {h: oos_r2(yt[m], pf[m], pb[m]) for h in sorted(set(halves))
                        for m in [halves == h] if m.sum() >= 40},
        }
    return out


# ---------------------------------------------------------------- R5 pre-trade outflows

def _with_pretrade(p: pl.DataFrame, data_dir: Path) -> pl.DataFrame:
    """Add on-chain days t-3, t-2 and extra volatility/return lags (all calendar-day based)."""
    daily = load_daily(data_dir)
    lagged = daily.select("date", absret_lag2=pl.col("ret").shift(2).abs(), ret_lag3=pl.col("ret").shift(3),
                          log_spot_vol_lag1=pl.col("log_spot_vol").shift(1))
    p = p.join(lagged, on="date", how="left")
    for k in (-3, -2):
        p = p.join(daily.select(pl.col("date").dt.offset_by(f"{-k}d"), pl.col(X).alias(_lead(X, k))),
                   on="date", how="left")
    return p


def r5_pretrade(p: pl.DataFrame, data_dir: Path, q: float = 0.1, n_boot: int = 2000,
                seed: int = 20261120) -> dict:
    pt = _with_pretrade(p, data_dir)
    pre = [_lead(X, -3), _lead(X, -2)]
    out = {"vol_controls": incremental(pt, "F", [*CONTROLS, *VOL_CONTROLS], [*pre, *LEADS_X])}

    # Event study: abnormal exchange net outflow around the largest creation and redemption days.
    # Abnormal = outflow on calendar day t+k minus its mean over calendar days t-33..t-4.
    daily = load_daily(data_dir).select("date", X).sort("date")
    by_day = dict(zip(daily["date"].to_list(), daily[X].to_list()))
    d = p.drop_nulls("F")
    lo, hi = d["F"].quantile(q), d["F"].quantile(1 - q)
    rng = np.random.default_rng(seed)
    ev = {}
    for name, sel in (("creations", d.filter(pl.col("F") >= hi)), ("redemptions", d.filter(pl.col("F") <= lo)),
                      ("all_days", d)):
        rows = []
        for t in sel["date"].to_list():
            base = [by_day.get(t + timedelta(days=j)) for j in range(-33, -3)]
            base = [b for b in base if b is not None]
            vals = [by_day.get(t + timedelta(days=k)) for k in EVENT_DAYS]
            if len(base) >= 20 and all(v is not None for v in vals):
                m = float(np.mean(base))
                rows.append([v - m for v in vals])
        a = np.array(rows)
        boot = a[rng.integers(0, len(a), size=(n_boot, len(a)))].mean(axis=1)
        ev[name] = {"n": len(a), "mean_F": float(sel["F"].mean()),
                    **{f"{k:+d}": {"mean": float(a[:, i].mean()), "lo": float(np.quantile(boot[:, i], 0.025)),
                                   "hi": float(np.quantile(boot[:, i], 0.975))} for i, k in enumerate(EVENT_DAYS)}}
    out["events"] = ev
    out["event_quantile"] = q
    return out


def tex_pretrade(r5: dict) -> str:
    ev = r5["events"]
    cols = [("creations", "Largest creations"), ("redemptions", "Largest redemptions"), ("all_days", "All days")]
    lines = [r"\begin{table}[htbp]\centering\small",
             r"\caption{Exchange net outflow around the largest ETF flow days. Abnormal Coin Metrics exchange net "
             r"outflow (thousand BTC) on calendar day $t+k$ relative to ETF trade day $t$: outflow minus its mean over "
             rf"days $t-33\ldots t-4$. Event days are the top and bottom {100 * r5['event_quantile']:.0f}\% of daily "
             r"net creations $F_t$; 95\% bootstrap intervals over events in brackets. Negative values mean coins "
             r"flowing onto exchanges.}\label{tab:g5-pretrade}",
             r"\begin{tabular}{l" + "c" * len(cols) + "}", r"\toprule",
             " & " + " & ".join(nm for _, nm in cols) + r" \\",
             r"Events ($N$) & " + " & ".join(str(ev[c]["n"]) for c, _ in cols) + r" \\",
             r"Mean $F_t$ & " + " & ".join(f"{ev[c]['mean_F']:.2f}" for c, _ in cols) + r" \\", r"\midrule"]
    for k in EVENT_DAYS:
        key = f"{k:+d}"
        lines.append(rf"Day $t{key if k else ''}$ & " + " & ".join(f"{ev[c][key]['mean']:+.2f}" for c, _ in cols)
                     + r" \\")
        lines.append(" & " + " & ".join(f"[{ev[c][key]['lo']:+.2f}, {ev[c][key]['hi']:+.2f}]" for c, _ in cols)
                     + r" \\[2pt]")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- latex

def _row(name: str, r: dict) -> str:
    c = r["coef"]
    return (f"{name} & {r['n']} & {r['delta_r2']:.3f} & {_fmt_p(r['placebo_p'])} & "
            + " & ".join(f"{c[v]['b']:.3f} ({c[v]['t']:.2f})" for v in SHOW) + r" \\")


def tex_robust(res: dict) -> str:
    r1, r2, r3, r5 = res["R1_inkind"], res["R2_funds"], res["R3_spec"], res["R5_pretrade"]
    lines = [r"\begin{table}[htbp]\centering\small",
             r"\caption{Robustness of the signed test (Coin Metrics labels). $\Delta R^2$ over the controls from "
             r"adding exchange net outflow $\mathit{NetOut}_{t+k}$ on calendar days $t-1\ldots t+2$; coefficients "
             r"($t$-statistics) on days $t-1$, $t$ and $t+1$ ($\mathit{NetOut}_{t+2}$ is included but not shown). "
             + controls_note(CONTROLS, []) +
             r" Per-fund rows use that fund's own flow and lag. The last row also adds "
             + ", ".join(var_label(c) for c in VOL_CONTROLS) +
             r" as controls.}\label{tab:g5-robust}",
             r"\setlength{\tabcolsep}{3pt}",
             r"\begin{tabular}{lcccccc}", r"\toprule",
             r"Specification & $N$ & $\Delta R^2$ & placebo $p$ & $b_{t-1}$ & $b_{t}$ & $b_{t+1}$ \\", r"\midrule",
             r"\multicolumn{7}{l}{\emph{In-kind change, 180 days either side of July 29, 2025}} \\",
             _row("Before", r1["windows"]["pre"]), _row("After", r1["windows"]["post"]),
             r"\multicolumn{7}{l}{\emph{Per fund (custodian at launch)}} \\",
             *(_row(rf"{f.upper()} ({r['custodian']})", r) for f, r in r2.items()),
             r"\multicolumn{7}{l}{\emph{Specification, full sample}} \\",
             _row("HAC 5 lags (baseline)", r3["hac5"]), _row("HAC 10 lags", r3["hac10"]),
             _row("HAC 20 lags", r3["hac20"]), _row("Day-of-week dummies", r3["dow"]),
             _row(r"On-chain $t-3$, $t-2$ added", r3["more_lags"]),
             _row(r"\makecell[l]{On-chain $t-3$, $t-2$,\\volatility controls}", r5["vol_controls"]),
             r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    return "\n".join(lines) + "\n"


def tex_macros(res: dict) -> str:
    r1, r4 = res["R1_inkind"], res["R4_oos"]
    ix = r1["interaction"]
    m = {
        "gRbJump": f"{r1['jump_true']:.3f}",
        "gRbJumpShare": f"{100 * r1['jump_rank_share']:.0f}",
        "gRbNBreaks": str(r1["n_breaks"]),
        "gRbMaxBreak": r1["max_jump_break"],
        "gRbPostTZero": f"{ix[_lead(X, 0) + '_x_post']['t']:.2f}",
        "gRbPostTOne": f"{ix[_lead(X, 1) + '_x_post']['t']:.2f}",
        "gRbTrendTZero": f"{ix[_lead(X, 0) + '_x_trend']['t']:.2f}",
        "gRbTrendTOne": f"{ix[_lead(X, 1) + '_x_trend']['t']:.2f}",
        "gRoExpR": f"{r4['expanding']['oos_r2_full_vs_base']:.3f}",
        "gRoRollR": f"{r4['rolling250']['oos_r2_full_vs_base']:.3f}",
        "gRoNTest": str(r4["expanding"]["n_test"]),
        "gRoPosHalves": str(sum(v > 0 for v in r4["expanding"]["by_half"].values())),
        "gRoNHalves": str(len(r4["expanding"]["by_half"])),
    }
    r2 = res["R2_funds"]
    for f in ("ibit", "arkb"):
        c, tag = r2[f]["coef"], f.capitalize()
        m |= {f"gFund{tag}DR": f"{r2[f]['delta_r2']:.3f}", f"gFund{tag}P": f"{r2[f]['placebo_p']:.3f}",
              f"gFund{tag}TLag": f"{c[_lead(X, -1)]['t']:.2f}", f"gFund{tag}TOne": f"{c[_lead(X, 1)]['t']:.2f}"}
    r5 = res["R5_pretrade"]
    vc = r5["vol_controls"]["coef"]
    m |= {"gPtTTwoLag": f"{vc[_lead(X, -2)]['t']:.2f}", "gPtTLag": f"{vc[_lead(X, -1)]['t']:.2f}",
          "gPtTOne": f"{vc[_lead(X, 1)]['t']:.2f}", "gPtDR": f"{r5['vol_controls']['delta_r2']:.3f}",
          "gPtQ": f"{100 * r5['event_quantile']:.0f}"}
    for name, tag in (("creations", "Cr"), ("redemptions", "Rd")):
        e = r5["events"][name]
        m[f"gPt{tag}N"] = str(e["n"])
        for k, kt in ((-2, "TwoLag"), (-1, "Lag"), (0, "Zero"), (1, "One")):
            v = e[f"{k:+d}"]
            m |= {f"gPt{tag}{kt}": f"{v['mean']:+.2f}", f"gPt{tag}{kt}Lo": f"{v['lo']:+.2f}",
                  f"gPt{tag}{kt}Hi": f"{v['hi']:+.2f}"}
    return "% generated by scripts/g5_robustness.py; do not edit\n" + "".join(
        rf"\newcommand{{\{k}}}{{{v}}}" + "\n" for k, v in m.items())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data_dir", type=Path)
    ap.add_argument("out_dir", type=Path)
    args = ap.parse_args()

    p = build_panel(args.data_dir, [X])
    res = {"R1_inkind": r1_inkind(p), "R2_funds": r2_funds(args.data_dir),
           "R3_spec": r3_spec(p, args.data_dir), "R4_oos": r4_oos(p)}
    res["R5_pretrade"] = r5_pretrade(p, args.data_dir)  # last, so R1-R3 placebo draws are unchanged
    (args.out_dir / "g5_robust_results.json").write_text(json.dumps(res, indent=2, default=str))
    (args.out_dir / "tab_g5_robust.tex").write_text(tex_robust(res))
    (args.out_dir / "tab_g5_pretrade.tex").write_text(tex_pretrade(res["R5_pretrade"]))
    (args.out_dir / "g5_robust_numbers.tex").write_text(tex_macros(res))

    r1 = res["R1_inkind"]
    for k in ("pre", "post"):
        w = r1["windows"][k]
        print(f"R1 {k:<4} n={w['n']} dR2={w['delta_r2']:.3f} p={w['placebo_p']:.3f} "
              + " ".join(f"{v[-4:]}:{w['coef'][v]['b']:+.3f}({w['coef'][v]['t']:+.2f})" for v in KEY))
    print(f"R1 jump(b_t+b_t+1)={r1['jump_true']:+.3f}; share of {r1['n_breaks']} breaks >= it: "
          f"{r1['jump_rank_share']:.2f}; max at {r1['max_jump_break']} ({r1['max_jump']:+.3f})")
    for nm, c in r1["interaction"].items():
        print(f"   {nm:<24} b={c['b']:+.3f} t={c['t']:+.2f}")
    for f, r in res["R2_funds"].items():
        print(f"R2 {f} n={r['n']} dR2={r['delta_r2']:.3f} p={r['placebo_p']:.3f} "
              + " ".join(f"{v[-4:]}:{r['coef'][v]['b']:+.3f}({r['coef'][v]['t']:+.2f})" for v in KEY))
    for k, r in res["R3_spec"].items():
        print(f"R3 {k:<9} n={r['n']} dR2={r['delta_r2']:.3f} p={r['placebo_p']:.3f} "
              + " ".join(f"{v}:{c['t']:+.2f}" for v, c in r["coef"].items() if v.startswith(X)))
    for k, r in res["R4_oos"].items():
        print(f"R4 {k:<10} n={r['n_test']} OOS R2={r['oos_r2_full_vs_base']:.3f} "
              + " ".join(f"{h}:{v:+.3f}" for h, v in r["by_half"].items()))
    r5 = res["R5_pretrade"]
    vc = r5["vol_controls"]
    print(f"R5 vol controls n={vc['n']} dR2={vc['delta_r2']:.3f} p={vc['placebo_p']:.3f} "
          + " ".join(f"{v[-4:]}:{c['b']:+.3f}({c['t']:+.2f})" for v, c in vc["coef"].items() if v.startswith(X)))
    for name, e in r5["events"].items():
        print(f"R5 {name:<12} n={e['n']} meanF={e['mean_F']:+.2f} "
              + " ".join(f"{k}:{e[k]['mean']:+.2f}[{e[k]['lo']:+.2f},{e[k]['hi']:+.2f}]"
                         for k in (f"{j:+d}" for j in EVENT_DAYS)))


if __name__ == "__main__":
    main()
