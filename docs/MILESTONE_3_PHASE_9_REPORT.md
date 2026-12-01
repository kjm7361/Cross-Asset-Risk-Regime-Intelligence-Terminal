# Milestone 3 Phase 9 · Performance and backend engineering

Phase 9 starts from accepted Phase 8 commit `c769de206be97f00df3a5973d569c06ed3b1172d`, verified on the configured GitHub `main` branch. The baseline was 210 backend tests and five frontend tests. All 21 Phase 8 model families and seven independent quantitative benchmarks were retained.

## Results

| Representative workload | Baseline median | Phase 9 median |
| --- | --- | --- |
| Price load, repeated local cache | 3.51 ms | 0.06 ms |
| HMM fit and API response | 220.45 ms | 74.65 ms |
| Regime probability API | 101.17 ms | 61.67 ms |
| VaR backtest | 130.94 ms | 125.37 ms |
| Gaussian Monte Carlo, 5,000 paths | 13.81 ms | 9.83 ms |
| Gaussian Monte Carlo, 100,000 paths × 252 days × 16 ETFs | 2,896.18 ms | 2,848.26 ms |
| Large Gaussian process peak RSS | 344.1 MB | 333.5 MB |
| Standalone return matrix | 2.45 ms | 2.66 ms |

Cold HMM calls were close to baseline and sometimes slower. Warm reuse accounts for the larger improvement. Detailed latency, CPU time, tracked allocations, uncached results, repeat counts and direct backpressure numbers are in [Performance benchmarks](PERFORMANCE_BENCHMARKS.md). Results describe local runs on a real 5,499-row ETF dataset.

In the ten-user mixed cold burst, all ten jobs completed, with three misses, one shared calculation and six hits. End-to-end p95 was 117.16 ms, and health p95 was 17.18 ms. In the warm burst all ten jobs hit the completed result cache. Direct overload reached HTTP 503 while the queued workload completed under configured bounds.

## Changes

- Added bounded local caches for prices, macro data, metadata, return and dependence matrices, PCA, exact fitted HMMs and registered analytical results. Added file fingerprints, atomic cache replacement, snapshot checks, configurable job cache capacity, TTL, single-flight and cache diagnostics.
- Reused one Monte Carlo loss sort across sensitivity levels and existing tail summaries. Reduced maximum drawdown intermediate allocation without changing path or random draw order. Retained the optimizer's deterministic request-local frontier warm starts, reused prepared covariance inputs and left solver objectives and constraints intact.
- Added explicit queued, running, completed, failed and cancelled statuses with deadlines, bounded admissions, temporary history and results. A running native computation holds its slot until it exits. Requests and jobs carry valid correlation IDs, timestamps and provenance. The dashboard uses asynchronous execution for portfolio simulation, regime switching and stress comparisons.
- Added 12 typed quantitative tool descriptors derived from the original FastAPI contracts and optional experiment context. See [execution tracing](EXECUTION_TRACING.md) and the [quantitative registry](QUANTITATIVE_TOOL_REGISTRY.md). Existing result and request formats remain available on their original routes.
- Updated locked container dependency installation, build-time frontend URL configuration, health checks and worker limits. Static Compose validation and offline `uv lock --check` passed. Docker and Podman were unavailable, so actual image builds and startup could not be verified.

## Verification and limitations

**216 backend tests and five frontend tests passed.** The backend count includes six new engineering cases covering cold and warm caching, exact-key concurrency, dataset replacement and historical cutoff isolation, bounded jobs, honest cancellation, timeouts, validation, provenance and trace parent links. All seven independent quantitative fixtures passed separately. Strict TypeScript and the production Next.js build passed. Chrome verified cancellation and retry against the real backend, seeded results, stale-response suppression, error recovery, stress jobs, numerical export and the existing analytical views.

The warmed 100,000-path Gaussian result was numerically identical to baseline under the benchmark digest. The other Monte Carlo models and optimization methods retained their benchmark results. Regime outputs matched within floating-point tolerance across separate processes.

The queues, caches and traces are process-local. Clearing caches does not cancel retained computations. Calculation status can report that a deadline passed while a native worker is still active. Digest-backed snapshots protect computation against observable data changes. They do not establish historical publication times or vendor vintages. Existing browser workspaces continue to use either their original direct API or the explicitly integrated dashboard jobs. Phase 10 remains pending.
