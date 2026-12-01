# Milestone 4 proposed research plan

## Research question

Do regime-aware covariance estimation and portfolio allocation improve out-of-sample risk-adjusted performance relative to conventional portfolios across asset classes? The primary comparison is net Sharpe against rolling shrinkage minimum variance. Secondary comparisons address realized volatility, drawdown, Expected Shortfall, turnover, and covariance calibration. The null is no improvement in paired net performance. Any superiority claim requires locked-sample evidence and prespecified inference.

## Data and locked design

Freeze daily adjusted-close ETF inputs, shared date calendars, inception masks, dataset digest, package versions and Git revision before model selection. Predefine the common eligible universe using coverage rules independent of results. Specify a shorter common-inception sample and a separate broader-universe sensitivity run when valid. Exclude proxies with insufficient data rather than backfilling prices. The currently available data lack original vendor vintages, which limits the point-in-time interpretation.

A proposed split, subject only to coverage and prespecification checks, is training through 2017, validation during 2018–2021, and a locked test beginning in 2022. This historical period has already been explored in application development, so any claim of a genuinely untouched test must use an independently held unseen or prospective period. Hold the final end date fixed before evaluation. Choose model states, expected return method, lookbacks, estimator, shrinkage and transaction costs solely using training and validation. Any changes after opening results require a fresh test partition and a recorded protocol change.

## Walk-forward protocol

- Use a fixed monthly rebalance schedule with decisions at available close information and fills no earlier than the next eligible session. Save actual dates, data cutoffs, priors, filtered probabilities, fits and constrained weights. Use no smoothed probabilities for decisions.
- Compare static equal weight and constrained static minimum variance, rolling sample covariance, rolling Ledoit–Wolf, and regime-aware hard, weighted, and predictive mixture covariance under identical portfolio constraints.
- Use a prespecified gross series and a net series with one-way turnover costs of 10 bps as the primary example. Vary costs and rebalance frequency only in labeled sensitivity analyses. Evaluate drifted holdings, turnover, coverage and feasible fallback behavior.
- Evaluate realized net Sharpe, return, volatility, drawdown, ES and turnover. Assess covariance forecasts with one-period portfolio variance error and a prespecified multivariate loss on consistent observations. Compare allocations under frozen expected returns, then ablate regime information, mixture means, shrinkage and turnover controls.
- Use paired block-bootstrap confidence intervals with block length chosen outside the locked sample. Predefine the primary comparison and adjust secondary inference for multiple comparisons. Report both effect sizes and uncertainty. Preserve paired time dependence and document low power and structural nonstationarity.

Version the data, split specification, execution timing, assumptions, benchmark definitions, seeds, software lockfiles and analysis code. Export each decision and forecast alongside subsequent realized outcomes. No locked-test result or research performance claim is part of Phase 10.
