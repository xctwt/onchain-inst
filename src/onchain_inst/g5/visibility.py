"""G5c: how much ETF flow is visible on-chain?

Pilot fund: Bitwise BITB, the only US spot-BTC ETF that published its custody addresses (Jan 2024
until it moved to third-party proof of reserves). The fund page listed "Bitcoin Holding Addresses"
and "Bitcoin in Trust", each with a "Data as of" date. Wayback Machine snapshots of that page give a
point-in-time address list and a reported-holdings series. The chain gives each address's balance.
"""

import html
import json
import re
from datetime import date, datetime

import polars as pl

# ---------------------------------------------------------------- bech32 (BIP173 / BIP350)

_CHARSET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
_BECH32M = 0x2BC830A3


def _polymod(values: list[int]) -> int:
    gen = [0x3B6A57B2, 0x26508E6D, 0x1EA119FA, 0x3D4233DD, 0x2A1462B3]
    chk = 1
    for v in values:
        top = chk >> 25
        chk = (chk & 0x1FFFFFF) << 5 ^ v
        for i in range(5):
            chk ^= gen[i] if (top >> i) & 1 else 0
    return chk


def is_valid_btc_segwit(addr: str) -> bool:
    """Checksum-valid mainnet segwit address (bc1q... v0 bech32, bc1p... v1+ bech32m)."""
    addr = addr.lower()
    if not addr.startswith("bc1") or not 14 <= len(addr) <= 90:
        return False
    data = addr[3:]
    if any(c not in _CHARSET for c in data):
        return False
    values = [_CHARSET.index(c) for c in data]
    const = _polymod([3, 3, 0, 2, 3, *values])  # hrp "bc" expanded
    return const == (1 if values[0] == 0 else _BECH32M)


# ---------------------------------------------------------------- fund page snapshots

_ASOF = r"Data as of[\s|]*(\d{2}/\d{2}/\d{4})"


def _text(page: str) -> str:
    """Tags become ' | ' separators so labels and values stay adjacent."""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " | ", page)))


def _mdy(s: str) -> date:
    return datetime.strptime(s, "%m/%d/%Y").date()


def parse_bitb_snapshot(page: str) -> dict:
    """Holdings and custody wallets from one bitbetf.com snapshot (fields are None if absent).

    The Next.js page data carries every wallet with its balance; the rendered table shows only ten,
    so it is the fallback for snapshots without that data.
    """
    out = {"holdings_asof": None, "btc_in_trust": None, "shares_outstanding": None,
           "wallets_asof": None, "wallets": []}
    m = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', page, re.S)
    fd = (json.loads(m.group(1)).get("props", {}).get("pageProps", {}).get("fundData") or {}).get("data") if m else None
    if fd:
        h = fd.get("holdings") or {}
        btc = [b["shares"] for b in h.get("basket", []) if b.get("companyName", "").upper() == "BITCOIN"]
        if btc and h.get("asOfDate"):
            out["holdings_asof"], out["btc_in_trust"] = date.fromisoformat(h["asOfDate"]), float(btc[0])
        out["shares_outstanding"] = (fd.get("fundDetails") or {}).get("sharesOutstanding")
        w = fd.get("wallets") or {}
        if w.get("walletBalances"):
            out["wallets_asof"] = date.fromisoformat(w["updatedAt"][:10]) if w.get("updatedAt") else None
            out["wallets"] = [{"address": x["address"].lower(), "balance": float(x.get("balance") or 0),
                               "active": x.get("active", True)}
                              for x in w["walletBalances"] if is_valid_btc_segwit(x["address"])]
            return out

    t = _text(page)
    if out["btc_in_trust"] is None:
        m = re.search(_ASOF + r"(?:(?!Data as of).){0,400}?Bitcoin in Trust(?:\s*\|)+\s*([\d,]+\.\d+)", t)
        if m:
            out["holdings_asof"], out["btc_in_trust"] = _mdy(m.group(1)), float(m.group(2).replace(",", ""))
    i = t.find("Bitcoin Holding Addresses")
    if i >= 0:
        block = t[i:i + 20_000]
        m = re.search(_ASOF, block[:300])
        out["wallets_asof"] = _mdy(m.group(1)) if m else None
        seen = dict.fromkeys(a for a in re.findall(r"\bbc1[02-9ac-hj-np-z]{11,87}\b", block.lower())
                             if is_valid_btc_segwit(a))
        out["wallets"] = [{"address": a, "balance": None, "active": True} for a in seen]
    return out


