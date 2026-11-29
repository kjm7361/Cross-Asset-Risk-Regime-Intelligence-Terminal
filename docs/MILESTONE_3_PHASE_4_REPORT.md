# Milestone 3 Phase 4 · Monte Carlo Risk Simulation

Phase 4 extends the verified optimizer, Portfolio Laboratory, and quantitative risk engine. The work started on `milestone-3-phase-4` from GitHub's Phase 1–3 merge `1be041a`, which includes the verified integration commit `0b00fd0` and Phase 3 recovery commit `4480652`.

## Delivered models and portfolio integration

- Multivariate Gaussian samples correlated daily simple returns from historical, zero, or custom drift and the selected Phase 3 covariance estimator.
- Multivariate Student-t applies a common chi-square radial factor to each asset vector. Its scale matches the fitted covariance for degrees of freedom greater than two.
- Historical bootstrap draws observed complete vectors. Moving blocks preserve sequencing within each block and avoid incomplete return rows.
- Manual allocations, full-precision Portfolio Laboratory handoff, and all six Phase 1 optimization methods are supported. An explicit shared calibration universe preserves consistent covariance and observations when a selected ticker has zero optimized weight. Legacy risk API callers can omit it.
- Buy-and-hold tracks units through time. Periodic rebalancing resets target weights at the configured interval. Both compound simple returns without trading costs.
- The engine reports moments, percentiles, VaR and ES in fractions and notional units, loss and threshold probabilities, terminal values, and drawdown magnitudes. Sampling intervals and nested convergence diagnostics describe precision conditional on the fitted model.

[Mathematical models](MATHEMATICAL_MODELS.md)

## API and UI

| POST route | Result |
| --- | --- |
| `/api/simulation/run` | Risk metrics, four histograms, path fan, selected trajectories, sensitivity, and convergence |
| `/api/simulation/compare` | Gaussian, Student-t, and bootstrap metrics and distributions for one shared portfolio and calibration |
| `/api/simulation/distributions` | Risk metrics and return, loss, terminal wealth, and drawdown histograms |
| `/api/simulation/paths` | Initial value, five percentile trajectories, and eight seeded example paths |
| `/api/simulation/convergence` | Nested-prefix VaR, ES, VaR sampling intervals, and ES standard errors |

Responses record source, dataset version, cutoff and estimation dates, seed, number of paths, horizon, weights, model parameters, covariance details where applicable, assumptions, warnings, and execution time. Projection endpoints recompute from the supplied request and return only the requested summaries. Raw return arrays and full path ensembles stay server-side.

The dedicated Monte Carlo Simulation page has manual and optimizer portfolio selection, model and covariance controls, advanced parameters, and a Portfolio Laboratory handoff. Interactive charts show terminal returns, loss tails with VaR and ES, terminal values, drawdowns, the fan and selected paths, confidence sensitivity, nested convergence, and model comparisons. Model labels and the estimation period accompany the results.

## Historical example

The following uses daily adjusted quotes from cache `ds_d899a3c8b3de`, 252 returns from 2025-11-10 through 2026-11-10. The portfolio holds 60% SPY and 40% IEF, with a 21-day horizon, 20,000 paths per model, seed 42, sample covariance, a 97.5% confidence level, and 1,000,000 initial notional. Student-t uses seven degrees of freedom and bootstrap uses five-day moving blocks. The strategy is buy-and-hold.

| Model | VaR | Expected Shortfall | Probability of loss | Median terminal value | 95th-pct. maximum drawdown |
| --- | ---: | ---: | ---: | ---: | ---: |
| Gaussian | 4.4513% | 5.4010% | 41.68% | 1,005,460.13 | 4.7278% |
| Student-t | 4.4756% | 5.3991% | 41.73% | 1,005,553.74 | 4.7216% |
| Moving-block bootstrap | 3.8438% | 4.6026% | 41.77% | 1,004,804.26 | 4.1799% |

The ES Monte Carlo standard errors were 0.0567, 0.0561, and 0.0440 percentage points, respectively. These estimates belong to this sample and configuration. The Student-t result has greater VaR and slightly lower estimated ES than the Gaussian result, with the ES difference smaller than either estimated sampling standard error.

## Runtime and memory

Single local FastAPI TestClient observations on macOS arm64. Wall times include request handling and serialization. Results depend on system load and calibration. The 100,000-path case was repeated separately to measure process memory.

| Workload | Wall time | Serialized response |
| --- | ---: | ---: |
| Compare three models, 20,000 × 21 days × 2 assets per model | 220 ms | 23,863 bytes |
| Student-t risk parity, 50,000 × 63 days × 3 assets | 238 ms | 25,187 bytes |
| Gaussian equal weight, 100,000 × 252 days × 16 assets | 4,378 ms | 72,340 bytes |

The repeated large run took 4,533 ms with peak whole-process RSS of 350.5 MiB, including Python, numerical libraries, and the data pipeline. The implementation caps asset-day draws, limits concurrent requests per worker, and processes asset draws in bounded chunks. The displayed fan uses at most 8,192 uniformly selected trajectories, while terminal statistics and drawdowns use the full simulation sample.

## Verification

| Check | Result |
| --- | --- |
| Full backend suite with daily cache | 116 passed, including all 78 prior tests |
| Full suite with monthly fallback | 115 passed, one daily-cache smoke test skipped |
| New Monte Carlo tests | 38 passed |
| Live-data API validation | All five simulation endpoints returned HTTP 200 on the daily ETF cache |
| Strict TypeScript | `tsc --noEmit --strict --incremental false` passed |
| Production frontend build | `npm run build` passed |
| Headless Chrome with production frontend and real API | All models, fixed-seed rerun, charts, model comparison, direct optimizer selection, and full-precision Portfolio Laboratory handoff verified |
| Numerical and temporal checks | Normal and Student-t moments, empirical tails, Phase 3 one-day analytical VaR/ES, compounding, drawdowns, degenerate covariances, nested samples, and invariance to future data passed |
| Previous milestones | Existing optimizer, risk, dashboard, covariance, regime, PCA, network and walk-forward test suite passed |

## Files and limitations

- New numerical and API modules are in `backend/app/simulation/`. The existing optimizer and risk modules share ticker normalization, drift configuration, and empirical tail definitions. The application registers the simulation router in `backend/app/main.py`.
- New tests are in `backend/tests/test_monte_carlo.py`.
- The dedicated page and charts are `frontend/components/monte-carlo-laboratory.tsx` and `monte-carlo-charts.tsx`. The existing laboratory, navigation, client types, and styles carry weights and settings into that page.
- Models are conditional on historical calibration. Forecasts made with externally supplied weights require allocations that were available at the cutoff. The API cannot confirm their provenance. Covariance and drift parameter uncertainty remain outside the reported Monte Carlo intervals.
- Parametric models assume independent daily draws. Bootstrap maintains temporal dependence within a block and can only resample returns observed in the window. It requires historical drift. Simple-return draws at or below −100% invalidate the run and produce an explicit error.
- At low Student-t degrees of freedom or with sparse tails, empirical moments and asymptotic ES intervals can be unstable. The bundled monthly dataset cannot calibrate a daily simulation.
