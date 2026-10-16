from datetime import datetime, timezone

import polars as pl

from onchain_inst import TRANSFER_SCHEMA, address_features
from onchain_inst.baselines import behavioural_score, size_threshold


def _t(day, hour):
    return datetime(2026, 3, day, hour, tzinfo=timezone.utc)


def _transfers():
    rows = [
        # "fund": large, round, weekday business hours, sends to a custodian
        ("0x1", _t(2, 14), "fund", "custodian", 5_000_000.0, 2.0),
        ("0x2", _t(3, 15), "fund", "custodian", 2_000_000.0, 2.0),
        ("0x3", _t(4, 16), "custodian", "fund", 1_000_000.0, 1.0),
        # "retail": small, odd-sized, weekend nights
        ("0x4", _t(7, 2), "retail", "dex", 137.42, 0.1),
        ("0x5", _t(8, 23), "retail", "dex", 58.10, 0.1),
    ]
    return pl.DataFrame(rows, schema=TRANSFER_SCHEMA, orient="row")


def test_feature_values():
    f = address_features(_transfers(), intermediary_addrs={"custodian"})
    fund = f.filter(pl.col("address") == "fund").row(0, named=True)
    retail = f.filter(pl.col("address") == "retail").row(0, named=True)

    assert fund["n_tx"] == 3
    assert fund["share_large"] == 1.0
    assert fund["share_round"] == 1.0
    assert fund["share_business_hours"] == 1.0
    assert fund["share_value_intermediary"] == 1.0
    assert fund["net_flow_usd"] == -6_000_000.0

    assert retail["share_weekend"] == 1.0
    assert retail["share_round"] == 0.0
    assert retail["flow_imbalance"] == 1.0


def test_baselines_rank_fund_above_retail():
    f = address_features(_transfers()).filter(pl.col("address").is_in(["fund", "retail"])).sort("address")
    pred = size_threshold(f).to_list()
    score = behavioural_score(f).to_list()
    assert pred == [True, False]
    assert score[0] > score[1]
