"""Download Blockchair BTC dumps for an extreme-groups sample of ETF-flow days, keep only size buckets.

Blockchair throttles free dumps to ~100 kB/s and answers a second concurrent connection with
HTTP 402, so downloads run one at a time (~5 min per 28 MB day). Instead of a
full panel we sample the days with the largest ETF inflows, the largest outflows, and the quietest
days, plus the calendar day after each (custody settlement lags creations by about a day).

    uv run python -I scripts/g5_fetch_blockchair.py data/raw/farside/btc_all.html data
"""

import argparse
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path

import polars as pl

from onchain_inst.g5.buckets import daily_size_buckets, read_blockchair
from onchain_inst.g5.sources import BLOCKCHAIR_URL, download, parse_farside


def event_days(flows: pl.DataFrame, per_group: int) -> pl.DataFrame:
    # Farside lists US market holidays with a total of exactly 0; those are closures, not quiet days
    f = flows.drop_nulls("total").filter(pl.col("total") != 0)
    groups = {
        "inflow": f.sort("total", descending=True).head(per_group),
        "outflow": f.sort("total").head(per_group),
        "quiet": f.with_columns(a=pl.col("total").abs()).sort("a").head(per_group).drop("a"),
    }
    picked = pl.concat([g.select("date", "total").with_columns(group=pl.lit(k), rank=pl.int_range(pl.len()))
                        for k, g in groups.items()])
    return picked.sort("rank", "group")  # interleave groups so a partial run stays balanced


def fetch_day(day, raw_dir: Path, out_dir: Path) -> str:
    out = out_dir / f"{day:%Y%m%d}.parquet"
    if out.exists():
        return f"{day} cached"
    gz = raw_dir / f"{day:%Y%m%d}.tsv.gz"
    for attempt in range(5):
        try:
            t0 = time.time()
            download(BLOCKCHAIR_URL.format(day), gz)
            if gz.stat().st_size < 1_000_000:
                raise OSError(f"short response ({gz.stat().st_size} bytes)")
            daily_size_buckets(read_blockchair(gz)).filter(pl.col("day") == day).write_parquet(out)
            gz.unlink()
            return f"{day} ok in {time.time() - t0:.0f}s"
        except Exception as e:  # throttling and dropped connections are routine here
            print(f"{day} attempt {attempt + 1} failed: {e}", flush=True)
            time.sleep(30 * (attempt + 1))
    return f"{day} FAILED"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("farside_html", type=Path)
    ap.add_argument("data_dir", type=Path)
    ap.add_argument("--per-group", type=int, default=8)
    ap.add_argument("--workers", type=int, default=1)
    args = ap.parse_args()

    flows = parse_farside(args.farside_html.read_text(encoding="utf8", errors="ignore"))
    events = event_days(flows, args.per_group)
    interim = args.data_dir / "interim" / "g5"
    interim.mkdir(parents=True, exist_ok=True)
    events.write_csv(interim / "blockchair_event_days.csv")

    days = []
    for d in events["date"]:
        for k in (0, 1):
            if (d + timedelta(days=k)) not in days:
                days.append(d + timedelta(days=k))
    print(f"{len(events)} event days -> {len(days)} dumps", flush=True)

    raw_dir, out_dir = args.data_dir / "raw" / "blockchair", interim / "blockchair"
    raw_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(args.workers) as pool:
        for msg in pool.map(lambda d: fetch_day(d, raw_dir, out_dir), days):
            print(msg, flush=True)


if __name__ == "__main__":
    main()
