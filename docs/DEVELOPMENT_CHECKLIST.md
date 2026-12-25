# Development checklist

Milestone 4 Phases 1–8 implemented locally on milestone-4-phase-8. Verified source 3ff8e7d from 3b07ac1. [Report](MILESTONE_4_PHASE_8_REPORT.md) · [Resume instructions](ROBUSTNESS_STUDIES.md). All 21 paths and matched diagnostics finished. 406 backend and five frontend tests passed. No pending compute jobs. Cross-schedule ranking and independent review remain open. Keep quarantine sealed. Next after review is Phase 9 research UI.

On restart check git status and log, then read the report. From backend run `.venv/bin/python -m app.research.robust_paths` followed by `.venv/bin/python -m app.research.robustness` only if resuming or reproducing. Verified artifacts are data/research/results/phase8/21790a3a-dfcf-463e-a752-873985fb4ffd.json and its -review.json sibling. Preserve original local inputs.

## Milestones 1 and 2

- [x] Milestone 1 · Application Foundation. Native frontend, backend and data pipeline reverified. Container runtime remains unavailable in the release environment.
- [x] Milestone 2 · Market Regime Intelligence. Covariance, PCA, network, regime and walk-forward regression tests reverified.

## Milestone 3 · Portfolio and Risk Intelligence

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
- [x] Phase 4 · Monte Carlo Risk Simulation
  - [x] Implement Gaussian, covariance-matched Student-t, and independent or moving-block bootstrap.
  - [x] Support manual and optimized allocations with common calibration and both portfolio strategies.
  - [x] Verify path, tail, uncertainty, convergence, and distribution comparison calculations.
  - [x] Pass all previous tests, 38 new Monte Carlo tests, strict TypeScript, production build, and browser checks.
  - [x] Verify all five routes on historical ETF data and document runtime and limitations.
- [x] Phase 5 · Stress Testing Laboratory
  - [x] Verify historical coverage, replay attribution, regimes, and benchmark diagnostics.
  - [x] Validate direct and factor shocks, basis-point units, PSD covariance changes, and reverse scenarios.
  - [x] Reuse portfolio optimization, Phase 3 analytics, and seeded Phase 4 simulation.
  - [x] Verify comparison, durable configurations, exports, all regression tests, and browser workflows.
  - [x] Document limitations, benchmark results, and proposed future milestones.
- [x] Phase 6 · Regime-Aware Risk Integration
  - [x] Fit and align chronological HMM states and verify probabilities, uncertainty, and transition forecasts.
  - [x] Validate hard, weighted, and predictive covariance and portfolio tail models.
  - [x] Verify constraints, turnover, cost, stability rules, and full-precision allocation handoff.
  - [x] Verify Markov-switching and conditional stress on historical ETFs and synthetic reference cases.
  - [x] Pass all regression and leakage tests, strict TypeScript, production build, and browser workflows.
- [x] Phase 7 · Risk Intelligence Dashboard
  - [x] Connect the optimizer, unconditional and conditional risk, Monte Carlo, stress and cross-asset engines through one configuration.
  - [x] Verify exact weight handoff, chronological chart and forecast alignment, API response fidelity, and numerical units.
  - [x] Verify browser workflows, stale/error handling, keyboard focus, tablet layout and reproducible exports.
  - [x] Pass backend regression and dashboard tests, frontend state tests, strict TypeScript and a production build.
  - [x] Final acceptance review covers the regime ribbon, asset and class allocations, signed contributions, matched simulation results, methodology metadata, and the research export contract.
- [x] Phase 8 · Mathematical Validation
  - [x] Inventory 21 model families, classify findings, and correct critical and high code findings.
  - [x] Verify quantitative references, chronological invariance, and selected-universe covariance parity.
  - [x] Pass 210 backend cases, five frontend cases, strict TypeScript, production build, and Chrome integration.
  - [x] Document reproducible benchmarks, remaining data-vintage limitations, and held-out evaluation handling.
  - [x] Complete final acceptance review of all 21 families and validate seven numerical references plus four public critique fixtures.


- [x] Phase 9 · Performance and Backend Engineering
  - [x] Benchmark repeated and cleared-cache performance against the verified Phase 8 checkout, including the 100,000-path workload and concurrent load.
  - [x] Add versioned caches, bounded analytical jobs, execution tracing and typed quantitative tool descriptors.
  - [x] Verify cancellation, cache isolation, fixed-seed results, independent benchmarks and representative browser workflows.
  - [x] Pass 216 backend tests, five frontend tests, strict TypeScript and production build.
  - [x] Validate Compose configuration and locked dependencies. Record that container execution is unavailable locally.
- [x] Phase 10 · Final Verification, Documentation and Release
  - [x] Verify all six quantitative workflows on the real ETF cache and test the monthly fallback.
  - [x] Verify 222 backend tests, seven references, five frontend tests, strict TypeScript, production build and browser integration.
  - [x] Document 58 API operations, release evidence, architecture, reproducibility, security findings and unavailable Docker runtime.
  - [x] Preserve proposed Milestone 4 and multi-agent plans as future research.

## Master roadmap

