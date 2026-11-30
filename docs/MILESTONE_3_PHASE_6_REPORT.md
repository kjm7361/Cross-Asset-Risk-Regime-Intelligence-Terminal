# Milestone 3 Phase 6 · Regime-Aware Risk Integration

Phase 6 extends the existing HMM, covariance estimators, portfolio optimizer, quantitative risk engine, Monte Carlo engine, and stress laboratory. Development branch `milestone-3-phase-6` was created from GitHub `main` at `64da3ea` (`phase 5done`), the amended Phase 5 checkpoint. The starting working tree was clean.

## Implementation

- **Chronological HMM.** Two through five states, separate scaler and calibration windows, forward filtered and predicted probabilities, retrospective smoothed probabilities, expected durations, normalized entropy, rank-based state alignment, convergence and transition-stability diagnostics.
- **Conditional statistics.** Hard filtered assignments and soft filtered responsibility weights, effective sample size, conditional means and volatility, sample or diagonal-shrinkage covariance, correlation, downside deviation, benchmark beta, drawdown distribution summaries, and signed asset-class risk. Predictive covariance uses the law of total covariance and retains the between-state mean term.
- **Forecasts and tail risk.** Terminal, first future visit, new entry, and continuous persistence probabilities are reported independently. State moments produce conditional Gaussian VaR and ES. Historical tails use weighted loss observations. Predictive Gaussian-mixture VaR solves the complete CDF and ES integrates its upper tail. Confidence choices are 90%, 95%, 97.5%, and 99%.
- **Allocation.** The Phase 1 solver supports unconditional, rolling, hard current and selected state, direct predictive mixture, and forecast-weighted blending. Methods include minimum variance, mean–variance, risk parity, maximum diversification, minimum empirical CVaR, and equal weight. Existing allocation caps and turnover constraints remain active. Optional turnover penalty, cost estimate, confidence gate, state persistence, calendar-day spacing, and smoothing expose proposed and applied weights separately.
- **Switching Monte Carlo.** Initial states use the predicted or filtered distribution or an explicit override. Subsequent regimes follow the transition matrix. Gaussian or covariance-matched Student-t innovations use state-specific moments and Phase 4 compounding. Baseline and switching runs share innovation streams. Outputs include tails, drawdowns, path fan, occupancy, and empirical transition frequencies.
- **Regime stress.** The Phase 5 covariance transformations apply to state or mixture moments. Results compare unconditional, current, selected, persistent high-volatility, predictive mixture, and a Calm-to-high-volatility bridge. The switching simulator can fix a state or apply the same dependence shock. No deterministic price jump is attached to changing a regime.

[Mathematical models](MATHEMATICAL_MODELS.md)

## API and browser workspace

| POST route | Output |
| --- | --- |
| `/api/regime-risk/transitions` | State identifiers, economic labels, history, fitted matrix, entropy, and forecast/entry/persistence paths |
| `/api/regime-risk/statistics` | Daily means, asset volatility, covariance, correlation, ESS, and diagnostics |
| `/api/regime-risk/covariance` | Same calibrated statistics, including unconditional and predictive covariance |
| `/api/regime-risk/risk` | Asset-class risk and conditional/mixture portfolio tails, beta, downside, and drawdown |
| `/api/regime-risk/optimize` | Full-precision proposals and applied allocations, constraints, turnover, costs, and diagnostic rules |
| `/api/regime-risk/simulate` | Unconditional and switching distributions and paths, occupancy histograms, and simulated transitions |
| `/api/regime-risk/stress` | Conditional distributional stress cases and bridge endpoint probability |
| `/api/regime-risk/uncertainty` | EM convergence status, early/late transition evidence, state gaps, and window sensitivity |

Requests use strict Pydantic models and responses provide typed numerical results with dataset and model version, probability type, calibration windows, seed, original probabilities, model parameters, and warnings. Unusable states surface explicit warnings or model errors. These endpoints are suitable for later structured tool calls without an agent runtime.

The new sidebar workspace adds Current Regime, Conditional Risk, Dynamic Allocation, Regime Simulation, Transition Explorer, and Regime Stress. Users can carry weights from the original Portfolio Laboratory or select a regime-aware solution and use it for subsequent risk, simulation, and stress calculations. Charts cover probability history and forecasts, covariance and correlation, risk and allocation, path fan, occupancy, and both fitted and simulated transitions. Hindsight view carries an explicit historical-only label.

## Real ETF example

