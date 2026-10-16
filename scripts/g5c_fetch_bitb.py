"""G5c data for Bitwise BITB: published custody addresses, reported holdings, and on-chain history.

    uv run python -I -X utf8 scripts/g5c_fetch_bitb.py data            # both stages, resumable
    uv run python -I -X utf8 scripts/g5c_fetch_bitb.py data --stage wayback

Stage `wayback`: every distinct Wayback Machine capture of bitbetf.com (cached under
data/raw/wayback/bitb/) -> data/interim/g5c/bitb_snapshots.parquet (one row per capture) and
data/labels/bitb_custody.csv (point-in-time label file; valid_from/valid_to are the first and last
"Data as of" dates on which the issuer listed the address, not on-chain first use).

Stage `chain`: full transaction history of each address from the mempool.space Esplora API
(cached under data/raw/mempool/) -> data/interim/g5c/bitb_deltas.parquet.
"""

import argparse
import gzip
import json
import time
import urllib.error
from pathlib import Path

import polars as pl

from onchain_inst.g5.sources import _get
from onchain_inst.g5.visibility import parse_bitb_snapshot, tx_deltas

CDX_URL = ("https://web.archive.org/cdx/search/cdx?url=bitbetf.com/&fl=timestamp,statuscode,digest"
           "&filter=statuscode:200&collapse=digest")
SNAPSHOT_URL = "https://web.archive.org/web/{}id_/https://bitbetf.com/"
# archive.org and mempool.space throttle generic browser User-Agents; identify the project instead
RESEARCH_HEADERS = {"User-Agent": "onchain-inst research (+https://github.com/xctwt/onchain-inst)"}
ESPLORA = "https://mempool.space/api"
LABEL_COLUMNS = ["address", "chain", "entity", "entity_type", "source", "source_url", "valid_from", "valid_to"]


def _retry(fn, tries: int = 5, wait: float = 10.0):
    for attempt in range(tries):
        try:
            return fn()
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if attempt == tries - 1:
                raise
            print(f"  retry {attempt + 1}: {e}", flush=True)
            time.sleep(wait * (attempt + 1))


# ---------------------------------------------------------------- wayback

def fetch_wayback(data_dir: Path) -> pl.DataFrame:
    raw = data_dir / "raw/wayback/bitb"
    raw.mkdir(parents=True, exist_ok=True)
    index = raw / "cdx.txt"
    if not index.exists():
        index.write_bytes(_retry(lambda: _get(CDX_URL, RESEARCH_HEADERS)))
    stamps = [line.split()[0] for line in index.read_text().splitlines() if line.strip()]
    rows = []
    for i, ts in enumerate(stamps):
        path = raw / f"{ts}.html"
        if not path.exists():
            path.write_bytes(_retry(lambda: _get(SNAPSHOT_URL.format(ts), RESEARCH_HEADERS), tries=8, wait=60.0))
            print(f"{i + 1}/{len(stamps)} {ts} downloaded", flush=True)
            time.sleep(2)  # be polite; bursts get HTTP 429
        body = path.read_bytes()
        if body[:2] == b"\x1f\x8b":  # some captures are stored gzip-encoded
            body = gzip.decompress(body)
        r = parse_bitb_snapshot(body.decode("utf-8", "ignore"))
        rows.append({"capture": ts, **{k: v for k, v in r.items() if k != "wallets"},
                     "n_wallets": len(r["wallets"]), "wallets": json.dumps(r["wallets"])})
    snaps = pl.DataFrame(rows, infer_schema_length=None).with_columns(
        capture=pl.col("capture").str.to_datetime("%Y%m%d%H%M%S", time_zone="UTC"))
    out = data_dir / "interim/g5c"
    out.mkdir(parents=True, exist_ok=True)
    snaps.write_parquet(out / "bitb_snapshots.parquet")
    return snaps


def write_labels(snaps: pl.DataFrame, path: Path) -> pl.DataFrame:
    """One row per address: first and last listing date. valid_to is empty while still listed."""
    listed = snaps.filter(pl.col("n_wallets") > 0, pl.col("wallets_asof").is_not_null())
    long = listed.select("wallets_asof", pl.col("wallets").str.json_decode(
        pl.List(pl.Struct({"address": pl.Utf8, "balance": pl.Float64, "active": pl.Boolean})))).explode("wallets").unnest("wallets")
    last_list = listed["wallets_asof"].max()
    labels = (long.group_by("address").agg(valid_from=pl.col("wallets_asof").min(), valid_to=pl.col("wallets_asof").max())
              .with_columns(valid_to=pl.when(pl.col("valid_to") == last_list).then(None).otherwise(pl.col("valid_to")))
              .sort("valid_from", "address")
              .with_columns(chain=pl.lit("bitcoin"), entity=pl.lit("Bitwise Bitcoin ETF (BITB), Coinbase Custody"),
                            entity_type=pl.lit("etf"), source=pl.lit("issuer website via Wayback Machine"),
                            source_url=pl.lit("https://bitbetf.com/"))
              .select(LABEL_COLUMNS))
    path.parent.mkdir(parents=True, exist_ok=True)
    labels.write_csv(path)
    return labels


# ---------------------------------------------------------------- chain

def address_txs(addr: str, cache: Path) -> list[dict]:
    """All confirmed transactions touching `addr` (Esplora pages of 25, newest first)."""
    path = cache / f"{addr}.json"
    if path.exists():
        return json.loads(path.read_text())
    txs, last = [], None
    while True:
        url = f"{ESPLORA}/address/{addr}/txs/chain" + (f"/{last}" if last else "")
        page = json.loads(_retry(lambda: _get(url, RESEARCH_HEADERS), tries=8, wait=30.0))
        time.sleep(1.0)  # mempool.space rate-limits bursts
        txs += page
        if len(page) < 25:
            break
        last = page[-1]["txid"]
    path.write_text(json.dumps(txs))
    return txs


def fetch_chain(data_dir: Path, labels: pl.DataFrame) -> pl.DataFrame:
    cache = data_dir / "raw/mempool"
    cache.mkdir(parents=True, exist_ok=True)
    addrs = labels["address"].to_list()
    txs = {}
    for i, a in enumerate(addrs):
        for tx in address_txs(a, cache):
            txs[tx["txid"]] = tx
        print(f"{i + 1}/{len(addrs)} {a}: {len(txs)} txs so far", flush=True)
    deltas = tx_deltas(list(txs.values()), set(addrs))
    deltas.write_parquet(data_dir / "interim/g5c/bitb_deltas.parquet")
    return deltas


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data_dir", type=Path)
    ap.add_argument("--stage", choices=["wayback", "chain", "all"], default="all")
    args = ap.parse_args()
    label_path = args.data_dir / "labels/bitb_custody.csv"
    if args.stage in ("wayback", "all"):
        snaps = fetch_wayback(args.data_dir)
        labels = write_labels(snaps, label_path)
        print(f"{snaps.height} captures, {labels.height} addresses -> {label_path}")
    if args.stage in ("chain", "all"):
        labels = pl.read_csv(label_path)
        d = fetch_chain(args.data_dir, labels)
        print(f"{d['txid'].n_unique()} transactions, {d.height} address-level deltas")


if __name__ == "__main__":
    main()
