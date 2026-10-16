"""Entity taxonomy for on-chain participants.

The literature uses "institutional" loosely (gap G2 in docs/literature/review.md):
exchange hot wallets, custodians, market makers and funds are all lumped together,
even though only some of them are institutions trading on their own account. Keeping
the role apart from the beneficial owner lets us ask "who is behind the flow?"
separately from "what infrastructure did it pass through?".
"""

from enum import StrEnum


class EntityType(StrEnum):
    # Intermediaries: they move other people's money, so they are not the end institution
    CEX = "cex"                      # exchange hot/cold/deposit wallets
    CUSTODIAN = "custodian"          # qualified custodians, e.g. Coinbase Prime, Anchorage, BitGo
    BRIDGE = "bridge"
    PROTOCOL = "protocol"            # DeFi contracts, treasuries of DAOs

    # Institutions acting as principal
    MARKET_MAKER = "market_maker"
    FUND = "fund"                    # hedge funds, crypto funds, VCs
    ETF = "etf"                      # ETF/ETP trust wallets, usually held via a custodian
    CORPORATE_TREASURY = "corporate_treasury"
    TOKENIZED_FUND_HOLDER = "tokenized_fund_holder"  # allowlisted holder of a permissioned RWA token
    ISSUER = "issuer"                # stablecoin / RWA issuers (mint/redeem)
    GOVERNMENT = "government"

    # Non-institutional
    RETAIL = "retail"
    BOT = "bot"                      # MEV searchers, arbitrage bots
    UNKNOWN = "unknown"


INSTITUTIONAL = frozenset({
    EntityType.MARKET_MAKER,
    EntityType.FUND,
    EntityType.ETF,
    EntityType.CORPORATE_TREASURY,
    EntityType.TOKENIZED_FUND_HOLDER,
    EntityType.ISSUER,
    EntityType.GOVERNMENT,
})

INTERMEDIARY = frozenset({
    EntityType.CEX,
    EntityType.CUSTODIAN,
    EntityType.BRIDGE,
    EntityType.PROTOCOL,
})
