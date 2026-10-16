"""Daily transaction-size buckets from a Blockchair Bitcoin transactions dump.

Blockchair rows are whole transactions, so `output_total_usd` includes change outputs. That
inflates the large buckets (gap G4); the MVP accepts the bias and flags it in the write-up.
"""

from pathlib import Path

import polars as pl

# Bucket edges in USD, following the CRS idea of many narrow size bins rather than one cutoff.
SIZE_EDGES_USD = [10_000, 100_000, 1_000_000, 10_000_000, 100_000_000]

# US equity session in UTC (EST; one hour earlier under daylight saving is ignored here).
# ETF creations are priced at the 4pm ET NAV, so issuer purchases should cluster near it.
US_SESSION_UTC = (14, 21)

BLOCKCHAIR_COLUMNS = [
    "time", "is_coinbase", "input_count", "output_count",
    "output_total", "output_total_usd", "fee_usd", "cdd_total",
]


def bucket_labels() -> list[str]:
    edges = [0, *SIZE_EDGES_USD]
    names = [_fmt(lo) + "_" + _fmt(hi) for lo, hi in zip(edges, edges[1:])]
    return [*names, _fmt(SIZE_EDGES_USD[-1]) + "_up"]


def _fmt(x: float) -> str:
    for div, suffix in ((1e9, "b"), (1e6, "m"), (1e3, "k")):
        if x >= div:
            return f"{x / div:g}{suffix}"
    return f"{x:g}"


def read_blockchair(path: str | Path) -> pl.DataFrame:
    return pl.read_csv(
        path, separator="\t", columns=BLOCKCHAIR_COLUMNS,
        schema_overrides={"output_total": pl.Float64, "output_total_usd": pl.Float64,
                          "fee_usd": pl.Float64, "cdd_total": pl.Float64},
        quote_char=None,
    ).with_columns(pl.col("time").str.to_datetime("%Y-%m-%d %H:%M:%S", time_zone="UTC"))


def daily_size_buckets(txs: pl.DataFrame) -> pl.DataFrame:
    """One row per UTC day: count and USD volume per size bucket, plus session splits."""
    labels = bucket_labels()
    lo, hi = US_SESSION_UTC
    usd = pl.col("output_total_usd")
    t = txs.filter(pl.col("is_coinbase") == 0).with_columns(
        day=pl.col("time").dt.date(),
        # left-closed bins: the bucket index is the number of edges at or below the value
        bucket=pl.when(usd.is_not_null()).then(
            pl.sum_horizontal([(usd >= e).cast(pl.UInt8) for e in SIZE_EDGES_USD])),
        us_session=pl.col("time").dt.hour().is_between(lo, hi, closed="left")
        & (pl.col("time").dt.weekday() <= 5),
    )
    aggs = []
    for i, b in enumerate(labels):
        in_b = pl.col("bucket") == i
        aggs += [
            in_b.sum().alias(f"n_{b}"),
            pl.col("output_total_usd").filter(in_b).sum().alias(f"usd_{b}"),
            pl.col("output_total_usd").filter(in_b & pl.col("us_session")).sum().alias(f"usd_us_{b}"),
        ]
    big = pl.col("output_total_usd") >= 10_000_000
    aggs += [
        pl.len().alias("n_tx"),
        pl.col("output_total_usd").sum().alias("usd_total"),
        pl.col("cdd_total").sum().alias("cdd_total"),
        pl.col("cdd_total").filter(big).sum().alias("cdd_10m_up"),
        # whole-BTC round amounts among large txs: a weak "desk-sized lot" signal (Cong et al.)
        (big & ((pl.col("output_total") % 100_000_000) == 0)).sum().alias("n_round_btc_10m_up"),
    ]
    return t.group_by("day").agg(aggs).sort("day")
