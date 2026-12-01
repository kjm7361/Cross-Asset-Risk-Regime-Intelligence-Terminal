# Cross-Asset Risk & Regime Intelligence Terminal

A reproducible quantitative research terminal for analyzing cross-asset dependence, market regimes, and portfolio risk. It connects validated mathematical engines to an interactive Next.js interface and preserves the inputs behind each result. The platform supports research and scenario comparison. It does not claim investment performance.

![Risk Intelligence Dashboard rendered from the local ETF cache](docs/screenshots/risk-dashboard.jpg)

[Milestone 3 release report](docs/MILESTONE_3_FINAL_REPORT.md) · [System architecture](docs/SYSTEM_ARCHITECTURE.md) · [API inventory](docs/API_INVENTORY.md) · [Mathematical validation](docs/MATHEMATICAL_VALIDATION_MATRIX.md)

## Quick start

Requirements: Node 22+, Python 3.11+, and `uv`.

```bash
cd backend
uv sync --locked --extra test --extra research
uv run uvicorn app.main:app --reload
```

In a second terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open `http://localhost:3000`; API documentation is at `http://localhost:8000/docs`.

To fetch current public data, call `POST /api/data/refresh`. The operation requests daily observations from 2005 onward, writes a versioned local Parquet cache plus coverage metadata, and returns provider failures explicitly. The checked-in default remains a small deterministic sample of real month-end ETF adjusted closes. HMM fitting displays an unavailable state until at least 120 complete observations exist.

## Architecture

- `frontend/`: strict TypeScript Next.js App Router UI, ECharts, Framer Motion.
- `backend/`: FastAPI schemas, provider-aware data engine, validation, and quantitative calculations.
- `data/raw`: reserved for immutable provider payloads; `data/processed` contains ignored local caches.
- `docs/`: methodology, model, provenance, architecture, and paper-foundation notes.

## Tests, builds, and reproducibility

```bash
cd backend
uv run pytest -q
uv run pytest -q tests/test_quantitative_audit.py -k reference_fixture
```

```bash
cd frontend
node --test tests/dashboard-state.test.mjs
./node_modules/.bin/tsc --noEmit --strict --incremental false
NEXT_PUBLIC_GIT_COMMIT="$(git rev-parse HEAD)" npm run build
```

The [release report](docs/MILESTONE_3_PHASE_10_REPORT.md) records the verified workflows and exact results. The [performance suite](docs/PERFORMANCE_BENCHMARKS.md) reports measured cold and warm workloads.

For deployments with Docker Compose, build with `NEXT_PUBLIC_GIT_COMMIT="$(git rev-parse HEAD)" docker compose up --build`. The frontend defaults to `localhost:3000` and the backend to `localhost:8000`. Use [.env.example](.env.example) for relevant settings. Compose mounts `./data` for the cache and saved stress scenarios. Local jobs and cache entries expire or disappear on process restart. The APIs are designed for a trusted local environment.

For reproducible calculations, preserve the exported request, dataset SHA-256, cutoff, numerical runtime versions, seed, quantities and revision. Keep the original price files and macro cache separately under applicable provider terms. The source table hash identifies the loaded cache. Each endpoint's dataset ID identifies its filtered input when applicable. Git build metadata is present when supplied at build time. Original vendor vintages and exact publication timestamps are unavailable.

## Market-regime research

The regime endpoint fits 2–5 state full-covariance Gaussian HMM candidates on a chronological 75/25 train/validation split. Scalers and parameters use training observations only. Model selection uses validation log likelihood per observation. Filtered and one-step predicted probabilities are separated from smoothed hindsight probabilities; the API records the first date after which the selected model is decision-eligible.

The feature set uses SPY returns, trailing SPY volatility, trailing SPY–IEF correlation, and—when the FRED cache is present—the observed `BAMLH0A0HYM2` high-yield option-adjusted spread and `T10Y2Y` yield-curve slope. Without the macro cache, the API explicitly labels HYG-minus-LQD and IEF-minus-SHY as ETF proxy fallbacks. Expanding-window walk-forward estimates refit on configurable historical intervals and record each model's `trained_through` date.

