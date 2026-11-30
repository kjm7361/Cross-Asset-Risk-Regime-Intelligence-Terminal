# Milestone 3 Phase 7 · Risk Intelligence Dashboard

The dashboard brings the existing optimizer, Phase 3 risk engine, Phase 4 simulation, Phase 5 stress analytics and Phase 6 regime engine into a shared, independently loaded research workspace. It uses the project's actual historical ETF cache. The Phase 6 equivalent on GitHub `main` was `383aa2e955d70c64befd34bb7b4cceb804669818`.

## Workspaces

| Workspace | Outputs |
| --- | --- |
| Summary | Portfolio notional, volatility, drawdown, Sharpe, beta, diversification, matched-horizon VaR and ES, filtered regime ribbon, entropy and predicted probabilities |
| Exposures | Allocation treemap, capital and risk exposure by asset class, signed marginal and component contributions, concentration, asset inspector, benchmark and optional factor regressions |
| History and tails | Indexed portfolio and benchmark, rolling volatility, Sharpe and tails, drawdown, filtered regime bands, synchronized zoom, horizon histograms, confidence sensitivity and rolling out-of-sample coverage tests |
| Monte Carlo | Explicit seeded simulation, baseline and switching comparison, median and 50% and 90% fan bands, value and loss distributions |
| Stress | Eligible historical crises and selected hypothetical scenario comparisons, worst loss, attribution, covariance stress, reverse shock and direct link to the Stress Testing Laboratory |
| Regime comparison | Unconditional, current filtered, user-selected and predictive mixture risk, effective samples, conditional portfolios and switching simulations |
| Cross-asset | Covariance and correlation matrices, rolling cross-asset pair, correlation network and directional changes in pairwise correlation |
| Reproducibility | Cache provenance, full-precision configuration, per-panel timestamps and status, and JSON or CSV export |

## API and methodology

- `POST /api/risk/dashboard/history` fits descriptive trailing risk through each plotted close. Historical tails compound daily returns over the specified horizon. The expected shortfall integrates the tail probability mass used by Phase 3.
- `POST /api/risk/dashboard/dependencies` uses the selected portfolio covariance estimator. Rolling pair and graph controls set an independent correlation lookback. Correlation inferred from covariance is unitless. The covariance chart displays squared percentage points per day.
- An optional `as_of` on optimization, risk, and backtest estimates restricts data before model input construction. Backtest `forecast_from` limits scored periods while preserving earlier returns for training. The dashboard scores nonoverlapping realized holding periods and plots exceptions on their realized end dates.
- The dashboard uses daily returns and applies target weights at each observation. Every export includes endpoint-level configuration and result provenance. Published historical prices may incorporate provider revisions.

## Verification and reproducibility

- Backend command from `backend` is `.venv/bin/python -m pytest -q`.
- Strict frontend check from `frontend` is `./node_modules/.bin/tsc --noEmit --strict --incremental false`.
- Production frontend build uses `npm run build`, with `NEXT_PUBLIC_API_URL` set when using a nondefault backend port.
- Frontend state tests use `node --test tests/dashboard-state.test.mjs`. The browser suite uses `node tests/risk-dashboard.browser.mjs` with Chrome DevTools remote debugging enabled. Its default test URLs are frontend `http://localhost:3007`, API `http://localhost:8007`, and Chrome DevTools `http://localhost:9223`. Override with `DASHBOARD_BROWSER_URL`, `DASHBOARD_API_URL`, and `DASHBOARD_CHROME_URL`. The backend must allow the configured frontend origin.

## Verification results

- Backend suite: **186 passed** in 4.63 seconds, including the 182 prior tests and four dashboard tests. The added tests cover analytical volatility and tails, future-price invariance of optimizer and dashboard inputs, chronological backtest scoring, and selected covariance with constant-asset handling. The suite emitted upstream dependency warnings.
- Frontend request and export tests: **5 passed**. Strict TypeScript and the Next.js production build both passed.
- The Chrome production workflow verified the optimizer weight handoff, actual API metric values, the regime forecast, factor exposure, explicit Monte Carlo and switching runs, three stress scenarios, covariance and reverse stress, historical backtesting, cross-asset correlation, both exports, a forced calculation error and retry, stale result exclusion, tablet layout, and keyboard focus. Existing analytical workspaces loaded during browser regression checks.
- Real ETF example using cached dataset `ds_d899a3c8b3de`. The minimum-variance allocation used exact weights of 0.13939300706314506 SPY and 0.8606069929368549 IEF. At a five-trading-day horizon, 95% confidence and 1,000,000 notional units, historical VaR was **1.4065%**, historical expected shortfall **1.6346%**, and the seeded 1,000-path Gaussian Monte Carlo VaR **1.4587%**.

## Source changes

The backend adds `app/dashboard` and `tests/test_risk_dashboard.py`, registers the new chart routes, and extends existing risk and optimizer inputs with optional chronological cutoffs. The frontend adds five dashboard component modules, three state/API modules, and two test files. The shared workspace, navigation, Portfolio Laboratory, chart accessibility and stylesheet contain the remaining integration changes.

## Limitations

A fixed-weight historical replay or backtest represents a hypothetical allocation. Historical regime bands use forward probabilities under a single model fitted at the displayed as-of origin, so the bands are descriptive and can change when the fit origin changes. Dashboard regime forecasts use the filtered probability at that origin. Phase 6 one-day tails and Phase 5 one-day covariance shocks have their own labeled horizon. Sparse regimes can leave inputs unavailable. Correlation is descriptive, and coverage p-values do not establish model accuracy.

History charts and the scored backtest are bounded to 756 visible daily observations. Simulation fan bands may be estimated from the documented retained path subset. The Phase 6 unconditional switching comparator has its own sample covariance fit. The executive Monte Carlo comparison requires matching weights, horizon, confidence, notional, dataset, covariance estimator and estimation sample. All simulations remain subject to estimation and model risk.


## Final acceptance review

- The regime ribbon presents each fitted state ID and economic label alongside its filtered and one-step predicted probabilities. The most probable state is identified in text. Historical fitted probabilities are labeled descriptive.
- Capital weights drive the nonnegative allocation treemap. Separate signed bars and tables carry marginal, component and percentage risk, including negative contributions. In the cached historical fixture through 2020-02-20, the portfolio holding 99% SPY and 1% IEF shows IEF contributing −0.23% of total volatility.
- The regime-switching comparison displays unconditional and switching results calculated on the same portfolio, horizon and seed. Browser assertions compare both displayed VaR and Expected Shortfall values with the respective API results. The methodology distinguishes the baseline sample covariance from the conditional estimator and lists the baseline sample size and paths per model.
- The browser verifies populated methodology dates, sample size and holding period against the API. The panel controls remain available through native keyboard interaction.
- The `risk-dashboard-v1` export and existing typed API contracts provide a future agent consumer with exact inputs, reproducible numerical results, warnings, dataset and model identifiers, and result timestamps. Browser verification checks those fields on the exported regime and switching results. Future interpretations can reference the named panel and versioned result without altering the quantitative output.
