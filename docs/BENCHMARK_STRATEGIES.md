# Benchmark and candidate strategies

Use the same eligible assets, constraints, next-close fills, paired outcome dates and cost model for all main comparisons. The base common constraints are nonnegative fully invested target weights with a 30% cap per asset. Scheduled targets drift between fills. H1 compares **R3 against E**. Optional turnover limits and penalty ablations use the same numerical units within a matched strategy pair.

| ID | Strategy | Definition |
| --- | --- | --- |
| A | Equal weight | Set each eligible target to 1/N at every common rebalance. |
| B | Static policy | Fix class budgets before validation. Equity 50%, fixed income 35%, commodities 10%, real estate 5%. For the extended universe only, shift 5% from equity into currency. Split each class equally. Restore targets on the common schedule. |
| C | Fixed sample minimum variance | Estimate complete-case sample covariance once using the training interval, capped at its last 504 complete rows. Solve and freeze its target before validation. Restore target on the common schedule. |
| D | Rolling minimum variance | Use the selected trailing window and Bessel-corrected sample covariance on common complete returns. Minimize wᵀΣw. |
| E | Rolling shrinkage minimum variance | Use the same trailing calibration and constraints as R3, with Ledoit–Wolf shrinkage from sklearn and zero portfolio objective drift. H1 comparator. |
| F | Conventional risk parity | Use the same trailing shrinkage covariance as E. Minimize squared deviations from equal risk contributions subject to the same constraints. Record solver status and achieved risk concentrations. |
| EB | Equity–bond context | Restore 60% SPY and 40% IEF monthly. This separate policy diagnostic uses its explicit weights, including the cap exemption. Exclude it from the primary and secondary inference families. |
| R1 | Hard state | Select the maximum filtered state at signal close. Estimate mean and sample covariance from complete return rows whose forward state assignment matches that state. Use the common constrained minimum-variance solver. |
| R2 | Probability-weighted state | Select the same state as R1. Weight complete rows by their forward-filtered probabilities of the selected state. Use the weighted mean and bias-adjusted covariance and minimize variance. |
| R3 | Predictive mixture | Use weighted state moments for every state with positive probability. Mix them over the executable holding window as described below. Minimize variance with the exact existing solver. H1 candidate. |
| R4 | Regime-aware shrinkage | Run R3 with each conditional covariance blended with its own diagonal at intensity 0.15. For exploratory sensitivity, conditional estimates may instead blend at 0.15 with the same-date unconditional Ledoit–Wolf covariance. |
| R5 | Regime-aware risk parity | Keep the R3 calibration and solve the constrained risk contribution objective used by F. |
| R6 | Regime-aware minimum CVaR | Use the R3 forward occupation weights to mix the empirical state scenario masses over dated historical return vectors. Solve the weighted historical CVaR linear program at 95% for a daily loss. |

For R1 and R2, the fitted HMM and scaler use only the training prefix preceding the conditional moment window. Probabilities on each moment date are forward-filtered from the last training posterior. Hard assignment uses the probability maximum, breaking ties by lowest rank. For R2–R6, normalize each state's complete-row weights to q. Use the empirical mean and weighted covariance with denominator 1−Σq². Screen state support using Kish effective size 1/Σq². Treat it as a diagnostic proxy rather than a count of independent observations.

At a signal close t the first realized close-to-close return earned after an execution at t+1 is r(t+2). For R3–R6, average p(t)Pʰ over h=2,…,m+1 for m scheduled post-fill daily return intervals until the next scheduled fill. Adjustments for delayed fills use the prespecified calendar policy, with no retroactive recalibration. Probability π gives mixture mean μ=Σπₖμₖ and covariance Σπₖ[Σₖ+(μₖ−μ)(μₖ−μ)ᵀ]. Conditional means remain in this law even when the minimum-variance solver uses zero objective drift. One-day forecast scoring uses the distinct p(t)P² and the first realized interval. These daily moments do not estimate a compounded holding-period distribution.

If conditional ESS is below the selected threshold, the HMM fails diagnostics, or solver constraints cannot be met, record the trigger. Use the common E target when feasible for state/model unavailability. Otherwise hold feasible drifted holdings or flag a missing paired opportunity, per the [protocol](EXPERIMENTAL_PROTOCOL.md). Report fallback shares. Never drop a sparse positive-probability state and renormalize its omitted mass. Reuse the Milestone 3 engines for fitting and solving, with the Phase 3 runner responsible for the execution offset and historical cost accounting specified here.

## Implementation evidence

Phase 4 implements A–F and EB under the definitions above. See [implementation](BENCHMARK_IMPLEMENTATION.md), [validation](BENCHMARK_VALIDATION.md) and the [Phase 4 report](MILESTONE_4_PHASE_4_REPORT.md). The hypothesis and benchmark definitions retain their original revision.
