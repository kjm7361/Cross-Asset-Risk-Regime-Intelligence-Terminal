# Milestone 4 Phase 6 · Transaction costs and execution

Local branch milestone-4-phase-6 descends from verified Phase 5 checkpoint 784b1cb. No prerequisite repair or research amendment was needed. Accounting f4b96ff, bounded jobs and validation driver 214d9ae, regression fixtures fcff474. Historical runs used 214d9ae. Final regression used fcff474.

[Model](TRANSACTION_COST_MODELS.md) · [Ledger and API](EXECUTION_ACCOUNTING.md) · [Tests and profiling](TRANSACTION_COST_VALIDATION.md) · [Results, reconciliation and experiment IDs](COST_SENSITIVITY_ANALYSIS.md)

The shared runner preserves gross weights and delayed fills. backend/app/research/costs.py adds typed net scenarios, walkforward.py shares the turnover calculation, benchmark_routes.py and replay_jobs.py expose validation jobs. benchmarks/cost_validation.py runs the grid and tests/test_costs.py supplies independent checks. The primary universe and frozen objectives, cap and EB exemption are unchanged.

On 1,008 validation sessions from 2018-01-02 through 2021-12-31 each of 13 monthly paths had 48 executable signals, 48 successful decisions and 48 fills. Each of 12 quarterly paths had 16 of each. EB is monthly context only. Terminal signals cannot create a new eligible interval and are excluded from executable counts. No missed valuations, delayed or cancelled orders, failed executable decisions or constraint violations occurred. Both schedules paired all 1,007 daily returns for R3 and E, above 95%. Monthly R3–R6 each fell back on 2/48 executable signals (4.17%). R3 had 3/49 including the terminal signal. Other monthly and all quarterly executable fallback rates were zero. R3 excess turnover per fill was 0.04154 monthly and 0.01399 quarterly. These diagnostics stay within 10% fallback and 0.10 excess turnover limits. No model selection occurred.

At 10 bps monthly R3 paid 0.005140 and E paid 0.002895 per unit. The descriptive paired net Sharpe difference was +0.05139. At 50 bps the gap narrowed to +0.00844 while the cumulative return gap changed sign. No inference or superiority claim follows. The snapshot has retrospective adjusted-close, selection and survivorship limitations, lacks original vintages and vendor publication timestamps and cannot verify actual execution prices. Quarantine overlaps earlier application use. Fresh confirmation requires independently unseen or prospective observations.

Next after review is Phase 7 statistical performance evaluation. Preserve masks, paired net outcomes, distinct one-day forecasts and the frozen inference plan.
