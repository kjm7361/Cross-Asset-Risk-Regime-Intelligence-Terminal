# Architecture

The browser requests structured analytics from FastAPI; it never calculates or invents financial metrics. FastAPI loads the latest validated local Parquet cache or the bundled historical sample, computes returns and metrics, and responds with Pydantic-validated payloads. OpenAPI documents the contract.

Expensive model fitting will live behind durable experiment jobs in later milestones. PostgreSQL is reserved for experiment metadata and SQLite will remain the zero-configuration fallback. Raw provider observations, processed datasets, and synthetic scenarios remain physically and semantically separate.


## Risk Intelligence Dashboard

The dashboard is a workspace within the existing Next.js terminal. `risk-dashboard-workspace.tsx` coordinates portfolio configuration and renders independently addressable summary, exposure, history, simulation, stress, regime, dependency, and reproducibility panels. The Portfolio Laboratory hands off its exact optimizer weight map. The dashboard can also solve a new allocation using the existing optimizer. Regime allocation adoption retains the solver's exact weight map.

`dashboard-state.ts` projects the shared configuration onto endpoint-specific request objects. For example, a notional edit invalidates monetary risk and scenario results while preserving historical returns and correlation results. `use-dashboard-panel.ts` debounces automated requests, aborts superseded requests, and keys responses to the submitted input and run. Simulations, factor fits, stress calculations and conditional allocations require explicit runs. Valid results, errors, loading and stale data have independent panel states.

The backend contributes two bounded, typed chart contracts. `POST /api/risk/dashboard/history` returns date-indexed portfolio and benchmark wealth, drawdowns, rolling risk and binned horizon distributions. `POST /api/risk/dashboard/dependencies` returns selected-universe covariance, implied correlation, rolling pair correlation, and the retained correlation graph. Existing FastAPI models drive the other panels. Optimizer, risk and backtest requests accept an optional as-of cutoff. The backtest accepts an optional first forecast return date and uses earlier data for estimation.

The reusable methodology component reports the assumptions of the endpoint that produced each panel. Export schema `risk-dashboard-v1` includes exact weights, requests, numerical results, per-panel metadata, and statuses for unavailable panels. These typed data contracts provide future research agents with deterministic outputs and provenance. The architecture retains the eight-milestone project roadmap in the README.
