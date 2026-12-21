# Regime-aware validation strategies

[Registered strategy definitions](BENCHMARK_STRATEGIES.md) and the [experimental protocol](EXPERIMENTAL_PROTOCOL.md) govern these implementations. No protocol amendment was made.

| ID | Decision and objective |
| --- | --- |
| R1 | Select the largest current filtered probability, breaking ties by lowest aligned rank. Assign each historical complete row by the same rule and minimize variance under the selected state's sample covariance. |
| R2 | Select the same current state. Weight its observations by their dated filtered probabilities and minimize bias-adjusted conditional variance. |
| R3 | Minimize variance of the scheduled predictive daily mixture. Keep the conditional means in the total covariance while using zero optimization drift. |
| R4 | Blend each state covariance 85% with 15% of its diagonal before mixing. The explicit exploratory_lw switch substitutes the same-date unconditional Ledoit–Wolf target at the same intensity. |
| R5 | Apply F's multistart constrained risk-budget solver to the R3 matrix. Record signed marginal, component and percentage contributions and maximum budget error. A constrained local solution can miss equal contributions. |
| R6 | Mix dated empirical scenario masses using R3 occupation weights. Solve the weighted daily 95% CVaR linear program with the existing HiGHS formulation. |

The shared runner uses long-only fully invested targets with a default 30% asset cap. It supports registered cap alternatives, signal-time turnover limits after initialization, monthly and quarterly schedules, and zero turnover penalty. Realized half-L1 turnover uses drifted fill weights including cash. A signal-time constraint cannot guarantee the same turnover after a price move before execution. Nonzero penalties remain reserved for ablation.

The scheduled fit uses the trailing 1,000 training features by default. Expanding HMM mode extends the training prefix while preserving the separate 252-session conditional window. Pairing checks reject unequal historical input hashes, including an expanding conventional estimate paired with a fixed conditional window. State order follows rising fitted trailing SPY volatility and then mean SPY return. The fitted native parameters, permutation, ranked training posterior, scaling parameters, feature cutoffs and state labels support reconstruction. Volatility ranks can change economic interpretation across fits.

At a confidence-floor failure, retain the previous executed target only when eligible and feasible. Otherwise use E. Model, support, covariance or solver failures trigger same-date E. If that fails, feasible drift can be held without trading. Unavailable decisions are recorded and their affected intervals excluded from pairing. The signal ledger keeps fallback reasons and original strategy provenance. For an E fallback, the forecast is E's covariance and the conditional record documents the attempted calibration. A comparison must distinguish available fallback outcomes from native conditional forecasts.

## Developer access

Use GET /api/benchmarks/regimes for the six new definitions. GET /api/benchmarks retains the conventional list. POST the following body to /api/benchmarks/validate or /api/benchmarks/jobs.

```json
{"strategy":"R3","config":{"hmm":true,"through":"2021-12-31"}}
```

GET /api/benchmarks/jobs/{id} returns the bounded job status. DELETE requests cancellation. GET /api/benchmarks/jobs/{id}/result returns completed marks, executions, decisions, fit parameters and diagnostics. The decision target's conditional field includes aligned probabilities on complete dates, state moments, scenarios where applicable, and solver evidence. The target forecast is the separate daily scoring matrix. Requests cannot supply arbitrary data paths or access quarantine. Large job responses have a 16 MB limit. Jobs and caches are process-local.

From backend run `.venv/bin/python -m benchmarks.regime_validation` to save ignored UUID JSON under data/research/results/phase5. The script verifies serialization, portfolio limits and the five paired schedules. It uses the default settings without selecting a model. See [mathematics](PREDICTIVE_MIXTURE_METHODOLOGY.md) and [validation](REGIME_STRATEGY_VALIDATION.md).
