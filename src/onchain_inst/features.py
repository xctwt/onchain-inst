"""Per-address behavioural features from a normalised transfer table.

Each feature group corresponds to a signal that the literature uses or suggests:
- size:        large-transaction proxies (OECD 2022; Chainalysis-style $1M buckets)
- rounding:    round-lot sizing (Cong et al. 2023 use size rounding to detect wash trading)
- timing:      business-hours activity versus 24/7 bots
- fees:        priority-fee aggressiveness as a sign of informed flow (Capponi, Jia & Yu 2026)
- network:     counterparty breadth and exposure to custodians/exchanges
"""

import polars as pl

TRANSFER_SCHEMA = {
    "tx_hash": pl.Utf8,
    "block_time": pl.Datetime("us", "UTC"),
    "from_addr": pl.Utf8,
    "to_addr": pl.Utf8,
    "value_usd": pl.Float64,
    "priority_fee_gwei": pl.Float64,  # null for internal transfers / non-EVM chains
}

LARGE_TX_USD = 1_000_000
ROUND_LOT_USD = 10_000


def _directional(transfers: pl.DataFrame) -> pl.DataFrame:
    """Stack the table so each row is (address, counterparty, direction, ...)."""
    out = transfers.select(
        pl.col("from_addr").alias("address"),
        pl.col("to_addr").alias("counterparty"),
        pl.lit("out").alias("direction"),
        "tx_hash", "block_time", "value_usd", "priority_fee_gwei",
    )
    inc = transfers.select(
        pl.col("to_addr").alias("address"),
        pl.col("from_addr").alias("counterparty"),
        pl.lit("in").alias("direction"),
        "tx_hash", "block_time", "value_usd",
        pl.lit(None, dtype=pl.Float64).alias("priority_fee_gwei"),  # the receiver pays no fee
    )
    return pl.concat([out, inc])


def address_features(
    transfers: pl.DataFrame,
    intermediary_addrs: set[str] | None = None,
) -> pl.DataFrame:
    """Compute one row of features per address.

    `intermediary_addrs` holds known CEX/custodian addresses; flows to them are a weak
    institutional signal, but only if the label set was point-in-time when it was built.
    """
    d = _directional(transfers).with_columns(
        hour=pl.col("block_time").dt.hour(),
        weekday=pl.col("block_time").dt.weekday(),  # 1=Mon .. 7=Sun
        is_large=pl.col("value_usd") >= LARGE_TX_USD,
        is_round=(pl.col("value_usd") >= ROUND_LOT_USD)
        & ((pl.col("value_usd") % ROUND_LOT_USD) < 1.0),
        to_intermediary=pl.col("counterparty").is_in(list(intermediary_addrs or [])),
    )

    # 13:00-21:00 UTC roughly covers the NY trading day, with a buffer for London
    business = (pl.col("hour").is_between(13, 21)) & (pl.col("weekday") <= 5)

    return (
        d.group_by("address")
        .agg(
            n_tx=pl.col("tx_hash").n_unique(),
            volume_usd=pl.col("value_usd").sum(),
            median_tx_usd=pl.col("value_usd").median(),
            max_tx_usd=pl.col("value_usd").max(),
            share_large=pl.col("is_large").mean(),
            share_round=pl.col("is_round").mean(),
            share_business_hours=business.mean(),
            share_weekend=(pl.col("weekday") >= 6).mean(),
            hour_entropy=pl.col("hour").value_counts().struct.field("count").entropy(normalize=True),
            n_counterparties=pl.col("counterparty").n_unique(),
            share_value_intermediary=(
                pl.col("value_usd").filter(pl.col("to_intermediary")).sum()
                / pl.col("value_usd").sum()
            ),
            median_priority_fee_gwei=pl.col("priority_fee_gwei").median(),
            net_flow_usd=(
                pl.when(pl.col("direction") == "in").then(pl.col("value_usd"))
                .otherwise(-pl.col("value_usd")).sum()
            ),
            active_days=pl.col("block_time").dt.date().n_unique(),
        )
        .with_columns(
            # 0 = pure pass-through (deposit address, router); 1 = one-directional (accumulator)
            flow_imbalance=(pl.col("net_flow_usd").abs() / pl.col("volume_usd")),
        )
        .sort("volume_usd", descending=True)
    )
