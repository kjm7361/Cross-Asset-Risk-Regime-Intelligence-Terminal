# Milestone 3 final report

## Executive summary

The terminal provides a locally reproducible ETF research workflow from historical adjusted prices to constrained allocation, portfolio risk, Monte Carlo, stress analysis and regime-conditioned forecasts. Phase 10 verifies the existing numerical implementation and publishes reproducibility metadata, API contracts, release evidence and proposed research plans. The release is intended for a trusted local research environment.

## Feature inventory

The status below records completed release checks. The [API inventory](API_INVENTORY.md) lists all 58 methods with request examples, nested schema references and common errors. The [model matrix](MATHEMATICAL_VALIDATION_MATRIX.md) covers all 21 mathematical families and independent checks.

| Milestone and module | Status | Implementation and API | Frontend and verification | Main dependencies and limits |
| --- | --- | --- | --- | --- |
| 1 · Historical foundation and ETF coverage | Verified | `backend/app/data_engine.py`, `/api/data/*`, `/api/datasets/current`, `/api/assets` | Overview and source coverage. Real-cache smoke and monthly fallback tests. | pandas, Arrow, yfinance. Daily coverage and proxy inception vary. |
| 1 · App shell and descriptive analytics | Verified | `backend/app/main.py`, `analytics.py`, `/api/dashboard` | `frontend/components/dashboard.tsx`, sidebar and workspace. Chrome navigation. | Next.js, FastAPI, NumPy and ECharts. Descriptive labels are not a causal model. |
| 1 · Docker deployment | Configuration verified, runtime unavailable | `docker-compose.yml` and two Dockerfiles. Local Parquet and SQLite volume. | Static checks and clean native dependency installs. | Requires Docker locally. Compose startup was unavailable in the release environment. |
| 2 · Gaussian HMM and walk-forward estimates | Verified | `regimes.py`, `/api/regimes/*`. Log-domain filtering, smoothing, validated transitions and conditional likelihood. | Market Regimes. Enumerated latent-sequence and chronology tests. | hmmlearn, sklearn, SciPy. State ranks may change across fits; smoothed data are hindsight only. |
| 2 · Dependence, covariance and PCA | Verified | `dependencies.py`, `/api/dependencies/*`. Pearson, Spearman, EWMA, shrinkage and standardized SVD. | Cross-Asset Intelligence and Correlation Network. PCA reconstruction and browser checks. | pandas, NumPy, sklearn. Pairwise estimates need consistent interpretation when dates differ. |
| 3 · Optimizer and Portfolio Laboratory | Verified | `portfolio/optimizer.py`, `constraints.py`, `/api/portfolio/*`. Six methods, frontiers and class/turnover constraints. | `portfolio-laboratory.tsx`, `portfolio-optimizer.tsx`. Analytical optimizer references and real constrained handoff. | SciPy HiGHS and SLSQP. Risk parity is local search. |
| 3 · Quantitative risk | Verified | `risk/`, `/api/risk*`. Performance, beta, Euler attribution, VaR/ES, covariance, sensitivity and nonoverlapping backtests. | Portfolio Laboratory and Dashboard. Signed risk checks and coverage backtest tests. | NumPy, pandas, SciPy. Tail and coverage inference depends on sample size. |
| 3 · Monte Carlo | Verified | `simulation/`, `/api/simulation/*`. Gaussian, Student-t and independent or moving-block bootstrap. | Monte Carlo Laboratory and dashboard. Seed, quantile, path, and job equality checks. | NumPy/SciPy. Reported uncertainty conditions on calibrated models. |
| 3 · Stress analysis | Verified | `stress/`, `/api/stress/*`. Historical attribution, direct/factor shocks, PSD transforms, reverse stress, seeded paths. | Stress Testing and dashboard comparison. Attribution reconciliation and scenario coverage. | scipy, NumPy, SQLite, optional FRED. Hypothetical results are scenario-dependent. |
| 3 · Regime-conditioned analytics | Verified | `regime_risk/`, `/api/regime-risk/*`. Weighted hard/soft estimates, predictive mixtures, allocation and switching. | Regime-Aware Risk and dashboard. Live fit-to-risk workflow and fixed-seed simulation checks. | HMM/optimizer engines. Sparse positive-probability states can make mixtures unavailable. |
| 3 · Risk Intelligence Dashboard | Verified | `dashboard/`, `/api/risk/dashboard/*`, typed numerical APIs. | `risk-dashboard-*.tsx`. Shared state, jobs, stale isolation, signed contributions and exports verified in Chrome. | Next.js, React, ECharts. Conditional one-day tails have their own horizon. |
| 3 · Mathematical validation | Verified | `backend/tests/test_quantitative_audit.py`, `backend/tests/benchmarks/`. | Analytical references, independent fixture evaluation and metamorphic tests. | pytest, NumPy and SciPy. Public fixtures are development samples. |
| 3 · Performance and execution | Verified locally | `backend/app/execution/`, `/api/jobs*`, `/api/execution/*`, `/api/tools`. | Dashboard queue controls, job traces and real seeded result parity. | Memory and history are process-local, with bounded admissions and retention. |
| 4–8 · Locked experiments, redesigned UI, agent system, evaluation and manuscript | Planned | See proposed roadmap and plans. | Future research. | No new agents or locked-test experiments are included. |

## Evidence and research readiness

The [Phase 10 release verification](MILESTONE_3_PHASE_10_REPORT.md) records exact test and browser outcomes, dependency review, and runtime limits. The [system architecture](SYSTEM_ARCHITECTURE.md), [methodology](MATHEMATICAL_MODELS.md), [public numerical benchmarks](QUANTITATIVE_BENCHMARKS.md), [performance measurements](PERFORMANCE_BENCHMARKS.md), [execution traces](EXECUTION_TRACING.md), and [tool registry](QUANTITATIVE_TOOL_REGISTRY.md) define the implemented contracts.

Chronological tests establish no observed computational look-ahead under the tested cutoffs. The cached adjusted closes and macro inputs lack authoritative historical vintages and release times. Archive the exact files, source hash, revision, numerical runtime and exported request together to reproduce an analysis. For a cold restart, submit the same request again and record new execution metadata. Market regimes, VaR, backtests and the Monte Carlo engine are conditional statistical models.

The [Milestone 4 plan](MILESTONE_4_RESEARCH_PLAN.md) proposes leakage-controlled out-of-sample comparisons. The [multi-agent plan](MULTI_AGENT_INTEGRATION_PLAN.md) describes future roles, trace links and held-out isolation. The [development checklist](DEVELOPMENT_CHECKLIST.md) records all eight milestones.
