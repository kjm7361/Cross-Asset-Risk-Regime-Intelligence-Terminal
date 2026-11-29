# Development checklist

## Milestones 1 and 2

- [x] Verify the available terminal, data, dashboard, covariance, PCA, network, regime, and walk-forward regression tests.

## Milestone 3

- [ ] Verify the Phase 1 Portfolio Optimization Engine and Phase 2 Portfolio Laboratory in the checkout containing their completed implementations. The current branch does not contain those implementations.
- [ ] Phase 3 · Quantitative Risk Engine
  - [x] Implement performance, volatility, drawdown, and benchmark analytics.
  - [x] Implement VaR and Expected Shortfall with confidence, horizon, observation window, and notional controls.
  - [x] Integrate covariance, signed risk decomposition, and sensitivity.
  - [x] Verify chronological VaR backtests, dated weights, leakage invariants, and coverage diagnostics.
  - [x] Validate all ten API endpoints against historical data.
  - [x] Verify manual portfolio updates in the Portfolio Laboratory against the live API.
  - [x] Pass backend, strict TypeScript, and frontend production checks.
  - [x] Document models, known limitations, and verification results.
  - [ ] Connect and verify the existing optimizer output when its source checkout is available.
- [ ] Phase 4 · Monte Carlo Risk Simulation
- [ ] Phase 5 · Stress Testing
- [ ] Phase 7 · Risk Intelligence Dashboard

[Phase 3 implementation report](MILESTONE_3_PHASE_3_REPORT.md)
