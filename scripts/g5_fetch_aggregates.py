"""Fetch the free daily aggregates for the G5 MVP (layers A and B) into data/interim/g5/.

    uv run python -I scripts/g5_fetch_aggregates.py data
"""

import argparse
import json
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import polars as pl

from onchain_inst.g5.sources import (SANTIMENT_URL, _get, fetch_coinmetrics, fetch_santiment)

COINMETRICS_METRICS = ["PriceUSD", "FlowInExNtv", "FlowOutExNtv", "SplyExNtv", "TxTfrCnt", "AdrActCnt",
                       "volume_reported_spot_usd_1d"]
SANTIMENT_METRICS = [
    "whale_transaction_count_100k_usd_to_inf", "whale_transaction_count_1m_usd_to_inf",
    "whale_transaction_volume_100k_usd_to_inf", "whale_transaction_volume_1m_usd_to_inf",
    "transaction_volume_usd", "exchange_inflow", "exchange_outflow",
    # holders_distribution_combined_balance_* (balance by holder size) is SANAPI PRO only
]


def santiment_window(metrics: list[str]) -> dict[str, tuple[date, date] | None]:
    """Free-tier access window per metric; None means unrestricted."""
    q = "{ getAccessRestrictions(filter: METRIC){ name isRestricted restrictedFrom restrictedTo } }"
    rows = json.loads(_get(SANTIMENT_URL, {"Content-Type": "application/json"},
                           json.dumps({"query": q}).encode()))["data"]["getAccessRestrictions"]
    out = {}
    for r in rows:
        if r["name"] in metrics:
            if not r["isRestricted"] or not r["restrictedFrom"]:
                out[r["name"]] = None
            else:
                out[r["name"]] = tuple(datetime.fromisoformat(r[k].replace("Z", "+00:00")).date()
                                       for k in ("restrictedFrom", "restrictedTo"))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data_dir", type=Path)
    args = ap.parse_args()
    out = args.data_dir / "interim" / "g5"
    out.mkdir(parents=True, exist_ok=True)
    today = datetime.now(timezone.utc).date()

    cm = fetch_coinmetrics(COINMETRICS_METRICS, date(2023, 6, 1), today)
    cm.write_parquet(out / "coinmetrics.parquet")
    print(f"coinmetrics {cm.shape} {cm['date'].min()}..{cm['date'].max()}")

    windows = santiment_window(SANTIMENT_METRICS)
    frames = []
    for m in SANTIMENT_METRICS:
        w = windows.get(m)
        # the window opens mid-day, so start from the next full day
        start, end = (date(2023, 6, 1), today) if w is None else (w[0] + timedelta(days=1), w[1])
        try:
            frames.append(fetch_santiment(m, start, end))
            print(f"santiment {m}: {start}..{end} ok ({frames[-1].height} rows)")
        except Exception as e:
            print(f"santiment {m}: {e}")
        time.sleep(1)
    san = frames[0]
    for f in frames[1:]:
        san = san.join(f, on="date", how="full", coalesce=True)
    san.sort("date").write_parquet(out / "santiment.parquet")
    print(f"santiment {san.shape}")


if __name__ == "__main__":
    main()
