# Milestone 3 Phase 5 · Stress Testing Laboratory

**Status: complete.** Development branch `milestone-3-phase-5` started from verified GitHub `main` at `eb9232c` (`phase 4 done`). The Phase 4 branch pointed to the same commit. The starting working tree was clean, with the optimizer, Portfolio Laboratory, quantitative risk engine, and Monte Carlo Laboratory available.

## Models and integration

- **Historical replay** uses observed ETF returns over fixed or custom windows. It validates daily coverage, compounds buy-and-hold or periodically rebalanced wealth, reconciles dollar P&L by asset, measures volatility, drawdown and observable recovery, and compares the portfolio with a selected benchmark. The existing regime engine labels the starting close using data available by that date. The replay is hypothetical when applying supplied allocations to old returns.
- **Direct and factor shocks** include 20 presets spanning equities, Treasury levels and curve slope, credit spreads, commodities, currencies, and six combined scenarios. Asset overrides, explicit modified-duration assumptions, and the OLS or ridge factor model provide configurable revaluation. Combination with modeled impacts requires explicit additive intent.
- **Distributional stress** uses PSD-preserving correlation targets, vol multipliers, and optional daily drift shifts. It reports baseline and stressed volatility, VaR and ES, diversification, and contributions. Covariance-only interventions specify a risk distribution.
- **Reverse stress** solves one bounded asset, factor, or yield shock for a target loss, reporting convergence or an unreachable target and the sensitivity grid.
- **Paired Monte Carlo** reuses Phase 4 compounding, draw generation, and tails. Gaussian and Student-t baseline and stressed runs use the same random streams and symmetric covariance factors.
- **Portfolio integration** supports manual weights, six optimizer methods, and the full-precision Portfolio Laboratory snapshot. Historical optimization is cut off at the scenario's starting close or an earlier supplied date. The comparison uses the same parameterized scenarios for each portfolio.

[Mathematical models, equations, and historical windows](MATHEMATICAL_MODELS.md)

## Historical coverage

All eight predefined windows were available for SPY and IEF with an SPY benchmark in the daily market cache. Coverage is evaluated again for each chosen universe.

| Scenario | Start close convention | End | Daily return rows |
| --- | --- | --- | ---: |
| Global Financial Crisis | 2008-09-12 | 2009-03-09 | 121 |
| European Sovereign Debt Crisis | 2011-07-01 | 2011-10-03 | 64 |
| Taper Tantrum | 2013-05-21 | 2013-09-05 | 74 |
| China and commodity turbulence | 2015-06-12 | 2016-02-11 | 168 |
| February volatility shock | 2018-02-01 | 2018-02-09 | 6 |
| COVID-19 market crisis | 2020-02-28 | 2020-03-31 | 22 |
| Inflation and rate shock | 2021-12-31 | 2022-12-30 | 251 |
| Banking turbulence | 2023-03-08 | 2023-03-31 | 17 |

## API and workspaces

| Method and route | Response |
| --- | --- |
| POST `/api/stress/historical/coverage` | Crisis and optional custom-window availability, reasons, and shock catalog |
| POST `/api/stress/historical` | Replay, attribution, benchmark, drawdown, and initial regime |
| POST `/api/stress/hypothetical` | Deterministic or factor-based P&L and contributions |
| POST `/api/stress/factors` | Fit coefficients, sample dates, units, fit diagnostics, and factor dataset identifier |
| POST `/api/stress/covariance` | Baseline and stressed covariance and one-day modeled risk |
| POST `/api/stress/reverse` | Required shock, solver status, iterations, and bounded loss curve |
| POST `/api/stress/compare` | Portfolio-by-scenario results with per-cell validation errors |
| POST `/api/stress/monte-carlo` | Baseline and conditional risk distributions with solver, data, and seed provenance |
| POST `/api/stress/saved` | Durable configuration, timestamp, dataset identifiers, and resolved weights |
| GET `/api/stress/saved` and `/api/stress/saved/{id}` | Recent configurations and individual retrieval |