# ---------------------------------------------------------------- chain balances

def tx_deltas(txs: list[dict], addresses: set[str]) -> pl.DataFrame:
    """Net satoshi change per (tx, address) from mempool.space / Esplora transaction JSON."""
    rows = []
    for tx in txs:
        st = tx.get("status", {})
        if not st.get("confirmed"):
            continue
        net: dict[str, int] = {}
        for o in tx["vout"]:
            a = o.get("scriptpubkey_address")
            if a in addresses:
                net[a] = net.get(a, 0) + o["value"]
        for i in tx["vin"]:
            a = (i.get("prevout") or {}).get("scriptpubkey_address")
            if a in addresses:
                net[a] = net.get(a, 0) - i["prevout"]["value"]
        for a, d in net.items():
            rows.append({"txid": tx["txid"], "block_time": st["block_time"], "address": a, "delta_sat": d})
    schema = {"txid": pl.Utf8, "block_time": pl.Int64, "address": pl.Utf8, "delta_sat": pl.Int64}
    return pl.DataFrame(rows, schema=schema).unique(["txid", "address"]).with_columns(
        time=pl.from_epoch("block_time", time_unit="s").dt.replace_time_zone("UTC"))


def daily_fund_balance(deltas: pl.DataFrame) -> pl.DataFrame:
    """Calendar-day series: net flow into the address set (BTC) and end-of-day balance.

    Transfers between two fund addresses cancel in the per-tx sum, so only external flows remain.
    """
    per_tx = deltas.group_by("txid", "time").agg(pl.col("delta_sat").sum())
    d = (per_tx.with_columns(day=pl.col("time").dt.date())
         .group_by("day").agg(flow_btc=pl.col("delta_sat").sum() / 1e8, n_tx=pl.len()).sort("day"))
    full = pl.DataFrame({"day": pl.date_range(d["day"].min(), d["day"].max(), "1d", eager=True)})
    return (full.join(d, on="day", how="left")
            .with_columns(pl.col("flow_btc").fill_null(0.0), pl.col("n_tx").fill_null(0))
            .with_columns(balance_btc=pl.col("flow_btc").cum_sum()))


def trading_window_flows(deltas: pl.DataFrame, trade_dates: list) -> pl.DataFrame:
    """Net flow into the address set (BTC) per trading-day window, aligned to the 4 pm ET NAV cutoff.

    Window i covers (16:00 ET on trading day i-1, 16:00 ET on trading day i], so weekends and holidays
    fall into the next trading day's window instead of forming calendar days of their own. Transfers
    after the last cutoff are dropped. Internal transfers cancel, as in `daily_fund_balance`.
    """
    cut = (pl.DataFrame({"date": trade_dates}).sort("date")
           .with_columns(cutoff=pl.col("date").cast(pl.Datetime("us")).dt.offset_by("16h")
                         .dt.replace_time_zone("America/New_York").dt.convert_time_zone("UTC")))
    per_tx = deltas.group_by("txid").agg(pl.col("delta_sat").sum(), pl.col("time").first()).sort("time")
    tagged = per_tx.join_asof(cut.select("cutoff", "date"), left_on="time", right_on="cutoff", strategy="forward")
    w = tagged.drop_nulls("date").group_by("date").agg(flow_btc=pl.col("delta_sat").sum() / 1e8)
    return cut.select("date").join(w, on="date", how="left").with_columns(pl.col("flow_btc").fill_null(0.0))
