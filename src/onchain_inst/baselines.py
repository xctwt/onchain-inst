"""Baseline institutional classifiers that reproduce the proxies used in the literature.

Any new detector should be benchmarked against these. Their accuracy against real
ground truth has not been reported in the literature (gap G1), which is a contribution
in its own right.
"""

import polars as pl

from .features import LARGE_TX_USD


def size_threshold(features: pl.DataFrame, threshold_usd: float = LARGE_TX_USD) -> pl.Series:
    """OECD (2022)-style proxy: an address is institutional if its median transfer is >= $1M."""
    return (features["median_tx_usd"] >= threshold_usd).alias("pred_size_threshold")


def behavioural_score(features: pl.DataFrame) -> pl.Series:
    """Hand-weighted score in [0, 1] combining size, rounding, business hours and timing regularity.

    The weights are a starting point, not fitted. Replace them with a model trained
    on the label sets in data/labels/.
    """
    size = (features["median_tx_usd"].log10().clip(0, 7) / 7).fill_null(0)
    score = (
        0.40 * size
        + 0.20 * features["share_round"]
        + 0.20 * features["share_business_hours"]
        + 0.10 * (1 - features["share_weekend"])
        + 0.10 * (1 - features["hour_entropy"].fill_null(1))
    )
    return score.alias("score_behavioural")
