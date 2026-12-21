# Phase 5 verification

The verified local Phase 4 baseline included GitHub main 02ceb2d and passed 314 backend tests with 1,418 warnings plus five frontend tests. Phase 4 had no fetched remote branch. The local snapshot manifest matched the tracked file and all three partition hashes matched. Quarantine inspection was limited to file integrity. The Phase 3 report and experimental protocol supply the execution specification. Separate WALK_FORWARD_ENGINE.md and BACKTEST_ACCOUNTING.md files were absent.

| Check | Result |
| --- | --- |
| Backend regression | 340 passed, zero failed or skipped, 2,084 warnings |
| New conditional subset | 26 passed, zero failed or skipped, 489 warnings |
| Existing independent references | 7 passed, 17 unrelated cases deselected, no reported warnings |
| Frontend state suite | 5 passed, zero failed or skipped, one module-type warning |
| Strict TypeScript and Next.js production build | Passed in an isolated source-matched frontend copy |
| Chromium dashboard integration | Passed on isolated local services with application data through 2021 |

The full suite includes the new cases, optimizer, accounting, historical mutation, access-policy and API checks. Existing late-date application tests used an isolated cache with deterministic synthetic extensions after 2021. Empirical replays used only the installed frozen snapshot. Browser checks covered optimizer handoff, numerical agreement, regimes, simulation, stale state, stress, history, dependencies, export, tablet and keyboard. API checks exercised typed regime discovery, submission, completion, forecasts, fits and quarantine rejection. The browser workflow preceded the final audit-field and pairing refinements. No frontend source changed.

Run `.venv/bin/python -m pytest -q tests/test_conditional.py` from backend. The independent three-row fixture checks hard ties, conditional means, sample covariance, weighted normalization, ESS 36/14 and diagonal shrinkage. A two-state chain gives first executable probabilities (0.5, 0.5) and two-interval average (0.525, 0.475). Independent outer products verify between-state variation. Permuting native state order with the inverse mapping preserves allocations. The diagonal and binding risk-budget tests in test_conventional.py exercise the same solver as R5. R5's component shares are checked directly. The weighted tail fixture assigns 2% to a crash and 3% of the worst 5% to the next loss, giving an optimal allocation (0.3,0.3,0.3,0.1,0) and CVaR 0.094. A separate check minimizes across empirical loss breakpoints.

Six future-mutation cases independently rebuild snapshots after changing later SPY prices and removing an IEF fill mark. Earlier fits, preprocessing, conditional ledgers and targets match exactly. A training-only scaler check reproduces the fitted center and scale. Independent seeded fits originally differed at roughly 1e-14 due to parallel reductions. Research fitting now limits numerical thread pools to one during fitting. The cache includes snapshot, date, training bounds, model and universe configuration, probability convention, seed and standardized matrix identity. This is computational chronology within the frozen data. It cannot recover original vendor vintages.

Additional cases cover invalid transitions, nonconvergence, rare states, solver errors, confidence retention, E fallback, feasible drift, turnover constraints, exploratory shrinkage, JSON round trips and fixed-seed replay. See the [measured default run](MILESTONE_4_PHASE_5_REPORT.md) for empirical support, timing and coverage.
