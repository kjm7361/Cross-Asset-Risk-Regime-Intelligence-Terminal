# Conventional benchmark implementation

The [registered definitions](BENCHMARK_STRATEGIES.md) govern the study. Phase 4 implements the seven conventional and contextual entries in `backend/app/research/benchmarks.py`. Each registry record identifies the formula, history, estimator, weight cap, schedule, universes, parameters, failure policy and comparison role. The runner records the registry entry, source and snapshot hashes, actual configuration, protocol hash, software versions, Git revision and seed. The registry determines the estimator for each arm. The generic Phase 3 model defaults refer to the shared research design. Read the target calibration for the estimator actually used.

## Decisions

| Arm | Calculation |
| --- | --- |
| A | Restore 1/N across the eligible symbols. |
| B | Restore equity, fixed income, commodity and real-estate budgets of 50%, 35%, 10% and 5%. Extended mode shifts 5 percentage points from equities into currency. Divide within each class. A missing class fails the decision. |
| C | At the final training close, take the last 504 complete training returns, estimate sample covariance once and freeze the minimum-variance solution. An incompatible later universe makes the target unavailable. |
| D | Take the scheduled trailing rows, then remove incomplete rows jointly. Estimate centered cross-products divided by n−1. |
| E | Use the same selected columns and window with the existing risk engine's Ledoit–Wolf estimator. Record the shrinkage intensity and Bessel-corrected sample matrix separately. This is the registered R3 comparator. |
| F | Use E's matrix with the existing multistart constrained risk-budget solver. |
| EB | Use independent SPY and IEF eligibility, restoring 60% and 40% monthly. Only this exact contextual target receives the cap exemption. Exclude EB from inference. |

A–F require long-only, fully invested weights capped at 30%. The default rolling window for D–F is 252 scheduled sessions. Approved alternatives are 126 and 504. Expanding mode starts at the training origin. Eligibility follows the Phase 2 reader. Incomplete rows never trigger an extension of a rolling window. Optimized arms require at least 20 complete cases for the existing optimization request, subject to stricter configured minimums.

C–E minimize wᵀΣw with zero expected-return drift through the Milestone 3 calibrated optimizer. Annual scaling inside the solver leaves the minimum unchanged. The stored forecast and variance have daily units. F minimizes the sum of squared deviations of wᵢ(Σw)ᵢ/(wᵀΣw) from 1/N. The ledger retains signed marginal, component and percentage contributions, squared-share concentration, maximum absolute budget error, iterations, termination message and constraint residual. The solver can find a local optimum. Binding bounds may prevent equal contributions. Rank-deficient positive semidefinite matrices carry warnings. Undefined risk budgets and solver errors produce failed decisions.

## Execution and pairing

Signal targets are fixed after the scheduled close. Prior shares earn the fill-session return before trading. An incomplete common close delays execution until the next complete close before the following signal. No terminal purchase or forced liquidation occurs. Cash is explicit, weights drift and turnover is half the absolute weight change including cash. The zero-cost ledger exposes gross returns and leaves net observations empty. The [Phase 3 report](MILESTONE_4_PHASE_3_REPORT.md) details gap handling.

The pairing check validates registry identity, shared configuration, snapshot, plan, execution rules, ordered eligibility, signal dates, rolling cutoffs, corresponding fill timing and mark dates. It intersects usable dates and flags coverage below 95% as inconclusive. An incompatible schedule raises an error. The frozen C training cutoff remains separate from each validation decision date.

## Developer API

Use GET /api/benchmarks to list definitions. POST /api/benchmarks/validate checks a request against the protocol. POST /api/benchmarks/jobs submits it to a bounded validation worker. For example, submit the following JSON.

```json
{"strategy":"E","config":{"through":"2021-12-31","universe":"primary"}}
```

GET /api/benchmarks/jobs/{id} returns status. DELETE on the same URL requests cancellation. GET /api/benchmarks/jobs/{id}/result returns the typed completed experiment, including decisions, forecasts, executions, marks and provenance. Pending, failed and cancelled jobs cannot return completed results. Jobs expire in process memory. No caller-supplied prices, arbitrary plugins, grading keys or quarantine partitions are accepted.

For durable local artifacts run `.venv/bin/python -m benchmarks.conventional` from `backend/`. This writes UUID-named JSON files to ignored `data/research/results/phase4/` and checks each JSON round trip. Keep the snapshot and local artifacts separate from Git.
