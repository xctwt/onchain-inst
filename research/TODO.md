# TODO

Working list for the G5 deep-dive (`research/literature-review/`). Updated 2026-11-20.
Gap labels (G5a–G5e) refer to Section 5 of `main.tex`.

## Now: finish the MVP

- [x] Blockchair event-sample download: 45 of 46 dumps. 2025-10-11 (the day after a quiet day) is missing, and a
      rerun of `scripts/g5_fetch_blockchair.py` would fetch it (~5 min).
- [x] Layer C interpreted in `sections/06-mvp.tex`. There are about twice as many ≥$10M transactions on large-inflow days
      as on quiet days, and their USD share is higher on inflow than outflow days. Only two of 20 tests pass Bonferroni,
      and there are no volatility controls, so the result is descriptive.
- [ ] Add volatility controls to Layer C, or fold it into a regression with the full daily Blockchair series once
      a node or BigQuery is available (see G5a).
- [x] The stray `data/interim_fetch.log` no longer matters: it is untracked and `*.log` is gitignored.
- [x] Install a TeX engine and compile `main.tex`. Tectonic 0.17 is in `%LOCALAPPDATA%\Programs\tectonic`.
      The build has no overfull boxes and no BibTeX warnings. `tab:g5-signed` now puts t-statistics on their own row.
