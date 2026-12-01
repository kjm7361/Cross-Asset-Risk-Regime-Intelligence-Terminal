# Architecture

The browser requests structured analytics from FastAPI; it never calculates or invents financial metrics. FastAPI loads the latest validated local Parquet cache or the bundled historical sample, computes returns and metrics, and responds with Pydantic-validated payloads. OpenAPI documents the contract.

Expensive model fitting will live behind durable experiment jobs in later milestones. PostgreSQL is reserved for experiment metadata and SQLite will remain the zero-configuration fallback. Raw provider observations, processed datasets, and synthetic scenarios remain physically and semantically separate.


## Risk Intelligence Dashboard

The dashboard is a workspace within the existing Next.js terminal. `risk-dashboard-workspace.tsx` coordinates portfolio configuration and renders independently addressable summary, exposure, history, simulation, stress, regime, dependency, and reproducibility panels. The Portfolio Laboratory hands off its exact optimizer weight map. The dashboard can also solve a new allocation using the existing optimizer. Regime allocation adoption retains the solver's exact weight map.

`dashboard-state.ts` projects the shared configuration onto endpoint-specific request objects. For example, a notional edit invalidates monetary risk and scenario results while preserving historical returns and correlation results. `use-dashboard-panel.ts` debounces automated requests, aborts superseded requests, and keys responses to the submitted input and run. Simulations, factor fits, stress calculations and conditional allocations require explicit runs. Valid results, errors, loading and stale data have independent panel states.

The backend contributes two bounded, typed chart contracts. `POST /api/risk/dashboard/history` returns date-indexed portfolio and benchmark wealth, drawdowns, rolling risk and binned horizon distributions. `POST /api/risk/dashboard/dependencies` returns selected-universe covariance, implied correlation, rolling pair correlation, and the retained correlation graph. Existing FastAPI models drive the other panels. Optimizer, risk and backtest requests accept an optional as-of cutoff. The backtest accepts an optional first forecast return date and uses earlier data for estimation.

The reusable methodology component reports the assumptions of the endpoint that produced each panel. Export schema `risk-dashboard-v1` includes exact weights, requests, numerical results, per-panel metadata, and statuses for unavailable panels. These typed data contracts provide future research agents with deterministic outputs and provenance. The architecture retains the eight-milestone project roadmap in the README.

## Analytical execution

The `backend/app/execution` package keeps bounded compute, caching, typed tool registration and tracing outside the quantitative engines. Completed job responses are serialized using the original endpoint response model. The key includes the tool contract version, SHA-256-backed dataset identities, and the complete validated request, including chronological cutoffs, asset order, weighting, seed and model assumptions. Jobs fail closed if the data snapshot changes in flight. In-process single-flight shares identical concurrent work without changing the status or IDs of the consuming jobs.

Before model fitting, cached tables can project Parquet assets and apply timestamp filters when a compatible Parquet index is present. Price and macro caches are atomically replaced during refresh. Content-addressed return, covariance, correlation and PCA intermediates retain exact inputs including missing values and dates. HMM fits are keyed to the exact standardized training matrix and fit controls. Each caller receives an isolated model. File updates invalidate relevant views, and historical cutoffs form distinct prefixes. The job diagnostics endpoint exposes hit, miss and shared rates. `DELETE /api/execution/cache` clears caches without evicting retained jobs.

The Risk Intelligence Dashboard uses jobs for simulation, regime-switching comparison and scenario comparison. It polls real status, allows cancellation, reports measured runtime, and discards obsolete data when configuration changes. Existing direct routes preserve their payloads. See [execution tracing](EXECUTION_TRACING.md), [quantitative tool registry](QUANTITATIVE_TOOL_REGISTRY.md), and [measured performance](PERFORMANCE_BENCHMARKS.md).
