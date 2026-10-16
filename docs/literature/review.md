# Detecting institutional activity on-chain: literature map and gaps

*Working draft, started 2026-10-16. Status tags: **[read]** = abstract/full text checked;
**[snippet]** = known only from search summaries, so verify before citing; **[memory]** = recalled, not yet located.*

## 1. Scope

**Research question.** Can we tell, from public blockchain data alone, *when* and *how much*
institutions (funds, market makers, ETFs, corporate treasuries, tokenized-fund holders) are
active, and does that activity carry information about prices, liquidity, or risk?

"Institutional" is used here for *principals*. Intermediaries such as exchanges, custodians and
bridges are tracked separately. See `src/onchain_inst/taxonomy.py` and gap G2.

## 2. The literature in six strands

### S1. Entity resolution and address clustering (the foundation)
| Work | Contribution | Relevance |
|---|---|---|
| Meiklejohn et al. 2013, *A Fistful of Bitcoins* [memory] | Multi-input and change-address heuristics, labeling by transacting with services | Founding method for UTXO clustering |
| Harrigan & Fretter 2016, *Unreasonable Effectiveness of Address Clustering* (arXiv 1605.06369) [snippet] | The multi-input heuristic alone links more than 69% of addresses in lightweight-client wallets | Clustering works well; errors compound |
| Victor 2020, *Address Clustering Heuristics for Ethereum*, FC 2020 [memory] | Account-model heuristics: exchange deposit-address reuse, airdrop multi-participation, self-authorization | **Key for EVM**: deposit-address forwarding ties users to CEX accounts |
| Schnoering, Porthaux & Vazirgiannis 2024 (arXiv 2403.00523) [snippet] | Assesses Bitcoin heuristics and proposes four new ones plus a "clustering ratio" metric | Evaluation methodology |
| Makarov & Schoar 2021/22, *Blockchain Analysis of the Bitcoin Market*, NBER w29396 [read] | Proprietary and public address-to-entity mapping. Top ~10k holders control >30% of BTC. Ecosystem dominated by large, concentrated players | **Closest to our question for BTC**, but the label set is proprietary and not validated publicly |
| Griffin & Shams 2020, *Is Bitcoin Really Un-Tethered?*, JF [read] | Traces USDT-to-BTC flows across chains to a single large Bitfinex account | Shows that one large player can be identified and its price impact measured |

### S2. Account / entity classification with ML
| Work | Contribution | Relevance |
|---|---|---|
| Ethident (arXiv 2203.09360) [snippet] | Hierarchical graph attention plus contrastive self-supervision for account de-anonymization | Labels: exchange, phishing, mining, ICO, **not** fund/MM |
| IGT4ETH, AAAI 2026 [snippet] | Pre-trained graph transformer for account classification | Same label set (exchange/phish/mining/ICO) |
| EH-GCN [snippet] | Notes the Ethereum account graph is **heterophilous** | Standard GNN assumptions break |
| Niedermayer et al. 2024, *Detecting Financial Bots on Ethereum* (arXiv 2403.19530) [snippet] | 83 per-wallet features. Exchange and deposit wallets are easy to identify | Feature template. Bots are the main confounder for institutions |
| StableAML (arXiv 2602.17842) [snippet] | Tree ensembles beat GNNs for behavioural wallet detection | Suggests tabular features are a strong baseline |
| arXiv 2607.27350, leakage-aware evaluation [snippet] | XGBoost on aggregate features beats sequence models once leakage is controlled | **Evaluation hygiene** matters, see G9 |