- [x] Commit the worktree branch `research/g5-caught-on-tape` and open a PR (#2, merged). `generated/` is committed.
- [x] Commit this follow-up work and open a PR (#3, merged; G5c in #5).
- [x] Fix the polars deprecation: `Expr.cut` in `g5/buckets.py`. Replaced with plain edge comparisons rather than
      the experimental `bin_intervals`, and added a test for the bin edges.

## Verify the literature

Entries marked `snippet` or `memory` in `references.bib` must be checked before anything is cited.

- [x] Campbell, Ramadorai & Schwartz 2009: the design in Section 3.3 matches the full text of NBER WP 11439
      (19 Lee-Ready-signed dollar bins, quarterly 13F changes). The JFE version is not checked.
- [x] Lee & Radhakrishna 2000: TORQ figures added to Section 3.2, taken from Campbell et al.'s summary. The original
      article is paywalled.
- [x] Barber, Huang, Jorion, Odean & Schwarz 2024: the figures match the abstract. JF 79(4), 2403-2427.
- [x] Boehmer, Jones, Zhang & Zhang 2021: JF 76(5), 2249-2305, confirmed.
- [x] Mazur & Polyzos: published in J. Alternative Investments 27(4). The 95% R² is from the price level on
      cumulative flows, i.e. levels on levels.
- [x] Lim 2026 (2026-11-20): abstract verified via CrossRef (`10.2139/ssrn.6592830`, earlier version `6564338`; SSRN direct page still returns 403). Confirms 53 bps/$100M OLS (74 bps IV) same-day impact, temporary daily impact masked by flow autocorrelation, and Databento ETF/price data (no on-chain data). Note: SSRN 5452994 is Mazur & Polyzos (2025), not Lim (2026).
- [x] Makarov & Schoar 2020: a common component of signed volume explains 80% of returns. JFE 135(2), 293-319.
- [x] Anastasopoulos et al. 2026: JFM 79, 101047 (the DOI resolves).
- [x] Anastasopoulos et al. 2026 (2026-11-20): confirmed from the EFMA 2025 conference PDF (`OrderFlowpaper.pdf`, pp. 10–11) that the 11-currency "world order flow" is signed cryptocurrency exchange volume from CryptoCompare denominated in G10 currencies + KRW (82 coins, 300+ exchanges), NOT FX order flow. Paper description updated.
- [x] Philadelphia Fed WP 26-42: read. The authors are Hazen, Jagtiani and Mester, and the title is "How Do Large,
      Sophisticated Cryptocurrency Trades Impact Broader DeFi Market Dynamics?". The $50M whale rule is confirmed.
- [x] Saggese et al. 2026: the exact title is "Stablecoins under Stress in a National Economy: ..." (the old one was
      paraphrased).
- [x] Coinbase share of ETF custody (~80%) (2026-11-20): rebuilt directly from all 11 active US spot-bitcoin ETFs' Q3 2026 Form 10-Q filings (as of 2026-09-30; 1,279,972 BTC total; DEFI liquidated/deregistered Aug–Sep 2026). Coinbase Custody holds 81.39% (1,041,795 BTC) as sole active custodian (IBIT, GBTC, BTC, BITB, EZBC, BTCO, BTCW) and up to 85.69% (1,096,805 BTC) including funds with undisclosed multi-custodian splits (ARKB, HODL, BRRR). FBTC (14.31%, 183,167 BTC) uses Fidelity Digital Assets. Updated Section 4.
- [x] NYDIG 13F ownership (2026-11-20): original 17 May 2024 piece by Greg Cipolaro read in full via Wayback Machine (`20240525091017id_`); 80.7% (~81%, $47.6B) non-filers and 8.0% ($4.7B) hedge funds confirmed directly.
- [x] Remaining `snippet`/`memory`/pages entries in `references.bib` (2026-11-20):
      - `lee1991inferring`: verified via CrossRef (`10.1111/j.1540-6261.1991.tb02683.x`, JF 46(2), 733–746).
      - `griffin2020untethered`: pages 1913–1964 verified via CrossRef (`10.1111/jofi.12903`).
      - `cong2023wash`: pages 6427–6454 verified via CrossRef (`10.1287/mnsc.2021.02709`).
      - `sec2025inkind`: full Press Release 2025-101 (29 July 2025) verified via Wayback Machine (`20250729230432id_`).
      - `arkham2024etf`: full announcement (31 Jan 2024) verified via Wayback Machine (`20241208010737id_`).
      - `bis1359`: verified on `bis.org/publ/work1359.htm` (11 June 2026); added five named authors (Schär, Kosse, Rice, Shirakami, Siridhasanakul) and sharpened Section 2 claim ("nearly 60% of Ethereum stablecoin transfer events occur inside complex, multi-step transactions").
      - `capponi2026price`: verified via CrossRef (`10.1093/rfs/hhag002`, RFS Advance Access 19 Jan 2026; still no volume/issue/pages); sharpened Section 2 ("informed" traders).
      - `aquilina2024decentralised`: verified on `bis.org/publ/work1227.htm` (19 Nov 2024; no journal version found).
- [ ] Optional: replace the NYDIG figure with our own EDGAR count (this overlaps with G5e).
- [x] Search again for any 2026 paper linking ETF flows to on-chain or custody data (2026-11-20): searched arXiv, OpenAlex, CrossRef, NBER/Fed/BIS. No paper calibrates on-chain/exchange/custody proxies against disclosed ETF flows. Closest 2026 working papers (abstracts read via CrossRef): Kuczara (2026, `10.2139/ssrn.6280358`, tests 47 on-chain metrics before/after ETF launch without ETF flow data) and Fabuš et al. (2026, `10.2139/ssrn.7545019`, timestamp alignment and cash vs. in-kind regimes without on-chain data).
- [x] Look for an academic study of the "Coinbase premium" (2026-11-20): searched arXiv, OpenAlex, CrossRef, and web. Still no peer-reviewed academic study found—only industry indicators (e.g. CryptoQuant Coinbase Premium Index); closest peer-reviewed papers study regional premia such as the Kimchi premium.
- [x] Literature expansion (2026-11-20): added and verified 18 references across Sections 2–4 (each checked via CrossRef DOI metadata and an authoritative abstract from CrossRef, RePEc/EconPapers, OpenAlex, arXiv, SpringerLink, or BIS):
      - Clustering & transaction graph (Section 2): `reid2013anonymity`, `ron2013quantitative`, `meiklejohn2013fistful`, `harrigan2016unreasonable`, `moser2022resurrecting`.
      - Trade-direction signing audits (Section 3): `ellis2000accuracy`, `easley2012flow`, `chakrabarty2015evaluating`.
      - Pre-ETF vehicles, futures basis, and spot ETFs (Section 4.1): `almudhaf2018pricing`, `chen2025market`, `hornback2025spot`, `schmeling2026crypto`.
      - Crypto network factors and retail vs. large-holder flows (Section 4.2): `liu2021risks`, `auer2026crypto`.
      - ETF creation/redemption and AP mechanics (Section 4.3): `bendavid2018etfs`, `petajisto2017inefficiencies`, `pan2017etf`, `evans2026operational`.

## Next research steps (from Section 7)

### G5c: how much ETF flow is visible on-chain (highest payoff)
- [x] BITB pilot (Section `sec:g5c`, `scripts/g5c_*.py`). There are 165 issuer-published addresses, recovered from
      93 Wayback captures and saved to `data/labels/bitb_custody.csv`. Reported holdings match the on-chain
      balance one day later (median gap 0 BTC), and 99.4% of cumulative flow is visible. The daily visibility share
      is 1.01: 0.95 before in-kind and 1.13 after, a difference within noise. After in-kind, settlement concentrates on t+1.
- [ ] Test Arkham's ETF labels against the BITB list: how many of the 165 addresses do they recover, and how
      soon after first use?
- [ ] Repeat for the other funds with vendor or clustering labels. Compare against daily issuer holdings
      (iShares `asOfDate` CSV, Fidelity, etc.).
- [ ] BITB: replace Farside $ flows with shares-outstanding × BTC-per-share from the archived pages or issuer
      files, to remove the price-conversion noise in the share estimate.
- [ ] The public BITB addresses receive dust deposits on weekends. Check whether anything else (beyond dust) is
      unexplained.

### G5a: full calibration
- [ ] Replace aggregate exchange net outflow with signed flows split by counterparty type (exchange,
      custodian, ETF wallet, unlabeled) and by size bucket.
- [ ] Fit with regularisation. Evaluate on later data and on held-out funds.
- [ ] Get the full transaction history: a Bitcoin node or BigQuery `crypto_bitcoin`, instead of the throttled
      Blockchair dumps.

### G5b: how errors in direction (exchange labels) affect the estimate
- [ ] Rerun with each label set: Coin Metrics, Santiment, our own clustering.
- [x] Drop labels on purpose and trace the degradation. Done on BITB's known addresses (`g5c_visibility.py`, V4): the
      visibility share falls roughly one-for-one with coverage (0.90 / 0.77 / 0.50 / 0.24 at 10 / 25 / 50 / 75% dropped).
- [ ] Same for *exchange* labels in the G5a/MVP regression. That needs address-level exchange labels rather than
      vendor aggregates.

### G5d: timing
- [ ] Align on-chain data in hours to the US trading session and the 4 pm ET NAV, instead of UTC days.
- [ ] Estimate, per fund, the delay between a creation and the coins reaching custody. Done for BITB: 18% same day,
      68% at t+1 and 10% at t+2, with t+1 dominating after in-kind. Other funds need labels (see G5c).
- [ ] Explain the negative pre-trade coefficients. Day t−2 is significant (t = −3.45 in the robustness run), and
      day t−1 is small. Do coins flow *onto* exchanges two days before large creations (AP or market-maker
      positioning, or flows that front-run the price moves ETF demand chases)?

### G5e: other disclosed sources
- [ ] Quarterly 13F changes in ETF ownership, taken from EDGAR.
- [ ] Corporate-treasury purchases in 8-K and 10-Q filings, e.g. Strategy.
- [ ] Holder lists of permissioned tokenised funds (BUIDL and others). Confirm the eligibility rules in the
      Form D or prospectus.
- [ ] ETH spot ETFs: repeat the analysis on Ethereum.

### Economic tests (later)
- [ ] With a calibrated daily index: does it predict returns and volatility, and does it move opposite to retail
      flow? Use point-in-time labels only (gap G6).

## Robustness checks for the current MVP
- [x] Control for the trend in the in-kind split (`scripts/g5_robustness.py`, R1). Result: no break at the rule
      change. 41% of placebo break dates show a rise at least as large, and the interactions are not
      significant. The text and abstract now say "grows over time" rather than "quadruples after in-kind".
- [x] Repeat per fund (R2). IBIT carries the signal and ARKB is weak. FBTC (Fidelity custody) and GBTC show none.
- [x] Verify each fund's current custodian(s) from Q3 2026 10-Q filings (2026-11-20): IBIT, FBTC, GBTC, and BITB remain actively custodied with their launch primary custodians (IBIT/GBTC added Anchorage as additional/alternative; FBTC added BitGo as additional); ARKB now splits custody across Coinbase, BitGo, and Anchorage without disclosing shares. Noted in Section 6.4.
- [x] Day-of-week dummies, on-chain days t−3/t−2, and HAC lags of 5/10/20 (R3). Days t and t+1 are unchanged.
- [x] Out-of-sample with daily refitting from 2025 (R4). OOS R² is 0.041 with an expanding window and 0.055 with a
      250-day rolling window.
- [ ] Use hand-built exchange flows, so the result does not depend on a vendor (links to gap G1).
