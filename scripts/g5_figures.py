"""Draw the paper's figures from the committed analysis results.

Reads only the JSON files that g5_mvp.py, g5_robustness.py and g5c_visibility.py write into the paper's
generated/ folder, so it runs from a clean clone without any downloaded data:

    uv run python -I -X utf8 scripts/g5_figures.py research/literature-review/generated

Writes fig_lag_profile.pdf, fig_bitb_holdings.pdf and fig_event_study.pdf into the same folder.
"""

import json
import sys
from datetime import date
from pathlib import Path

import matplotlib

matplotlib.use("pdf")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

Z95 = 1.96
COL_W = 3.45  # IEEE single-column width, inches
BLUE, ORANGE, GREY = "#1f5fa8", "#d1701f", "#6b6b6b"

plt.rcParams.update({
    "font.family": "serif", "font.size": 8, "axes.titlesize": 8, "axes.labelsize": 8,
    "xtick.labelsize": 7, "ytick.labelsize": 7, "legend.fontsize": 7,
    "axes.spines.top": False, "axes.spines.right": False,
    "pdf.fonttype": 42,  # embed TrueType fonts
})
SAVE = {"metadata": {"CreationDate": None}}  # byte-stable output across reruns


def _ci(coef: dict) -> tuple[float, float]:
    """Point estimate and 95% half-width from a coefficient and its t-statistic."""
    b, t = coef["b"], coef["t"]
    return b, Z95 * abs(b / t) if t else 0.0


def _day(k: int) -> str:
    return "$t$" if k == 0 else f"$t{k:+d}$"


def lag_profile(mvp: dict, vis: dict, out: Path) -> None:
    fig, (a, b) = plt.subplots(2, 1, figsize=(COL_W, 3.9))

    ks = [-1, 0, 1, 2]
    pts = [_ci(mvp["A_full_cm"]["coef"][f"netout_cm_t{k:+d}" if k else "netout_cm_t0"]) for k in ks]
    a.errorbar(ks, [p[0] for p in pts], yerr=[p[1] for p in pts], fmt="o", color=BLUE, capsize=3, lw=1)
    a.axhline(0, color=GREY, lw=0.6)
    a.set_title("(a) All US spot-bitcoin ETFs", loc="left")
    a.set_ylabel("ETF BTC per BTC\nleaving exchanges")

    ks2 = [-1, 0, 1, 2, 3]
    by_lag = vis["V2_flows"]["full"]["by_lag"]
    pts2 = [_ci(by_lag[f"{k:+d}"]) for k in ks2]
    b.errorbar(ks2, [p[0] for p in pts2], yerr=[p[1] for p in pts2], fmt="s", color=ORANGE, capsize=3, lw=1)
    b.axhline(0, color=GREY, lw=0.6)
    b.set_title("(b) Bitwise BITB custody addresses", loc="left")
    b.set_ylabel("On-chain BTC per\nreported ETF BTC")

    for ax, kk in ((a, ks), (b, ks2)):
        ax.set_xticks(kk, [_day(k) for k in kk])
        ax.set_xlabel("On-chain calendar day (ETF trade day = $t$)")
    fig.tight_layout()
    fig.savefig(out / "fig_lag_profile.pdf", **SAVE)
    plt.close(fig)


def bitb_holdings(vis: dict, out: Path) -> None:
    lv = vis["V1_levels"]["levels"]
    d = [date.fromisoformat(r["asof"]) for r in lv]
    fig, (a, b) = plt.subplots(2, 1, figsize=(COL_W, 3.3), sharex=True, gridspec_kw={"height_ratios": [2.2, 1]})
    a.plot(d, [r["reported"] / 1e3 for r in lv], color=BLUE, lw=1.4, label="Reported by the fund")
    a.plot(d, [r["onchain_next"] / 1e3 for r in lv], color=ORANGE, lw=0, marker="o", ms=2.2,
           label="Rebuilt from the blockchain (next day)")
    a.set_ylabel("BITB holdings (thousand BTC)")
    a.legend(frameon=False, loc="lower right")
    b.bar(d, [r["gap_next"] for r in lv], width=4, color=GREY)
    b.axhline(0, color=GREY, lw=0.6)
    b.set_ylabel("Gap (BTC)")
    b.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    b.xaxis.set_major_locator(mdates.MonthLocator(bymonth=(1, 7)))
    fig.tight_layout()
    fig.savefig(out / "fig_bitb_holdings.pdf", **SAVE)
    plt.close(fig)


def event_study(rob: dict, out: Path) -> None:
    ev = rob["R5_pretrade"]["events"]
    ks = [-3, -2, -1, 0, 1, 2]
    fig, ax = plt.subplots(figsize=(COL_W, 2.7))
    for key, lab, col, dx, m in (("creations", "Largest 10% creation days", BLUE, -0.08, "o"),
                                 ("redemptions", "Largest 10% redemption days", ORANGE, 0.08, "s")):
        g = ev[key]
        mean = [g[f"{k:+d}"]["mean"] for k in ks]
        lo = [g[f"{k:+d}"]["mean"] - g[f"{k:+d}"]["lo"] for k in ks]
        hi = [g[f"{k:+d}"]["hi"] - g[f"{k:+d}"]["mean"] for k in ks]
        ax.errorbar([k + dx for k in ks], mean, yerr=[lo, hi], fmt=m + "-", color=col, capsize=2.5, lw=1,
                    ms=3.5, label=f"{lab} ($n$ = {g['n']})")
    ax.axhline(0, color=GREY, lw=0.6)
    ax.axvline(0, color=GREY, lw=0.6, ls=":")
    ax.set_xticks(ks, [_day(k) for k in ks])
    ax.set_xlabel("Calendar day relative to the ETF trade day $t$")
    ax.set_ylabel("Unusual exchange net\noutflow (thousand BTC)")
    ax.legend(frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=1)
    fig.tight_layout()
    fig.savefig(out / "fig_event_study.pdf", **SAVE)
    plt.close(fig)


def main(gen_dir: str) -> None:
    out = Path(gen_dir)
    mvp = json.loads((out / "g5_mvp_results.json").read_text(encoding="utf8"))
    rob = json.loads((out / "g5_robust_results.json").read_text(encoding="utf8"))
    vis = json.loads((out / "g5c_results.json").read_text(encoding="utf8"))
    lag_profile(mvp, vis, out)
    bitb_holdings(vis, out)
    event_study(rob, out)
    print("wrote", ", ".join(p.name for p in sorted(out.glob("fig_*.pdf"))))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "research/literature-review/generated")
