# Milestone 3 Phase 10 · Final verification and release

The Phase 9 checkpoint `fecff9bdcd29f47489651771fe21b854f5aba0b0` was confirmed on GitHub’s default branch and used as the release base. Its current baseline was 216 backend tests and five frontend tests. Phase 10 added six release cases while retaining the seven independent quantitative benchmarks and all 21 validated model families.

## Workflow evidence

| Workflow | Verified sequence and assertions |
| --- | --- |
| A · Portfolio | Real constrained SPY/IEF optimization at 2025-12-31, exact weight transfer, matching covariance volatility, asset order and dataset identifier in the risk API. Chrome also verified optimizer handoff to dashboard. |
| B · Simulation | Fitted daily Gaussian, Student-t, independent bootstrap and moving blocks at a shared cutoff. Checks compared weights, estimation end, five-day paths and VaR/ES ordering. The browser verified a real seeded result. |
| C · Stress | March 2020 observed replay and a direct shock in one comparison; asset contributions reconciled on both. The direct scenario returned −112,000 on a 1,000,000 notional. |
| D · Regime | One fitted date propagated through filtering, conditional covariance, optimization and risk. The fitted model version, dataset ID and estimation window agreed. The resulting allocation reconciled with its reported unconditional risk. |
| E · Dashboard | Chrome verified historical and conditional charts, signed contribution, matched Monte Carlo tail values, stress and backtesting, stale-result isolation, recovery, metadata and JSON/CSV exports. Tablet width and keyboard focus were exercised. |
| F · Asynchronous execution | Queued submission → completed result. Seeded paths, risk metrics and sensitivity matched the direct API exactly. Request IDs joined to job traces. Chrome verified real cancellation followed by retry and rendering. |

The [feature inventory](MILESTONE_3_FINAL_REPORT.md) records implemented, unavailable and planned work. The [API inventory](API_INVENTORY.md) enumerates 58 operations across 56 paths. All 37 JSON request examples were checked against the installed Pydantic contracts. The OpenAPI-to-registry test confirms schema agreement for the representative simulation tool.

## Numerical and research integrity

The verified local historical cache contained 5,499 rows across 16 ETFs. The release preserved the historical prefix and leakage tests covering returns, conditional probabilities, covariance, optimization, stress and simulation. The monthly fallback reported real bundled observations and rejected unsupported daily simulation inputs. The new provenance contract publishes a full price-table SHA-256 and numerical package versions. CSV and JSON retain unrounded requests and results. An explicit build revision is supported by the frontend and Compose.

The browser replay used the minimum-variance SPY/IEF portfolio on dataset `ds_9f1fbdd3cb0e`. The recorded five-day 95% historical VaR was 1.4065276272%, historical ES was 1.6346022649%, and the seeded Gaussian Monte Carlo VaR was 1.4587040878%. These are outputs under stated assumptions. History lacks original vendor vintages and authoritative publication times. Computation on a dated prefix is not proof of historical data availability.

## Engineering and dependency verification

The representative [performance rerun](PERFORMANCE_BENCHMARKS.md#phase-10-repeat-run) completed all 25 workloads. A separate clean backend environment installed from the locked Python dependencies and imported the service. A clean npm installation from the JavaScript lock also succeeded.

ECharts 6.1.0 and the PostCSS 8.5.34 override resolved the findings in the frontend production scan. The final npm report showed zero known vulnerabilities. The Python lockfile scan reported two duplicate records for one PyArrow package advisory. The advisory excludes the Python binding from the affected Arrow C++ configuration, and this application reads Parquet. The validated Python dependency range was retained. [ECharts advisory](https://github.com/advisories/GHSA-fgmj-fm8m-jvvx) · [Arrow advisory](https://github.com/advisories/GHSA-rgxp-2hwp-jwgg)

The two Dockerfiles, Compose configuration, mounts, health checks, environment values and lockfiles were reviewed. Docker and Podman were unavailable in the release environment, so container runtime remains **unavailable**. The native backend and production web build served requests successfully. Data and saved stress scenarios persist on disk. Jobs, results and diagnostics remain process-local.

## Regression results

- Full backend suite: **222 passed, 0 failed, 0 skipped**. The release-candidate run reported 995 dependency and deprecation warnings, mostly from hmmlearn.
- Independent numerical reference selection: **7 passed, 17 deselected**.
- Frontend: **5 passed, 0 failed, 0 skipped**. Strict TypeScript and the production build passed.
- Chrome integration: passed against the running API and production build. The [risk screenshot](screenshots/risk-dashboard.jpg) and [simulation screenshot](screenshots/monte-carlo-dashboard.jpg) were captured from the real-data run.
- No unresolved critical or high mathematical defects were found within the audited scope. Proposed agent services and Milestone 4 locked experiments remain unimplemented.

## Release chain

The release candidate is developed on `milestone-3-phase-10`. GitHub had no existing tag convention. Proposed release tag for a separately authorized tagging step is `milestone-3-v1.0.0`. The release uses a fast-forward of the verified commit onto `main` so the default repository page shows the release without a merge commit.

### Published release verification

The release revision `31af1905e8aa6c1550050dbad0fe2846bc7c043b` was published directly to GitHub `main` by fast-forward. The post-fast-forward run in a fresh locked Python environment passed 222 backend tests and all seven standalone numerical references. The backend run reported 996 warnings. The five frontend tests, strict TypeScript, and production build passed. Chrome confirmed that the exported Git revision matched the release revision. Local and GitHub `main` were synchronized after publication.
