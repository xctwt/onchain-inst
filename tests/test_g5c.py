import json
from datetime import date

from onchain_inst.g5.visibility import daily_fund_balance, is_valid_btc_segwit, parse_bitb_snapshot, tx_deltas

A = "bc1q4yltkx4gyxquuapu0ffka67u0z0j8ydm67ts0n"  # a published BITB custody address
B = "bc1qdufwk2phq57mz45dtkmyd69x3q98dz5j8wcrjt"


def test_segwit_checksum():
    assert is_valid_btc_segwit(A) and is_valid_btc_segwit(A.upper())
    assert is_valid_btc_segwit("bc1p5d7rjq7g6rdk2yhzks9smlaqtedr4dekq08ge8ztwac72sfr9rusxg3297")  # BIP350 vector
    assert not is_valid_btc_segwit(A[:-1] + "m")       # one changed character
    assert not is_valid_btc_segwit("tb1qw508d6qejxtdg4y5r3zarvary0c5xw7kxpjzsx")  # testnet


def test_parse_snapshot_prefers_page_data():
    data = {"props": {"pageProps": {"fundData": {"data": {
        "fundDetails": {"sharesOutstanding": 100},
        "holdings": {"basket": [{"companyName": "BITCOIN", "shares": 12.5}], "asOfDate": "2024-12-30"},
        "wallets": {"updatedAt": "2024-12-31T23:02:46Z", "walletBalances": [
            {"active": True, "address": A, "balance": 10.0},
            {"active": False, "address": B, "balance": 2.5},
            {"active": True, "address": "bc1qnotanaddress", "balance": 1.0}]}}}}}}
    page = ('<table><tr><td>Bitcoin Holding Addresses</td><td>Data as of</td><td>12/31/2024</td>'
            f'<td>{A}</td></tr></table><script id="__NEXT_DATA__" type="application/json">{json.dumps(data)}</script>')
    r = parse_bitb_snapshot(page)
    assert (r["holdings_asof"], r["btc_in_trust"], r["shares_outstanding"]) == (date(2024, 12, 30), 12.5, 100)
    assert r["wallets_asof"] == date(2024, 12, 31)
    assert [(w["address"], w["balance"], w["active"]) for w in r["wallets"]] == [(A, 10.0, True), (B, 2.5, False)]


def test_parse_snapshot_falls_back_to_table():
    page = ("<div>Data as of</div><div>02/27/2024</div><div>Name</div><div>Bitcoin in Trust</div><div>24,120.74</div>"
            f"<h3>Bitcoin Holding Addresses</h3><p>Data as of 02/28/2024</p><p>{A}</p><p>{B}</p>")
    r = parse_bitb_snapshot(page)
    assert (r["holdings_asof"], r["btc_in_trust"]) == (date(2024, 2, 27), 24120.74)
    assert r["wallets_asof"] == date(2024, 2, 28)
    assert [w["address"] for w in r["wallets"]] == [A, B]


def _tx(txid, t, vin, vout):
    return {"txid": txid, "status": {"confirmed": True, "block_time": t},
            "vin": [{"prevout": {"scriptpubkey_address": a, "value": v}} for a, v in vin],
            "vout": [{"scriptpubkey_address": a, "value": v} for a, v in vout]}


def test_internal_transfers_cancel():
    day = 1_735_000_000  # 2024-12-24 UTC
    txs = [
        _tx("in", day, [("bc1qexternal", 5e8)], [(A, 3e8), ("bc1qchange", 2e8)]),   # +3 BTC deposit
        _tx("move", day + 3600, [(A, 3e8)], [(B, 2.9999e8)]),                        # internal, fee 0.0001
        _tx("out", day + 86_400, [(B, 2.9999e8)], [("bc1qexternal", 1e8), (B, 1.9998e8)]),  # -1 BTC
        {"txid": "pending", "status": {"confirmed": False}, "vin": [], "vout": [(A, 1)]},
    ]
    d = tx_deltas(txs, {A, B})
    assert set(d["txid"]) == {"in", "move", "out"}
    bal = daily_fund_balance(d)
    assert bal["day"].to_list() == [date(2024, 12, 24), date(2024, 12, 25)]
    assert [round(x, 4) for x in bal["flow_btc"]] == [2.9999, -1.0001]
    assert round(bal["balance_btc"][-1], 4) == 1.9998