The four workspaces provide a coverage-aware historical picker and custom dates, an editable scenario builder and factor sliders, a comparison heatmap with signed P&L contribution bars and a waterfall, and a reverse stress solver with a sensitivity chart. Conditional simulations compare return, loss, and terminal value distributions. Downloads include a summary CSV and a full JSON result. Temporary page state is separate from saved comparison configurations in `stress_scenarios.db` under the existing API data directory. The repository previously used local file-based market caches. SQLite adds transactional scenario persistence within that same directory.

## Historical examples and benchmarks

Local Yahoo adjusted-close cache `ds_d899a3c8b3de`. Buy-and-hold portfolio 60% SPY and 40% IEF, initial notional 1,000,000. Historical replay metadata identifies the data prefix used for the scenario.

- **COVID-19 replay:** portfolio return **−6.00%**, P&L **−60,032.00**, maximum drawdown **16.51%**, realized annualized volatility **46.73%**, and SPY return **−12.49%**. The starting regime was Market stress.
- **Combined equity/bond selloff:** SPY receives −18% and IEF uses a +100 bp yield shock at 7.5 years of illustrative modified duration. Portfolio P&L is **−138,000**.
- **Reverse stress:** a **16.67% SPY decline** reaches a 10% portfolio loss with IEF held unchanged under the specified bounds.
- **Cross-asset crowding at 35% with 1.5× volatility:** annualized volatility rises from **9.01% to 14.20%**. At 97.5%, one-day Gaussian VaR rises from **1.08% to 1.73%**, and ES from **1.30% to 2.06%**.
- **Paired Gaussian simulation** of that same covariance shock over 63 sessions, 50,000 paths per condition, seed 42: horizon VaR rises from **6.92% to 11.60%**, ES from **8.41% to 13.82%**, and probability of loss from **36.16% to 42.28%**. The median terminal values were 1,016,026.16 and 1,013,840.61.

Representative macOS arm64 FastAPI TestClient wall times, one local observation each including request processing and serialization:

| Workload | Wall time |
| --- | ---: |
| Eight historical coverage checks, first request | 168.8 ms |
| Historical replay | 14.8 ms |
| Three-factor fit | 14.7 ms |
| Covariance stress | 9.7 ms |
| Two portfolios × three scenarios | 41.7 ms |
| Paired simulations, 2 × 50,000 × 63 days | 219.3 ms |

## Verification

| Check | Result |
| --- | --- |
| Full pytest suite | 152 passed, including all 116 previous tests |
| New stress test suite | 36 passed |
| Historical and hypothetical checks | All eight crisis windows available for the example portfolio and all 20 shock presets returned HTTP 200 and reconciled P&L on the real ETF universe |
| API and persistence | Historical, hypothetical, factor, covariance, reverse, comparison, and paired simulation routes returned HTTP 200 on the local data. Scenario save returned HTTP 201. List and ID retrieval returned HTTP 200. |
| Strict TypeScript | Passed with `tsc --noEmit --strict --incremental false` |
| Production frontend | Passed with `npm run build` |
| Browser | Passed historical preset and custom replays, all four workspaces, charts, exact optimized-weight handoff, old Monte Carlo page, CSV and JSON downloads, and durable save/reload using an isolated temporary database |
| Numerical and chronological checks | Compounding, attribution, regression units, ridge/OLS, PSD, analytical tails, reverse feasibility, fixed-seed simulations, and invariance of earlier factor and risk fits to later market changes passed |

## Known limitations and scope

- FRED macro inputs use the available cache and a one-session lag. The cache can contain carried marks and lacks historical release times and vintages. Long-dated credit factor availability depends on local data coverage. ETF proxies and linear betas simplify actual market exposures.
- Duration revaluation is first-order. Factor residuals, trading costs, liquidity, and security-specific convexity are outside the deterministic scenarios. The liquidity crisis preset uses representative ETF shocks. An implied reverse shock is conditional on one direction and range.
- A historical replay is unavailable for missing daily quotes or a monthly-only dataset. Recovery is censored at the scenario end. The data provider's trading calendar bounds missing-date detection.
- Saved configurations are durable per API server data directory. Re-running them after a cache refresh may change estimates. JSON records full executed results and CSV provides the comparison summary.
- The roadmap documents proposed Milestones 6, 7, and 8. The stress API provides typed requests, numerical responses, errors, and provenance for later tooling. No agent or regime-aware risk integration was started in this phase.
