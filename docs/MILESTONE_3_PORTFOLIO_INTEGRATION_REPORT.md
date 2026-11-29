# Milestone 3 · Portfolio optimization and risk integration

Phases 1–3 are complete on `milestone-3-integration`. The Phase 1 and 2 sources were unavailable in the identified checkout and remote. The authorized reconstruction adds a focused optimizer and extends the existing Portfolio Laboratory. The recovery commit `4480652` preserved the 26 verified Phase 3 files before integration.

## Delivered

- Six allocations: equal weight, minimum variance, mean–variance, risk parity, maximum diversification, and minimum historical CVaR.
- Historical, zero, and custom annual return assumptions. Sample, rolling, EWMA, and Ledoit–Wolf covariance reuse the Phase 3 estimators.
- Long-only, fully invested allocations with a default position range, per-asset overrides, asset-class exposure bounds, and turnover against previous holdings. Liquidations of unselected holdings count toward turnover.
- `POST /api/portfolio/optimize` returns optimized weights, expected return, volatility, historical VaR and ES, exposure, benchmark comparison, feasibility diagnostics, and the frontier. `POST /api/portfolio/efficient-frontier` exposes the frontier separately.
- The laboratory keeps manual risk analysis and adds asset and method selection, constraints, expected-return controls, an Optimize button, allocation and frontier charts, benchmark comparison, and solver diagnostics. Once optimized mode is active, changing assumptions recalculates the allocation and sends the full-precision weight map and shared assumptions to `POST /api/risk`.

[Optimization formulas and conventions](MATHEMATICAL_MODELS.md)

## Verification

| Check | Result |
| --- | --- |
| Full backend suite with cached historical data | 78 passed, including all 58 existing tests and 20 new optimization tests |
| Full backend suite with the bundled fallback | 78 passed |
| API integration | Optimizer → risk summary checked with all four covariance estimators, including an explicit zero-weight Ledoit–Wolf case |
| Strict TypeScript | `tsc --noEmit --strict --incremental false` passed |
| Production frontend | `npm run build` passed on Next.js 15.5.29 |
| Browser integration | Headless Chrome against the local production frontend and the live API passed |
| Prior milestone regressions | Dashboard, dataset, covariance, PCA, correlation network, HMM, and walk-forward backend checks passed |

The browser selected SPY, IEF, and GLD with at least 35% equities, at most 25% GLD, and 25% one-way turnover from the manual 60% SPY / 40% IEF portfolio. It verified chart rendering, benchmark comparison, the full-precision POST payload, settings updates, infeasibility feedback, and recovery to manual weights. The dataset was `ds_d899a3c8b3de`.

| Change | Phase 3 annualized volatility |
| --- | ---: |
| Minimum variance, sample covariance, 60 periods | 6.61% |
| Risk parity | 8.57% |
| Minimum CVaR at 95% | 6.61% |
| CVaR at 97.5% | 8.29% |
| Ledoit–Wolf covariance | 8.58% |
| 120-period window | 6.87% |
| Custom expected returns with the same CVaR objective | 6.87% |

## Files and limitations

- New backend package `backend/app/portfolio/` contains schemas, constraints, objective solvers, and routes. `backend/app/main.py` registers the router. `backend/tests/test_portfolio_optimizer.py` contains numerical, constraint, API, and handoff tests.
- `frontend/components/portfolio-optimizer.tsx` provides the controls and visualizations. The existing `portfolio-laboratory.tsx` hosts it and forwards the chosen allocation. `frontend/lib/api.ts` and `frontend/app/globals.css` provide types, request helpers, and styling.
- The README, checklist, mathematical models, and Phase 3 report document the integration.
- Risk parity is a constrained local optimization with deterministic multistart. Equal budgets can be infeasible under bounds. CVaR uses one-period historical scenarios and remains sensitive to sample size and confidence. Historical inputs are in-sample.
- At zero weight the optimizer still estimates covariance on the selected universe. The Phase 3 summary fits risk on invested assets. In the 120-period browser example, Ledoit–Wolf gave 7.10% on the selected universe and 6.87% on the invested universe. The UI labels the two figures and explains the scope when any weight is zero.