Historical adjusted-close cache `ds_d899a3c8b3de`. Two-state model trained from 2020-11-13 through 2024-11-05. The conditional window covered 504 complete feature rows from 2024-11-06 through the 2026-11-10 decision close. The calibration universe was SPY, IEF and GLD, with invested weights of 60% SPY / 40% IEF. Sample covariance, weighted filtered assignment, seed 42, 21-step transition forecast, and 97.5% tail confidence.

- The most probable state was **Stress**. Filtered Stress probability was **99.99996%**, one-step predicted Stress was **98.55%**, and the probability of ending in Stress after 21 steps was **75.64%**. Mean Stress occupation across those 21 steps was **86.25%**. Effective conditional observations were **396.91 Calm** and **117.50 Stress**.
- Under a 30% turnover cap, the minimum-variance predictive allocation was approximately **30% SPY / 70% IEF / 0% GLD** for this sample.
- In 50,000 seeded Gaussian paths over 63 steps, unconditional VaR was **7.43%** and Markov-switching VaR **8.83%**. ES was **9.22%** and **11.28%**, respectively. The switching sample had a lower probability of loss (**26.82%** versus **32.50%**) despite a heavier modeled tail.
- The Calm-to-Stress endpoint probability was **14.52%** over 21 steps from a Calm start. The selected Stress-state covariance shock with a 35% cross-asset correlation blend and 1.5× volatility reported **26.47%** annualized volatility.

| Distribution | Annualized volatility | One-day parametric VaR | One-day parametric ES |
| --- | ---: | ---: | ---: |
| Unconditional | 10.49% | 1.25% | 1.50% |
| Calm | 7.88% | 0.95% | 1.14% |
| Stress | 16.68% | 1.96% | 2.35% |
| Predictive mixture | 15.77% | 1.89% | 2.29% |

### Local runtime measurements

Single FastAPI TestClient observations on macOS arm64 including HMM fit, calculation, and serialization. The transition request includes 504 timeline rows and was measured cold.

| Workload | Elapsed |
| --- | ---: |
| Transition explorer | 328.1 ms |
| Conditional covariance | 96.7 ms |
| Portfolio risk and mixture tails | 103.3 ms |
| Six constrained allocation variants | 124.0 ms |
| Regime stress | 106.3 ms |
| Uncertainty | 99.1 ms |
| Paired switching/independent simulation, 50,000 × 63 steps × 3 assets each | 762.3 ms |

## Verification

- **182 backend tests passed**, including all previous 152 tests and 30 new regime tests. The targeted suite also passed independently.
- All eight endpoints returned HTTP 200 on the real daily ETF cache. Model sizes two, three, four, and five were exercised on the same history.
- Strict TypeScript and Next.js production build passed.
- Headless Chrome verified all six workspaces with the production frontend and real API. It checked both full-precision allocation handoffs, state probability views, risk and covariance charts, turnover constraints, switching paths and occupancy, a persistent-state scenario, and regime stress. Fixed-seed repeated API requests had identical transition counts and occupancy and matched numerical risk estimates within a relative or absolute tolerance of `10^-12`.
- Numerical tests compare matrix powers, entry and first visit, conditional moments, ESS, mixture VaR and ES, PSD, a two-state simulated transition table, weighted constraints, turnover and costs, a conditioned Markov bridge, and insufficient or invalid input behavior.
- Chronological perturbation tests confirmed that changing observations after the decision does not affect earlier probabilities, conditional covariance, portfolio weights, tail estimates, or switching metrics.

## Files and limitations

New backend modules are under `backend/app/regime_risk/`, with tests in `backend/tests/test_regime_risk.py`. The existing HMM, portfolio and simulation modules expose reusable fitting, weighted-scenario optimization, and draw interfaces while preserving the existing routes. New frontend code lives in `frontend/components/regime-risk-laboratory.tsx`, `regime-risk-results.tsx`, and `frontend/lib/regime-risk.ts`. Navigation, Portfolio Laboratory handoff, the shared fan chart, and project documentation were extended.

The estimator assumes a fixed HMM and transition matrix across the forecast. State ranks can cross on refit, and rare states may leave conditional estimates unavailable. Classification entropy, fit convergence, and transition-window sensitivity describe uncertainty in different ways. Model parameter uncertainty is outside the conditional Monte Carlo error estimates. ETF proxies and daily independence conditional on state simplify markets. The comparison is model-conditioned research and makes no claim about out-of-sample strategy performance. The proposed multi-agent Milestones 6–8 remain in the roadmap.
