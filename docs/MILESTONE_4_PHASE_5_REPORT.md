# Milestone 4 Phase 5 · Regime-aware portfolio strategies

Verified implementation 1344e10956149583344beb32ff9b8a25b52506ca on milestone-4-phase-5 extends local Phase 4 commit 9cb538b. The default technical replay used frozen snapshot b2cf62c27d1e5e43f72c7999151b5033409a60506c75ac4668e4b9d9d1a00d2f, 11 primary ETFs, monthly signals and refits, seed 42, two states, a 1,000-feature fit, 252-session conditional estimates and minimum ESS 30. See the [strategy contract](REGIME_AWARE_STRATEGIES.md), [mixture derivation](PREDICTIVE_MIXTURE_METHODOLOGY.md) and [verification record](REGIME_STRATEGY_VALIDATION.md).

## Provisional gross validation results

January 2018 through December 2021. Initial NAV is one. Volatility uses daily sample standard deviation times √252. Drawdown is relative to the running peak. Half-L1 turnover is cumulative including opening cash. No costs were applied. Fallback counts distinguish executable signals from all decisions including the terminal signal.

| Arm | NAV | Gross return | Volatility | Drawdown | Turnover | Executable fallbacks | All fallbacks |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| D | 1.1810 | 18.10% | 4.74% | -10.13% | 2.877 | 0/48 | 0/49 |
| E | 1.1795 | 17.95% | 4.71% | -10.07% | 2.735 | 0/48 | 0/49 |
| F | 1.2433 | 24.33% | 5.68% | -11.18% | 1.821 | 0/48 | 0/49 |
| R1 | 1.1928 | 19.28% | 4.73% | -9.97% | 6.253 | 0/48 | 0/49 |
| R2 | 1.1938 | 19.38% | 4.72% | -9.97% | 6.106 | 0/48 | 0/49 |
| R3 | 1.1910 | 19.10% | 4.66% | -10.01% | 4.729 | 2/48 | 3/49 |
| R4 | 1.1871 | 18.71% | 4.60% | -9.88% | 3.888 | 2/48 | 3/49 |
| R5 | 1.3306 | 33.06% | 6.04% | -10.08% | 5.618 | 2/48 | 3/49 |
| R6 | 1.2224 | 22.24% | 4.78% | -9.20% | 5.989 | 2/48 | 3/49 |

Each arm recorded 49 successful decisions, 48 fills, 48 executable forecasts including fallback forecasts, and 1,007 daily returns across 1,008 sessions. There were zero missed decisions, delayed or cancelled orders, missing marks or constraint violations. D/R1, R1/R2, E/R3, R3/R4 and F/R5 each paired 1,007 of 1,007 dates. All 49 scheduled HMM fits per regime replay converged. Identical calibration requests reused cached fits.

## State support and fallback

| Arm | Minimum ESS | Median ESS | Maximum ESS | Mean Calm occupation | Mean Stress occupation |
| --- | ---: | ---: | ---: | ---: | ---: |
| R1 | 0.000 | 126.000 | 252.000 | 0.523 | 0.477 |
| R2 | 1.175 | 129.374 | 252.000 | 0.523 | 0.477 |
| R3 | 1.175 | 129.374 | 252.000 | 0.523 | 0.477 |
| R4 | 1.175 | 129.374 | 252.000 | 0.523 | 0.477 |
| R5 | 1.175 | 129.374 | 252.000 | 0.523 | 0.477 |
| R6 | 1.175 | 129.374 | 252.000 | 0.523 | 0.477 |

ESS summaries pool both states on the 48 executable signals, including unused states for R1 and R2. Occupation averages are scheduled forecast weights. R1 and R2 allocate using the selected current state. R3–R6 required both states and used E on 2021-10-29 and 2021-11-30 with Stress ESS 1.31 and 1.18. The terminal 2021-12-31 signal also triggered E at ESS 3.19. Every fallback target matched the same-date E ledger.

Default R3 had 100% daily paired coverage and 4.17% fallback on executable dates, or 6.12% including the unfilled terminal decision. Both conventions satisfy the 10% ceiling. Its excess turnover per fill versus E was approximately 0.042. These are technical checks only. Candidate search, common forecast-loss selection, net Sharpe comparisons and inference remain pending.

## Local resource measurements

| Arm | Replay s | Fit s | Filter s | Moments s | Mixture s | Solver s | Peak MiB | HMM hits |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| D | 1.267 | 0.000 | 0.000 | 0.046 | 0.000 | 0.130 | 276.8 | 0 |
| E | 0.994 | 0.000 | 0.000 | 0.085 | 0.000 | 0.092 | 295.9 | 0 |
| F | 2.355 | 0.000 | 0.000 | 0.092 | 0.000 | 1.225 | 295.9 | 0 |
| R1 | 4.208 | 0.997 | 2.000 | 0.015 | 0.005 | 0.096 | 324.7 | 0 |
| R2 | 3.140 | 0.003 | 2.020 | 0.014 | 0.005 | 0.095 | 349.5 | 49 |
| R3 | 3.194 | 0.003 | 2.013 | 0.014 | 0.009 | 0.090 | 369.9 | 49 |
| R4 | 3.173 | 0.003 | 2.006 | 0.015 | 0.009 | 0.088 | 390.5 | 49 |
| R5 | 4.078 | 0.003 | 2.012 | 0.015 | 0.009 | 1.007 | 411.1 | 49 |
| R6 | 3.409 | 0.003 | 2.070 | 0.015 | 0.010 | 0.184 | 421.5 | 49 |

Single process in table order. Replay includes input reads and accounting after reader construction. Stage times are cumulative, with fit time including cache lookup, filtering including training posterior computation and moments including conditional covariance. Solver timing includes optimizer construction and diagnostics. Separate E fallback costs appear in total time. RSS is a cumulative high-water mark. Timings depend on cache state and local load.

Adjusted closes may be revised. Original release times and vintages are unavailable. ETF selection and survivorship bias remain. FRED was excluded. The previously visible quarantine cannot support a fresh confirmatory claim. No locked strategy outcomes were computed.

## Local artifact IDs

- D · 2eb943ad-fa69-4cec-a208-0e976bea3fcc
- E · f2101b8b-5888-42d9-9172-9b84ce7f9830
- F · 402ceef6-724b-4297-a5f5-d37b4fd8989f
- R1 · 75c15bf0-8c88-43e3-a8d0-21d389c08538
- R2 · 4f7c6ac7-98a9-4929-a434-670d86a4a92e
- R3 · 1c7374ef-7de1-46ff-97f2-a776a412fec5
- R4 · 4ebff3fb-56b1-4110-a299-9afd61142114
- R5 · 22b633a1-4325-4d88-ba69-fd6ca116952b
- R6 · 4e8cdf01-c2ef-4d6d-adfe-9fe2bcb5d488
