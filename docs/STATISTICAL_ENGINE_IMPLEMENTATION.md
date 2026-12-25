# Validation engine

From backend run `.venv/bin/python -m benchmarks.statistical_validation` and separately `.venv/bin/python -m benchmarks.statistical_simulation`. Local frozen data and all 13 original Phase 6 monthly artifacts identified by UUID and SHA-256 in validation_inputs.py are required. A checkout alone cannot reproduce these runs. Outputs under data/research/results/phase7 are ignored. Compare financial records and hypotheses after JSON reconstruction, allowing different run identifiers, versions and timings.

POST /api/statistics/jobs with {}. GET /api/statistics/jobs/{id} for progress, DELETE the same URL to cancel, GET its /result for the complete typed evaluation. Only validation is supported. Jobs use one worker, two queued slots, 180 seconds, 16 MB result limit and 900 seconds retention. Cancellation checkpoints occur between dates and bootstrap batches. Cache identity includes source, fixed inputs, protocol, snapshot and file modification times.

performance.py combines Phase 6 net balances and daily eligibility. Opening fees affect cumulative wealth. Gaps retain wealth changes and exclude daily moments. Use 252 sessions, zero cash rate, sample SD, CAGR over elapsed intervals and the [registered ratios](STATISTICAL_EVALUATION_PLAN.md). Sortino uses all days in downside mean square. Calmar divides CAGR by absolute drawdown. Information ratios use paired active returns versus E. Inverse-CDF loss VaR and fractional 5% tail ES reuse risk.tail. Drawdowns start with initial capital and censor unrecovered episodes. Undefined ratios are null.

Exploratory charts use 63-session trailing statistics, current NAV relative to the trailing maximum, relative wealth and sum of squared weights. Flag outcomes using prior-close 20-session SPY sample volatility above its training 80th percentile, consistent with the existing market feature. Report mean flagged loss and worst full-path drawdown on flagged dates separately. No smoothed regimes enter this calculation.

See [inference](BOOTSTRAP_METHODOLOGY.md), [forecast evaluation](FORECAST_EVALUATION.md) and [results](STATISTICAL_VALIDATION_RESULTS.md).