### S3. Market microstructure on DEXs: "sophisticated" flow defined by behaviour
| Work | Contribution | Relevance |
|---|---|---|
| Capponi, Jia & Yu, *Price Discovery on Decentralized Exchanges*, RFS 2026 [snippet] | High-priority-fee DEX flow has a permanent price impact (4–8 bp per 1 sd). Informed traders "jump bid" in the mempool | Fees are a **behavioural signature of informed flow** |
| Capponi, Jia & Yu, *Blockchain Private Pools and Price Discovery* [snippet] | Private order flow harms price discovery | Institutions moving to private mempools reduces observability |
| Aquilina, Foley, Gambacorta & Krekel 2024, BIS WP 1227 [snippet] | Uniswap V3 LPs: a small group of "sophisticated (institutional)" participants holds ~80% of TVL and earns more | "Institutional" is **inferred from behaviour and position size**; no identity ground truth stated |
| Lehar, Parlour & Zoican [snippet] | Large LPs dominate low-fee pools and react to informed order flow | Size-based segmentation |
| SNB working paper 2026 (Klein et al.) [snippet] | LP mints and burns on Uniswap V3 predict returns | Signal from sophisticated LPs |
| Wu, Sui, Thiery & Pai 2025 (arXiv 2507.13023) [snippet] | CEX-DEX arbitrage heuristics. 3 searchers capture ~75% of volume and value | Closest work on market-maker-like actors, but framed as "searchers", not identified firms |
| Barbon & Ranaldo [snippet] | CEX vs. AMM market quality | Background |

### S4. Market integrity and large-player behaviour
| Work | Contribution | Relevance |
|---|---|---|
| Cong, Li, Tang & Yang 2023, *Crypto Wash Trading*, Mgmt Sci [read] | Benford's law, size rounding and tail tests. >70% of unregulated-CEX volume is fake | **Statistical fingerprints of size distributions** carry over to institutional detection (round lots) |
| Insider trading on Coinbase listings (Coinbase-sample study, via CoinGeek) [snippet] | 10–25% of listings show pre-announcement wallet accumulation | Shows wallets can be linked to informed traders |

### S5. Institutional adoption: measured mostly *off-chain*
| Work | Contribution | Relevance |
|---|---|---|
| OECD 2022, *Institutionalisation of crypto-assets and DeFi–TradFi interconnectedness* [read] | Uses **transactions > $1M** as the institutional proxy. They were the largest share of DeFi activity in 2021 | The default proxy. Never validated |
| *Are institutional investors marching into the crypto market?*, Econ Letters 2022 [snippet] | Uses 13F holdings of crypto securities, not chain data | Off-chain ground truth |
| Kogan, Makarov, Niessner & Schoar 2024, *Are cryptos different?*, JFE [read: bibliographic only] | Retail brokerage data | Retail side of the contrast |
| Campbell, Ramadorai & Schwartz 2009, *Caught on Tape*, JFE [read] | Infers **daily** institutional flow from trade sizes, **calibrated against quarterly 13F holdings** | **Best methodological template from TradFi.** It has no on-chain counterpart yet (G5) |
| Lee & Radhakrishna 2000, *Inferring investor behavior*, JFM 3(2) [biblio; figures via Campbell et al.] | Validates trade-size cutoffs against TORQ identity data (144 NYSE stocks, 3 months). A $20k upper cutoff in small stocks: 84% of individual trades fall below it | Same idea: test the proxy against real identities |

### S6. The post-2024 institutional regime (ETFs, RWAs, stablecoins)
| Work | Contribution | Relevance |
|---|---|---|
| Luo, Tinn, Ferreira Duran, Wu & Liu, *Decoding RWA Tokenized U.S. Treasuries* (arXiv 2507.14808, ICBC 2026) [read: abstract] | BUIDL/BENJI/USDY. Role inference separates institutional treasuries, arbitrage bots and retail | **Most on-target paper found.** Ground-truth labeling not described in the abstract |
| Saggese, Sigmund, Raunig, Segalla, Haslhofer & Makridis 2026, *Stablecoins under Stress in a National Economy*, arXiv 2607.08524 [read: abstract] | Uses an Austrian **regulatory registry of CASP addresses**. ~$30B of flows: institutional by value, retail by count. Different responses to Terra, FTX and SVB | **Registry-based ground truth**, a model to copy |
| BIS WP 1359 (2026), *The anatomy of stablecoin transactions* [snippet] | ~60% of stablecoin transfers sit inside complex multi-call transactions | Naive transfer-level size proxies **misclassify** |
| ETF custody: SEC filings (Invesco Galaxy S-1), Bitwise via Crypto Briefing [snippet] | Coinbase holds custody for 9/11 spot BTC ETFs (~80% of AUM). Vault vs. trading-balance wallets | ETF activity mostly appears as **custodian-internal** movement |
| Industry: Nansen "Smart Money", Arkham, Allium wallet-type segmentation, Visa/Allium size buckets [snippet] | Proprietary labels at scale (Nansen claims 130M+ labeled addresses) | Widely used in practice, with **no published accuracy** |