Advanced portfolio optimization, stress testing, experiment persistence, and causal network analysis remain outside Milestone 2. ETF returns are proxies and are not equivalent to direct holdings. Yahoo availability and adjusted-price conventions can change and should be reviewed for publication-grade research.

## Quantitative risk engine

Open **Portfolio Laboratory** to enter weights manually or select assets and optimize under allocation, class exposure, and turnover limits. Choose an expected-return model, covariance estimator, and estimation window. The laboratory charts the efficient frontier and fitted allocation and sends optimized weights directly to the risk API. Change settings to recalculate the active optimization, or select **Use manual allocations** to return to the original flow.

Send selected tickers, an optimization method, and optional constraints to `POST /api/portfolio/optimize`. Use `POST /api/portfolio/efficient-frontier` for frontier-only requests. The risk API accepts fixed weights or a historical weight schedule for VaR backtests.

All routes use `POST`. Send decimal weights, such as `{"weights":{"SPY":0.6,"IEF":0.4},"benchmark":"SPY","estimation_window":252}`, to `/api/risk`. The summary includes performance, modeled and realized volatility, portfolio/asset risk contributions, drawdown, benchmark exposures, and VaR/Expected Shortfall. Focused routes under `/api/risk` include `/var`, `/expected-shortfall`, `/contributions`, `/rolling`, `/drawdown`, `/benchmark`, `/backtest`, `/sensitivity`, and `/covariance-comparison`. OpenAPI documents the request and response models.

The engine supports native, daily, weekly, or monthly observations where the dataset permits them, 90% through 99% confidence levels including 97.5%, and configurable notional, horizon, and risk-free rate. Daily data require the historical cache. The bundled prices support a shorter monthly demonstration. See the [mathematical models](docs/MATHEMATICAL_MODELS.md), [Phase 3 implementation report](docs/MILESTONE_3_PHASE_3_REPORT.md), and [development checklist](docs/DEVELOPMENT_CHECKLIST.md).

## Monte Carlo Simulation

Open **Monte Carlo Simulation** from the sidebar or use **Simulate allocation** in the Portfolio Laboratory to carry over full-precision weights and calibration assumptions. The page supports Gaussian, covariance-matched Student-t, and independent or moving-block historical bootstrap. Run manual or optimized allocations with buy-and-hold or periodic rebalancing, and compare all three models under historical-return assumptions.

The simulator requires at least 20 complete daily return observations from the historical cache. The bundled monthly sample remains available for earlier analytics. Use **Calibration through** for point-in-time scenarios. Sampling intervals describe precision conditional on the fitted model.

The validated POST routes under `/api/simulation` are `/run`, `/compare`, `/distributions`, `/paths`, and `/convergence`. Results contain bounded summaries, seed, calibration details, and execution time. See the [mathematical models](docs/MATHEMATICAL_MODELS.md), [Phase 4 report](docs/MILESTONE_3_PHASE_4_REPORT.md), and [Monte Carlo screenshot](docs/screenshots/monte-carlo-dashboard.jpg).

## Stress Testing Laboratory

Open **Stress Testing** or select **Stress test allocation** from the Portfolio Laboratory. The four workspaces cover historical replays, direct and factor shocks, cross-portfolio scenario comparisons, and reverse stress. The builder also compares analytical covariance risk and paired conditional Monte Carlo simulations. Historical replays require a daily price cache with enough coverage for the selected holdings. Curve and credit factor models require the FRED cache.

Temporary comparison drafts live in the active page. Explicit saves persist in the API server's local scenario database under its existing data directory. Download CSV for summary metrics or JSON for the full results and inputs. See the [Phase 5 report](docs/MILESTONE_3_PHASE_5_REPORT.md) and [mathematical models](docs/MATHEMATICAL_MODELS.md).

## Regime-Aware Risk

Open **Regime-Aware Risk** in the sidebar, or send exact weights from the Portfolio Laboratory. The workspace fits a point-in-time Gaussian HMM with two to five states and compares hard or probability-weighted conditional moments, predictive mixtures, and portfolio allocations. Run Markov-switching Monte Carlo, explore entry and persistence probabilities, or evaluate conditional stress. Hindsight-smoothed probabilities are confined to the descriptive history view.

