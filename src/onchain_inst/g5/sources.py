"""Free data sources for the G5 MVP.

- Farside: daily spot-BTC ETF net flows, US$m, one column per fund (the "disclosed" side).
- CoinMetrics community API: exchange in/outflows, full history, no key.
- Santiment GraphQL: whale-transaction counts and holder-size balances; the free tier only
  serves a window ending ~30 days before today and starting ~1 year before that.
- Blockchair: daily Bitcoin transaction dumps, throttled to ~100 kB/s per connection.
"""

import html
import json
import re
import urllib.request
from datetime import date, datetime
from pathlib import Path

import polars as pl

BROWSER_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/129.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml",
    "Accept-Language": "en-US,en;q=0.9",
}
FARSIDE_BTC_URL = "https://farside.co.uk/bitcoin-etf-flow-all-data/"
COINMETRICS_URL = "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics"
SANTIMENT_URL = "https://api.santiment.net/graphql"
BLOCKCHAIR_URL = "https://gz.blockchair.com/bitcoin/transactions/blockchair_bitcoin_transactions_{:%Y%m%d}.tsv.gz"


def _get(url: str, headers: dict | None = None, data: bytes | None = None) -> bytes:
    # several of these hosts reject urllib's default User-Agent with a 403
    req = urllib.request.Request(url, headers={"User-Agent": BROWSER_HEADERS["User-Agent"], **(headers or {})},
                                 data=data)
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def download(url: str, path: Path, headers: dict | None = None) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(_get(url, headers))
    return path


def _farside_number(cell: str) -> float | None:
    cell = cell.replace(",", "").strip()
    if cell in ("", "-"):
        return None
    neg = cell.startswith("(") and cell.endswith(")")
    return -float(cell.strip("()")) if neg else float(cell)


def parse_farside(html_text: str) -> pl.DataFrame:
    """Parse Farside's flow table into one row per trading day (US$m; negative = outflow)."""
    rows = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", html_text, re.S):
        cells = [html.unescape(re.sub(r"<[^>]+>", "", c)).strip()
                 for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
        rows.append(cells)
    header = next(r for r in rows if r and r[0] == "Date")
    funds = [h.lower() for h in header[1:]]
    out = []
    for r in rows:
        if len(r) != len(header):
            continue
        try:
            day = datetime.strptime(r[0], "%d %b %Y").date()
        except ValueError:
            continue  # header, totals and summary-stat rows
        out.append({"date": day, **{h: _farside_number(c) for h, c in zip(funds, r[1:])}})
    # explicit schema: funds launched later start as all-null columns
    return pl.DataFrame(out, schema={"date": pl.Date, **dict.fromkeys(funds, pl.Float64)}).sort("date")


def fetch_coinmetrics(metrics: list[str], start: date, end: date, asset: str = "btc") -> pl.DataFrame:
    rows, url = [], (f"{COINMETRICS_URL}?assets={asset}&metrics={','.join(metrics)}"
                     f"&start_time={start}&end_time={end}&frequency=1d&page_size=10000")
    while url:
        payload = json.loads(_get(url))
        rows += payload["data"]
        url = payload.get("next_page_url")
    df = pl.DataFrame(rows).with_columns(date=pl.col("time").str.slice(0, 10).str.to_date())
    return df.select("date", *[pl.col(m).cast(pl.Float64) for m in metrics]).sort("date")


def fetch_santiment(metric: str, start: date, end: date, slug: str = "bitcoin") -> pl.DataFrame:
    query = (f'{{ getMetric(metric:"{metric}"){{ timeseriesData(slug:"{slug}" '
             f'from:"{start}T00:00:00Z" to:"{end}T00:00:00Z" interval:"1d"){{datetime value}} }} }}')
    payload = json.loads(_get(SANTIMENT_URL, {"Content-Type": "application/json"},
                              json.dumps({"query": query}).encode()))
    if payload.get("errors"):
        raise RuntimeError(f"{metric}: {payload['errors'][0].get('message')}")
    data = payload["data"]["getMetric"]["timeseriesData"]
    return pl.DataFrame(data, schema={"datetime": pl.Utf8, "value": pl.Float64}).select(
        date=pl.col("datetime").str.slice(0, 10).str.to_date(), **{metric: pl.col("value")})


def load_farside(data_dir: Path) -> pl.DataFrame:
    """Farside flows from the committed CSV snapshot (data/snapshot) if present, else from the saved page."""
    csv = data_dir / "farside_flows.csv"
    if csv.exists():
        cols = csv.read_text(encoding="utf8").splitlines()[0].strip().split(",")
        return pl.read_csv(csv, schema={c: (pl.Date if c == "date" else pl.Float64) for c in cols})
    return parse_farside((data_dir / "raw/farside/btc_all.html").read_text(encoding="utf8", errors="ignore"))
