# Development checklist

## Milestones 1 and 2

- [x] Verify terminal, data, dashboard, covariance, PCA, network, regime, and walk-forward regression tests.

## Milestone 3

- [x] Phase 1 · Portfolio Optimization Engine
  - [x] Implement six allocation methods, return assumptions, and a constrained efficient frontier.
  - [x] Validate asset, class, and turnover constraints and return solver diagnostics.
  - [x] Verify optimizer and frontier endpoints against historical data.
- [x] Phase 2 · Portfolio Laboratory
  - [x] Extend the manual laboratory with asset selection, constraints, return assumptions, and method controls.
  - [x] Render allocation and frontier charts, benchmark comparisons, and diagnostics.
- [x] Phase 3 · Quantitative Risk Engine
  - [x] Implement performance, volatility, drawdown, and benchmark analytics.
  - [x] Implement VaR and Expected Shortfall with confidence, horizon, window, and notional controls.
  - [x] Integrate covariance, signed risk decomposition, and sensitivity.
  - [x] Verify chronological backtests, dated weights, leakage invariants, and coverage diagnostics.
  - [x] Validate all ten risk endpoints against historical data.
  - [x] Verify manual and optimized weights through the Portfolio Laboratory and live risk API.
  - [x] Pass backend regression and optimizer tests, strict TypeScript, production build, and browser integration.
  - [x] Document formulas, limitations, and verification.
- [ ] Phase 4 · Monte Carlo Risk Simulation
- [ ] Phase 5 · Stress Testing
- [ ] Phase 7 · Risk Intelligence Dashboard

[Phase 3 implementation report](MILESTONE_3_PHASE_3_REPORT.md) · [Portfolio integration report](MILESTONE_3_PORTFOLIO_INTEGRATION_REPORT.md)