The typed endpoints are under `/api/regime-risk`. They require the historical daily cache and a distinct training and estimation sample. See the [Phase 6 implementation report](docs/MILESTONE_3_PHASE_6_REPORT.md) and [mathematical models](docs/MATHEMATICAL_MODELS.md).

## Risk Intelligence Dashboard

Open **Risk Intelligence Dashboard** from the sidebar, or send the full-precision optimizer allocation from **Portfolio Laboratory → Open risk dashboard**. Configure the valuation cutoff, calibration assets, estimator, confidence, loss horizon and portfolio notional once. The history controls bound chart display and backtest scoring. Simulations and scenario runs start on demand.

The historical charts report close-dated descriptive risk. VaR exception charts align each earlier forecast with the end of its subsequent realized horizon. The regime ribbon shows filtered state probabilities and the forecast chart shows predicted probabilities. The phase 6 conditional risk tables report one-day tails separately from the configurable executive loss horizon. Exports preserve the settings, calculations and provenance behind current results.

See the [dashboard architecture](docs/ARCHITECTURE.md#risk-intelligence-dashboard) and the [Phase 7 implementation report](docs/MILESTONE_3_PHASE_7_REPORT.md). To show a build revision in research exports, supply the public Git hash via `NEXT_PUBLIC_GIT_COMMIT` when building the frontend.

## Research roadmap

[Milestone 4 proposes a locked walk-forward comparison](docs/MILESTONE_4_RESEARCH_PLAN.md) of regime-aware and conventional allocations. The [development tracker](docs/DEVELOPMENT_CHECKLIST.md) preserves the eight-milestone scope. The [multi-agent integration plan](docs/MULTI_AGENT_INTEGRATION_PLAN.md) is proposed work and documents existing tool and trace contracts.

### Proposed research milestones

The roadmap is informed by the LLM-agent evaluation research with Professor Yubai Yuan. The quantitative endpoints remain deterministic and independent of agent frameworks. Regime-aware risk integration is part of the existing terminal; the proposed research milestones build on its typed quantitative endpoints.

- **Milestone 6 · Multi-Agent Research Architecture.** Server/orchestrator, specialist quantitative solver agents, critic and judge roles, structured tool calling, and execution tracking.
- **Milestone 7 · Agent Evaluation and Benchmarking.** Single-agent versus multi-agent experiments, numerical accuracy, correction and constraint detection, runtime and token/cost recording, repeated trials, and ablation studies.
- **Milestone 8 · Research Paper and Experimental Results.** Reproducible evidence, statistical significance analysis, and manuscript preparation.


## Master roadmap

| Milestone | Scope |
| --- | --- |
| 1 | Terminal foundation and historical data |
| 2 | Market regime and cross-asset intelligence |
| 3 | Portfolio construction, risk, simulation, stress, regime integration, dashboard and mathematical validation |
| 4 | Comparative out-of-sample and walk-forward portfolio research |
| 5 | Advanced models and regime-adaptive UI redesign |
| 6 | Proposed multi-agent research architecture |
| 7 | Proposed agent evaluation and benchmarking |
| 8 | Proposed research paper and experimental results |

## Asynchronous analytics

Risk Intelligence Dashboard simulation and comparison panels submit bounded jobs. Running cancellation is displayed as pending until the worker exits. Direct analytical endpoints remain available. Inspect the typed tool registry at `/api/tools` and local execution diagnostics at `/api/execution/diagnostics`. Jobs and caches are temporary per backend process. The Docker data volume retains market data and persisted stress configurations.

The Compose backend starts with a health check, bounded workers and locked Python dependencies. The frontend uses the configured `NEXT_PUBLIC_API_URL` at build time. The standalone PostgreSQL service is available through the optional Compose profile and requires a password provided via the environment. See [Phase 9 report](docs/MILESTONE_3_PHASE_9_REPORT.md) and [execution configuration](docs/EXECUTION_TRACING.md).
