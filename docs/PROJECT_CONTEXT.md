# Cross-Asset Risk & Regime Intelligence Terminal

Milestone 4 Phases 1–8 implemented locally on milestone-4-phase-8. Verified source 3ff8e7d from 3b07ac1. [Report](MILESTONE_4_PHASE_8_REPORT.md) · [Resume instructions](ROBUSTNESS_STUDIES.md). All 21 paths and matched diagnostics finished. 406 backend and five frontend tests passed. No pending compute jobs. Cross-schedule ranking and independent review remain open. Keep quarantine sealed. Next after review is Phase 9 research UI.

On restart check git status and log, then read the report. From backend run `.venv/bin/python -m app.research.robust_paths` followed by `.venv/bin/python -m app.research.robustness` only if resuming or reproducing. Verified artifacts are data/research/results/phase8/21790a3a-dfcf-463e-a752-873985fb4ffd.json and its -review.json sibling. Preserve original local inputs.

This research platform connects cross-asset ETF data to reproducible modeling, portfolio construction, risk forecasting, and controlled experiments. It is intended to demonstrate quantitative research, trading, development, risk and portfolio management skills and to support MFE applications.

## Architecture and quantitative methods

- The Next.js 15, React 19 and TypeScript frontend uses ECharts, Framer Motion, Lucide, Inter and CSS in `frontend/app/globals.css`. The current package manifest declares no Tailwind dependency.
- The Python 3.11+ FastAPI and Pydantic backend uses NumPy, pandas, SciPy, scikit-learn, hmmlearn, and other optional research dependencies recorded in `backend/pyproject.toml` and `backend/uv.lock`. Yahoo adjusted closes feed local Parquet caches. PyArrow and exchange-calendars support frozen XNYS snapshots. SQLite stores saved stress configurations.
- Gaussian HMMs provide forward-filtered and predictive probabilities, transition matrices, and descriptive smoothed probabilities. Dependence tools cover sample and shrinkage covariance, rolling correlations, PCA and networks. Portfolio engines provide six constrained methods, efficient frontiers, drawdown, Sharpe and Sortino, VaR and expected shortfall, signed risk contributions, beta, and coverage tests.
- Monte Carlo supports Gaussian, covariance-matched Student-t, historical and moving-block bootstrap, and Markov-switching paths. Stress tools cover historical episodes, factor and direct shocks, covariance and volatility stress, reverse stress and stressed simulation. Regime-risk tools support hard and probability-weighted moments, predictive mixture covariance, conditional tails and allocation.
- Versioned caches, bounded asynchronous jobs, execution traces and typed tool contracts support reproducibility. Existing jobs and traces have process-local limits. Docker configurations support native services and data volumes. The [system architecture](SYSTEM_ARCHITECTURE.md), [mathematical models](MATHEMATICAL_MODELS.md), and [validation matrix](MATHEMATICAL_VALIDATION_MATRIX.md) give implementation detail.

## Master roadmap

| Milestone | Scope |
| --- | --- |
| 1 · Application Foundation | Complete. App shell, ingestion, ETF universe, adjusted-close returns, cached datasets, baseline analytics and Docker configuration. |
| 2 · Market Regime Intelligence | Complete. Gaussian HMM, transition and state probabilities, dependence, Ledoit–Wolf shrinkage, PCA, correlation network and chronological safeguards. |
| 3 · Portfolio and Risk Intelligence | All ten phases complete. Optimization, Portfolio Laboratory, risk analytics, Monte Carlo, stress, regime-aware risk, dashboard, mathematical validation, performance and backend engineering, release verification. |
| 4 · Walk-Forward Research Experiments | Phases 1–8 complete, including the [validation runner](MILESTONE_4_PHASE_3_REPORT.md) and [conventional benchmarks](MILESTONE_4_PHASE_4_REPORT.md). [Regime strategies](REGIME_AWARE_STRATEGIES.md) complete. [Execution costs](MILESTONE_4_PHASE_6_REPORT.md) complete. Remaining work includes Phase 9 research UI, Phase 10 controlled evaluation and reporting. |
| 5 · Advanced Models and UI/UX Redesign | Planned after Milestone 4. Organize the application around regimes and preserve real FastAPI connections. |
| 6 · Multi-Agent Research Architecture | Proposed, subject to Professor Yubai Yuan's feedback. Integrate specialist analytical agents with deterministic tool calls and traceable review. |
| 7 · Agent Evaluation and Benchmarking | Proposed. Compare single-model, tools, solver–critic, solver–critic–judge, and specialist configurations under matched trials and ablations. |
| 8 · Research Paper and Experimental Results | Proposed. Literature, formal hypotheses, controlled empirical experiments, uncertainty, figures, reproducible artifacts, manuscript, feedback and potential submission. |
| 9 · Public Website Deployment | Planned. Publish an accessible public application with protected research artifacts and controlled service access. |

