# Ground-truth labels

One CSV per source: `address,chain,entity,entity_type,source,source_url,valid_from,valid_to`.

`valid_from`/`valid_to` matter: labels must be point-in-time to avoid look-ahead bias
(see gap G6 in `docs/literature/review.md`). `entity_type` uses `onchain_inst.taxonomy.EntityType`.

Candidate sources (see review §5):
- Permissioned tokenised-fund allowlists (e.g. BUIDL, BENJI) – every holder passed KYC/eligibility checks
- Issuer-published ETF / corporate-treasury custody addresses
- Regulatory registries of CASP addresses (cf. Saggese et al. 2026, Austria)
- Court filings / bankruptcy disclosures (FTX, Celsius, Genesis)
