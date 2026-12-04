# Research data protocol

## Inspected source and eligibility

The cached Yahoo Finance dataset contains 5,499 daily price rows from 2005-01-03 through 2026-11-10. The schema-aware dataset identifier is `ds_9f1fbdd3cb0e`. Its full SHA-256 is pinned in the [design manifest](../research/configs/m4-phase1-design-v1.json). Phase 1 checked coverage metadata and session dates only for the new experiment. No strategy, empirical return, or risk-performance result was computed for the proposed locked partition.

| Group | ETF tickers | First observed adjusted close in the inspected cache |
| --- | --- | --- |
| Equity | SPY, QQQ, IWM, EFA, EEM | 2005-01-03 for each |
| Government bonds | TLT, IEF, SHY | 2005-01-03 for each |
| Corporate bonds | LQD, HYG | LQD on 2005-01-03, HYG on 2007-04-11 |
| Commodities | GLD, SLV, USO, DBC | GLD on 2005-01-03, SLV on 2006-04-28, USO on 2006-04-10, DBC on 2006-02-06 |
| Listed real estate | VNQ | 2005-01-03 |
| Currency | UUP | 2007-03-01 |

These are observed starts bounded by the retrieved sample, not legal inception dates. The primary fixed universe includes the 11 ETFs present at the source grid start: SPY, QQQ, IWM, EFA, EEM, TLT, IEF, SHY, LQD, GLD and VNQ. Fit features use SPY, IEF, SHY, LQD and HYG regardless of whether a feature ticker is traded. The earliest common feature price date is 2007-04-11, with 4,929 source sessions through the last observation. The broader all-16 universe is exploratory and also begins no earlier than 2007-04-11. Its broader asset classes improve scope while reducing early coverage. Calendar date counts alone do not establish complete-case eligibility.

Require at least 504 complete adjacent predecision daily return observations for an eligible common asset universe and at least 98% complete scheduled observations during the preceding 756 scheduled sessions, or the available prefix at initial eligibility. The HMM requires additional feature warmup and its independent training minimum. Determine eligibility at signal time, never with later returns. Fix the primary asset list before validation, leaving any skipped decision explicit. A future independently specified dynamic universe is a separate design. The selected market proxies and survival to dataset collection create survivorship and selection bias. The panel omits many historical substitutes, delistings and funds that never survived to selection.

## Preparation rules for Phase 2

- Store provider retrieval time, adjustment field, immutable input payload digest, normalized table digest, dataset ID and approved redistribution instructions. Archive FRED separately if used. Main analysis uses ETF proxy features and avoids revised FRED observation dependence.
- Normalize to exchange-session dates in America/New_York, verify unique sorted timestamps, align the calendar and keep missing sessions explicit. Reject duplicate dates and invalid quotes rather than silently aggregating. Do not pad pre-inception prices, forward-fill dependent returns, or fill missing values with zero.
- Use adjusted closes for dividends/splits as supplied by the provider. They proxy reinvested ETF returns and do not equal price-only returns or trading returns after fees, taxes and implementation costs. Use simple rₜ=Pₜ/Pₜ₋₁−1 for portfolios; compute log gₜ=ln(Pₜ/Pₜ₋₁) only for explicitly declared diagnostics or model features. Both require adjacent observed marks. No exchange timestamp or original publication vintage is available. Apply the conservative next-close fill rule even when the signal close had valid marks.
- Use 252 for primary daily annualization. The backend supports derived weekly/monthly inputs where complete periods are available, with 52 and 12 as annualization factors. They are outside the primary study. The bundled monthly demonstration is unsuitable for the proposed daily HMM, execution and inference.
- Audit coverage metadata before opening any evaluation result. Reconstruct actual overlapping coverage, confirm ETF feature histories, hash the administrative snapshot, and seal the split through the [locked policy](LOCKED_TEST_POLICY.md). Dataset preparation and measurement of missing-session eligibility remain Phase 2 work.

## Phase 2 frozen dataset

Daily arithmetic returns use adjacent expected-session adjusted-close ratios minus one. Daily log returns use the natural logarithm of the same ratio. Missing closes invalidate adjacent pairs. HMM inputs are built from the permitted prefix and model-specific fitting is deferred to the walk-forward engine. Portfolio accounting uses arithmetic returns. Monthly demonstration data is excluded. [Dataset inventory](RESEARCH_DATA_INVENTORY.md) · [Quality](DATA_QUALITY_REPORT.md) · [Separation](CHRONOLOGICAL_SPLIT.md) · [Versioning](DATASET_VERSIONING.md)