## Portfolio research protocol

Test whether conditional covariance and allocations improve out-of-sample risk-adjusted performance and risk forecasts. The sole primary comparison is R3 predictive-mixture minimum variance minus E rolling Ledoit–Wolf minimum variance on paired net Sharpe. Negative, null and inconclusive results are valid. Keep the hypothesis frozen. Use validation for model selection under the declared training, candidate, pairing and feasibility rules. Statistical plans include normalized covariance loss, paired tail loss, circular moving-block inference and Holm adjustment for secondary hypotheses.

Generate targets after the scheduled signal close and fill at the next complete common valid close without recalculating targets from fill prices. Prior holdings earn the fill-session return. Drift holdings between fills. Separate fitting and conditional windows and retain the frozen HMM and scaler between refits, advancing the forward filter sequentially. The execution protocol defines missing marks, delays, cancellation, partition initialization, first scored interval and terminal marks. Preserve half-L1 turnover including the cash leg and multiplicative cost deduction at fills. The primary cost is 10 bps per unit of turnover. The [accounting guide](EXECUTION_ACCOUNTING.md) defines net scenario overlays and gross ledger joins.

Historical adjusted closes may be revised retrospectively. Original publication times and point-in-time price vintages are unavailable. ETF selection and survivorship bias, proxy tracking and modeled costs limit inference. FRED is excluded from the primary model. The 2022–2026 quarantine overlaps earlier application work. Keep it sealed for strategy development and obtain independently controlled unseen or prospective observations before making fresh confirmatory claims.

See the [research plan](MILESTONE_4_RESEARCH_PLAN.md), [execution protocol](EXPERIMENTAL_PROTOCOL.md), [strategy definitions](BENCHMARK_STRATEGIES.md), [statistical plan](STATISTICAL_EVALUATION_PLAN.md), and [locked-test policy](LOCKED_TEST_POLICY.md).

## Planned regime-centered interface

Use ink `#0E1116`, surfaces `#151A21` and `#1B2129`, restrained hairline borders, Geist UI text and JetBrains Mono for numbers. Regime colors are Calm `#1D9E75`, Transition `#EF9F27`, Stress `#D85A30` and Crisis `#A32D2D`. Support dark and paper themes, Terminal and Report density, reduced motion and accessible desktop and tablet layouts.

Plan a global historical regime ribbon with current probabilities, regime accents, a Cmd/Ctrl+K palette and terminal commands. Include fan charts, historical network time travel, regime-shaded time series, underwater drawdown, allocation treemaps, signed risk contributions, methodology popovers, an interactive scenario sandbox and a reproducibility footer. Centralize design tokens. Use Visx or D3 selectively when justified.

## Proposed multi-agent research

Inspired by work with Professor Yubai Yuan at Penn State. A central orchestrator coordinates Market Regime, Portfolio Optimization, Quantitative Risk, Monte Carlo and Stress Testing solvers. Solvers call validated provider-independent quantitative tools. The critic checks mathematics, inputs, leakage, unsupported claims, inference, constraints, units and assumptions. The judge reviews the solver evidence, critique, revisions and independent verification. Use bounded revision loops and explicit stopping criteria.

Reuse Milestone 3 Phase 9 tool contracts and tracing. Link experiment, agent, message, parent-message and tool-call IDs. Record submission, server receipt, observable agent receipt, tool start and finish, critic and judge start and finish, delivery or acknowledgement, revisions, tokens, API cost and elapsed time. The planned Agent Intelligence Center shows architecture, communication graph, execution timeline, structured calls, numerical evidence, critique, decisions, revisions, latency and tokens, with research export.

Measure numerical accuracy, unsupported claims, constraint violations, error detection and correction, repeatability, communication latency, tool time, end-to-end duration, tokens, API cost and the accuracy–cost tradeoff. Use independent numerical references and separate development and held-out benchmarks. The seven public mathematical references and four public critique fixtures are development resources. Keep grading keys and empirical holdouts outside agent access. An LLM judge supplements deterministic validation.

Keep this study distinct from the portfolio experiment. A working manuscript title is *Evaluating Multi-Agent LLM Architectures for Quantitative Financial Risk Analysis: Accuracy, Reliability, and Computational Efficiency*. Findings, faculty feedback and submission remain prospective. See the [integration plan](MULTI_AGENT_INTEGRATION_PLAN.md).
