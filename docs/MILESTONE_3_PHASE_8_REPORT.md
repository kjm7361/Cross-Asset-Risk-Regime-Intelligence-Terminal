# Milestone 3 Phase 8 · Mathematical validation and quantitative audit

The audit reviewed **21 model families** on branch `milestone-3-phase-8`, based on GitHub `main` at `56db7d9c48ababd2ac1604a0a09dd87b2d8189bd`. The base contains the Phase 7 implementation commit `2b956dd` and the Phase 7 acceptance review. The remote is `https://github.com/kjm7361/Cross-Asset-Risk-Regime-Intelligence-Terminal.git`.

The [validation matrix](MATHEMATICAL_VALIDATION_MATRIX.md) records equations, conventions, independent checks, coverage and severity. The [benchmark inventory](QUANTITATIVE_BENCHMARKS.md) documents seven machine-readable public references and their separation from future held-out agent evaluation. No evaluated agent should receive held-out answer keys.

## Corrections and before-and-after evidence

| Finding | Before | After |
| --- | --- | --- |
| Explicit missing sessions | Prices 100, missing, 120, 132 became returns +20%, +10%. | The first two scheduled returns are unavailable. The last is +10%. |
| Adjusted-close provenance | A missing adjusted field could select raw Close while the cache still claimed adjusted prices. | Ingestion rejects the absent adjusted field. |
| Asset beta | For asset returns twice the benchmark on three common dates and a missing fourth asset return, mixed samples reported beta about 0.47191. | Covariance and variance use the same three dates and return beta 2. |
| Legacy HMM | Validation could restart at the model prior and walk-forward predictions could initialize from only one training row. Same-day macro observations were allowed. | Conditional validation carries the training posterior. Walk-forward uses ETF proxies, refilters the training prefix and aligns state IDs. Descriptive macro features use prior-row marks. |
| Undefined HMM values | Impossible states could gain probability from a numerical floor. Absorbing states displayed an arbitrary finite duration. | Zero-probability states are preserved exactly. The API represents unbounded duration and insufficient moments as null. |
| Correlation and volatility | Undefined correlations became zero; a threshold of zero created spurious edges. Monthly network volatility used the daily annualization factor. | Undefined edges are omitted and volatility follows the sample frequency. |
| Dataset and PCA robustness | Dataset fingerprints ignored asset identity. Infinite prices passed validation. No varying PCA features could trigger an unstructured error. | Fingerprints bind the asset schema. Observed prices must be finite. PCA rejects empty standardized designs with a typed API error. |

## Real adjusted-close verification

On dataset `ds_9f1fbdd3cb0e`, SPY moved from 752.6900024414062 to 749.9199829101562 on 2026-11-10. A direct price-ratio calculation and the return pipeline both gave −0.3680159856%.

The SPY/IEF historical stress portfolio completed all eight predefined windows. The March 2020 example returned −6.0032003263%. All 20 hypothetical presets ran on the cached cross-asset universe and their monetary attribution reconciled to portfolio P&L.

With SPY, IEF and GLD selected and GLD fixed at zero, Ledoit–Wolf annualized volatility was **6.15302348%** in both optimization and the risk API when both used the selected universe. The risk API gave **5.41629151%** when the selected universe was omitted and the covariance was intentionally fit on invested assets only. This difference is expected because the shrinkage target and coefficient depend on all calibration columns. The Portfolio Laboratory and dashboard preserve the selected universe and exact weights. The changed dataset fingerprint reflects the stronger fingerprint scheme.

## Validation and limits

The backend baseline was 186 passing tests. Intermediate checks caught an invalid test constraint key and a stale validation-score variable. Those were corrected without changing the existing tests. The final suite adds analytical references, finite-difference and permutation checks, independent HMM enumeration and chronology checks, and Gaussian simulation tail comparisons with prespecified sampling tolerances.

Chronology tests mutate future observations and compare previously dated HMM probabilities, risk forecasts, conditional covariance, portfolio weights, and simulation calibration. Factor tests likewise perturb later data. These tests address computational leakage. Vendor-adjusted prices and FRED histories still lack original publication timestamps and point-in-time vintages. Historical stress using latest-vintage FRED remains a retrospective scenario. Gaussian and regime approximations, short samples, rare states, model selection uncertainty and constraint-dependent local solver behavior also limit inference.


## Final verification

- All 209 backend cases passed, including all 186 existing cases and 23 new audit cases. Suite runtime was 5.13 seconds. Upstream dependency warnings remain.
- The five frontend tests, strict TypeScript check and Next.js production build passed.
- Production Chrome passed the optimizer handoff, live summary values, filtered and predicted probabilities, signed exposure, historical VaR backtest, simulation and switching comparison, stress workflows, error and stale handling, keyboard and tablet checks, and numerical JSON/CSV export. The checked five-day 95% historical VaR was 1.40652763% and seeded Gaussian Monte Carlo VaR was 1.45870409%.
- The final source review identified no unresolved critical or high code findings within the available-data scope. Original vendor vintages and release timestamps are unresolved research limitations. Phase 9 was not started.

## Final acceptance review

All 21 families in the validation matrix were checked for implementation, references, test evidence and limitations. Invariants are tested with deterministic parameter sweeps and metamorphic comparisons, including Euler reconciliation, finite-difference sensitivities, asset permutation, future-data mutation and fixed-seed reproducibility. This uses pytest without adding a Hypothesis dependency.

The seven independent numerical fixtures passed. Four public machine-readable critique cases now supplement them, with a separate contract test. The final backend suite passed all 210 cases, including the original 209. All five frontend tests, strict TypeScript, the production build and the Chrome integration workflow passed. No critical or high code findings remain open within the observed-cache scope. Vendor vintage and exact release-time availability remain unverified. Phase 9 remains pending.