## 3. Synthesis: how the field currently "detects" institutions

1. **Size proxies.** Transactions > $1M (OECD), or size buckets (Visa/Allium). Cheap, but untested and confounded by exchange shuffles, flash loans, bridges and atomic multi-call transactions.
2. **Behavioural segmentation.** Position size, LP strategy, fee bidding (BIS 1227, Capponi et al., Lehar et al.). These identify *sophistication*, not *identity*.
3. **Label propagation from known entities.** Clustering plus seed labels (Makarov–Schoar, Griffin–Shams, vendors). Accurate for intermediaries, weak for principals, and proprietary.
4. **Off-chain disclosures.** 13F filings, ETF holdings, registries (Saggese et al.). These give real ground truth but are seldom linked back to on-chain flows.

## 4. Gaps

**G1. No validated ground truth or benchmark for "institutional".**
Every on-chain study uses a proxy (size, behaviour) or proprietary labels, and none reports
precision or recall against known identities. No independent audit of Nansen/Arkham/Etherscan label accuracy was found.
→ *Contribution:* an open, point-in-time labeled dataset, and an accuracy audit of the $1M proxy and of vendor labels.

**G2. Taxonomy collapse.**
ML work classifies *exchange / phishing / miner / ICO*. Finance work says "institutional" when it
means "large" or "sophisticated". No paper separates **principal institutions** (fund, MM, ETF,
treasury) from **intermediaries** (CEX, custodian) acting for them.
→ *Contribution:* a role taxonomy with beneficial-owner vs. infrastructure layers.

**G3. The custody wall.**
Institutions mostly hold through qualified custodians (Coinbase ≈80% of BTC ETF AUM), with
omnibus wallets and off-chain internal ledgers. MPC signatures look the same as single-key ones.
On-chain detection therefore sees the custodian rather than the client. No academic work links
**reported ETF creations/redemptions to custodian on-chain movements**.
→ *Contribution:* an event study of daily ETF flow data (issuer holdings files) against labeled custodian wallet movements, to measure what share of institutional flow is visible on-chain at all.
→ *Status (2026-10-16):* pilot done for Bitwise BITB, whose issuer published its Coinbase Custody addresses (recovered from
Wayback captures, `data/labels/bitb_custody.csv`). About 99% of its reported flow is visible on-chain, mostly one day after the
trade. For this fund custody does **not** hide the flow; what is missing for other funds is the address labels. See
`research/literature-review/` Section "G5c pilot".

**G4. Size proxies ignore transaction structure.**
BIS WP 1359 shows that most stablecoin transfers are legs of composite transactions. Flash loans,
routers and aggregators inflate "large transfer" counts. No study measures how much of the
">$1M = institutional" signal is mechanical.
→ *Contribution:* net value per transaction (atomic netting) before applying size proxies.

**G5. No "Caught on Tape" for crypto.**
TradFi calibrates high-frequency trade-size proxies against low-frequency *disclosed holdings*
(Campbell–Ramadorai–Schwartz, Lee–Radhakrishna). On-chain finance has the high-frequency data, and
the low-frequency disclosures exist too: 13F filings of crypto-ETF holders, ETF daily holdings, and
corporate treasury reports (10-Q/8-K). Nobody has joined the two.
→ *Contribution:* **this looks like the strongest gap**. Calibrate on-chain size and behaviour features so they predict disclosed institutional holdings changes, then use the fitted model as a daily institutional-flow index.
→ *Status (2026-10-16):* deep-dive and feasibility MVP in [`research/literature-review/`](../../research/literature-review/).
Signed exchange net outflows explain daily spot-ETF creations beyond returns, volume and lagged flows, also in
rolling out-of-sample tests, and mostly through IBIT. The signal grows over the sample, but placebo break dates show
the growth is not tied to the July 2025 in-kind change. Unsigned size buckets explain nothing. The gap is split there into G5a–G5e.

