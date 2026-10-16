# Ground-truth labels

One CSV per source: `address,chain,entity,entity_type,source,source_url,valid_from,valid_to`.

`valid_from`/`valid_to` matter: labels must be point-in-time to avoid look-ahead bias
(see gap G6 in `docs/literature/review.md`). `entity_type` uses `onchain_inst.taxonomy.EntityType`.

Label sets:
- `bitb_custody.csv`: Bitwise Bitcoin ETF (BITB) custody addresses at Coinbase Custody, as published by the
  issuer on bitbetf.com from January 2024 and recovered from Wayback Machine captures by
  `scripts/g5c_fetch_bitb.py`. `valid_from`/`valid_to` are the first and last "Data as of" dates on which the
  issuer listed the address; an empty `valid_to` means it was still listed in the last capture with addresses.

Candidate sources (see review §5):
- Permissioned tokenised-fund allowlists (e.g. BUIDL, BENJI) – every holder passed KYC/eligibility checks
- Issuer-published ETF / corporate-treasury custody addresses
- Regulatory registries of CASP addresses (cf. Saggese et al. 2026, Austria)
- Court filings / bankruptcy disclosures (FTX, Celsius, Genesis)