- [ ] **Milestone 4 · Walk-Forward Research Experiments.** Locked model selection and evaluation, static and rolling benchmarks, measured costs and turnover, statistical tests and ablations. [Research plan](MILESTONE_4_RESEARCH_PLAN.md)
  - [x] Phase 1 · Research Design and Hypotheses. Define the primary and secondary tests, data, strategies, delayed execution and inference. Verify typed manifests and deny final-test execution. [Phase 1 report](MILESTONE_4_PHASE_1_REPORT.md)
  - [x] Phase 2 · Historical Data Preparation and Chronological Separation. [Verification report](MILESTONE_4_PHASE_2_REPORT.md).
    - [x] Verify the frozen manifest, all 16 ETF coverage records, provenance, deterministic hashes and shared-history eligibility.
    - [x] Verify historical access cutoffs and quarantine safeguards. The 2022–2026 interval was previously visible and cannot serve as a genuinely unseen confirmatory sample.
    - [x] Pass 269 backend tests, seven independent mathematical benchmarks, five frontend tests, strict TypeScript, production build and Chromium integration.
    - [x] Recover the verified GitHub checkpoint and local acceptance commit. Confirm all frozen partition hashes. Rerun 269 backend tests, 47 research checks as a subset, seven mathematical references, five frontend tests, strict TypeScript and the production build. [Recovery status](PROJECT_STATUS.md)
  - [x] Phase 3 · Walk-Forward Backtesting Engine. [Implementation and verification](MILESTONE_4_PHASE_3_REPORT.md). 288 backend tests passed, including 19 new tests. Built the authorized XNYS event loop with independent refit and rebalance schedules, rolling and expanding windows, frozen forward-filter state, delayed fills, drift, gap-aware marks, durable state and reproducible decision records. Verify cutoff and mutation invariance. [Execution protocol](EXPERIMENTAL_PROTOCOL.md)
  - [x] Phase 4 · Benchmark Portfolio Strategies. Verified A–F and contextual EB, 314 backend tests and 1,007 paired daily intervals. [Report](MILESTONE_4_PHASE_4_REPORT.md) · [Validation](BENCHMARK_VALIDATION.md)
  - [x] Phase 5 · Regime-Aware Portfolio Strategies. R1–R6 verified with 340 backend tests and 100% paired daily coverage. [Report](MILESTONE_4_PHASE_5_REPORT.md) · [Validation](REGIME_STRATEGY_VALIDATION.md)
  - [x] Phase 6 · Transaction Costs and Execution. 360 backend tests, 65 monthly and 60 quarterly validation cases, all 13 gross paths reproduced. [Report](MILESTONE_4_PHASE_6_REPORT.md) · [Cost matrix](COST_SENSITIVITY_ANALYSIS.md)
  - [x] Phase 7 · Statistical Performance Evaluation. [Report](MILESTONE_4_PHASE_7_REPORT.md).
  - [x] Phase 8 · Model Ablation and Robustness Studies. [21 configurations and schedule-specific proposals](MILESTONE_4_PHASE_8_REPORT.md). Independent review pending.
  - [ ] Phase 9 · Research Experiment Laboratory UI. Add asynchronous configuration, comparison, results, ablations and reproducible exports.
  - [ ] Phase 10 · Controlled Final Evaluation and Research Report. Freeze the selected protocol. Confirm only on independently controlled unseen or prospective data. Report exploratory evidence and pending confirmation if a valid sample is unavailable.
- [ ] **Milestone 5 · Advanced Models and UI/UX Redesign.** Regime-dependent accents and a global ribbon, ink and paper themes, Terminal and Report density, Geist and JetBrains Mono, keyboard-first command palette, and selective Visx/D3 use. Preserve and improve fan charts, time-travel dependency graphs, regime-shaded time series, underwater drawdown, signed contributions, methodology popovers, the API-backed scenario sandbox, reproducibility footer, responsive design and accessibility.
- [ ] **Milestone 6 · Multi-Agent Research Architecture.** Central orchestrator, specialist solvers, critic and judge, typed tools, iterative correction, communication traces, timelines and the Agent Intelligence Center. [Integration plan](MULTI_AGENT_INTEGRATION_PLAN.md)
- [ ] **Milestone 7 · Agent Evaluation and Benchmarking.** Compare single-model, tool-enhanced, solver–critic, solver–critic–judge and specialist-agent systems. Measure numerical accuracy, constraint violations, unsupported claims, corrections, latency, repeated-trial reliability, tokens and costs. Run architecture ablations.
- [ ] **Milestone 8 · Research Paper and Experimental Results.** Literature review, controlled trials, statistical assessment, figures, manuscript preparation, feedback and potential submission.
- [ ] **Milestone 9 · Public Website Deployment.** Publish the public application with protected data and research access boundaries.

[Phase 3 implementation report](MILESTONE_3_PHASE_3_REPORT.md) · [Portfolio integration report](MILESTONE_3_PORTFOLIO_INTEGRATION_REPORT.md) · [Phase 4 report](MILESTONE_3_PHASE_4_REPORT.md) · [Phase 5 report](MILESTONE_3_PHASE_5_REPORT.md) · [Phase 6 report](MILESTONE_3_PHASE_6_REPORT.md) · [Phase 7 report](MILESTONE_3_PHASE_7_REPORT.md) · [Phase 8 report](MILESTONE_3_PHASE_8_REPORT.md) · [Phase 9 report](MILESTONE_3_PHASE_9_REPORT.md) · [Phase 10 report](MILESTONE_3_PHASE_10_REPORT.md) · [Milestone 3 final report](MILESTONE_3_FINAL_REPORT.md)
