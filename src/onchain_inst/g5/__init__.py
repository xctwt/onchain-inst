"""G5: calibrate on-chain size proxies against disclosed institutional flows.

The TradFi template is Campbell, Ramadorai & Schwartz (2009), "Caught on Tape": bucket trades
by size, then learn which buckets track institutional holdings changes reported in 13F filings.
Here the disclosed side is daily spot-BTC ETF net creations (Farside), and the tape is the
Bitcoin blockchain, bucketed by transaction size.
"""

from .buckets import SIZE_EDGES_USD, bucket_labels, daily_size_buckets
from .sources import load_farside, parse_farside

__all__ = ["SIZE_EDGES_USD", "bucket_labels", "daily_size_buckets", "load_farside", "parse_farside"]