**G6. Look-ahead bias in label-based predictability claims.**
"Smart money" return claims (Nansen and similar) use labels assigned *after* the wallet proved
profitable. No academic out-of-sample test with point-in-time labels and transaction costs was found.
→ *Contribution:* point-in-time label snapshots and a clean predictability test.

**G7. The regime shift since 2024 is barely covered.**
Most empirical work uses data from 2017–2022. Spot ETFs (2024), tokenized treasuries (BUIDL
~$2–3B), digital-asset-treasury companies, and institutional stablecoin rails are covered by
only two papers (Luo et al.; Saggese et al.).
→ *Contribution:* treat permissioned tokens as **natural experiments with known holder types**.
BUIDL reportedly limits holders to KYC'd qualified purchasers, with a ~$5M minimum and a contract-level
allowlist (secondary sources; **verify in the Form D or prospectus**). If confirmed, every holder address
is a free positive label for "institutional", which addresses G1 directly.

**G8. Single-chain focus.**
Nearly all work covers Bitcoin or Ethereum L1. Institutional flow increasingly runs over L2s,
Solana, and permissioned or hybrid chains, and entity resolution across bridges is largely unstudied.

**G9. Evaluation hygiene.**
Random train/test splits leak information through shared counterparties and time. The graph is
heterophilous (EH-GCN), and tabular baselines often beat GNNs (StableAML, arXiv 2607.27350).
Institutional-detection work should use temporal and entity-disjoint splits by default.

**G10. Adversarial observability.**
Private mempools (Capponi et al.), OTC desks, address rotation and MPC custody let institutions avoid
detection, and that avoidance is itself a choice correlated with information. No paper models
*selection into observability*.

## 5. Candidate ground-truth sources (feeds `data/labels/`)
| Source | Entity types | Point-in-time? | Notes |
|---|---|---|---|
| Permissioned RWA token allowlists (BUIDL, BENJI, USDY, etc.) | tokenized_fund_holder | Yes (allowlist events on-chain) | Check eligibility rules per token |
| Issuer-published ETF / trust addresses | etf, custodian | Partly | Some issuers disclose, others do not; verify each one |
| Corporate treasury disclosures (10-K/8-K, proof-of-reserves) | corporate_treasury, cex | Yes (filing dates) | |
| Regulatory registries (Austria CASP; MiCA registers) | cex, custodian | Yes | Model: Saggese et al. 2026 |
| Court and bankruptcy filings (FTX, Celsius, Genesis, Alameda) | fund, market_maker | Yes | Alameda/FTX addresses are well documented |
| Government seizure / sale disclosures (US Marshals, German BKA) | government | Yes | |
| Vendor labels (Arkham, Nansen, Etherscan) | all | Usually no | Use as *noisy* labels and audit them (G1) |

## 6. Proposed research agenda
1. **Dataset (G1, G7).** Build the point-in-time label set from §5. Start with RWA allowlists and court-documented entities.
2. **Proxy audit (G1, G4).** Measure precision and recall of the $1M rule, before and after atomic netting, against that set.
3. **Classifier (G2, G9).** Tabular features (`onchain_inst.features`) with gradient boosting, temporal and entity-disjoint splits, multi-class over the taxonomy.
4. **Calibration to disclosures (G5).** Fit on-chain flow features to quarterly 13F changes and daily ETF holdings, and produce a daily institutional-flow index.
5. **Economic tests (G6).** Check whether the index predicts returns, volatility, or DEX liquidity, using point-in-time labels and costs.
6. **Observability (G3, G10).** Estimate what share of disclosed institutional flow is visible on-chain, and how that share has changed since 2024.

## 7. To read next
- Full text of BIS WP 1227 (exact sophisticated/retail classification rules)
- Full text of Luo et al. (arXiv 2507.14808): how roles were labeled
- Full text of Saggese et al. (arXiv 2607.08524): how retail-like vs. institutional flows are split
- Victor 2020 (FC): confirm the citation and the heuristic list
- Peer-reviewed spot-ETF price-discovery studies after January 2024 (none found; current hits are weak conference papers)
- Chainalysis Geography of Crypto reports: definition of their "institutional-size" buckets
