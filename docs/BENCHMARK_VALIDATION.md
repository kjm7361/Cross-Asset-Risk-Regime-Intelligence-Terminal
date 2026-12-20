# Phase 4 benchmark validation

Phase 3 was present on GitHub main through PR #4. The checked-out Phase 3 tip and its remote matched at 41aed44. The base passed 288 backend and five frontend tests. The tracked and installed snapshot manifests matched byte for byte and each partition SHA-256 matched. Quarantine verification was restricted to file integrity.

## Checks on implementation 7da3cd5

| Check | Outcome |
| --- | --- |
| Full backend suite | 314 passed, zero failures or skips, 1,418 warnings |
| New conventional benchmarks | 26 passed, zero failures or skips |
| Combined benchmark, accounting, research data, optimizer and API subset | 88 passed, zero failures or skips |
| Independent existing numerical references | 7 passed, 17 unrelated cases deselected |
| Frontend state tests | 5 passed, zero failures or skips |
| Strict TypeScript and production build | Passed in an isolated frontend copy |
| Chromium dashboard workflow | Passed on local services with real application marks through 2021-12-31 |

Subsets overlap the full suite. The full suite used an isolated application cache with real prices through 2021 and synthetic later marks for legacy tests. Browser checks covered optimizer handoff, API agreement, regimes, simulation, stale state, stress, history, dependencies, exports, tablet and keyboard. The new benchmark routes were exercised through FastAPI TestClient. The existing Phase 3 report and experimental protocol supply the accounting specification. Separate WALK_FORWARD_ENGINE.md and BACKTEST_ACCOUNTING.md files were absent.

From backend run the existing Python environment with `-m pytest -q tests/test_conventional.py`. The five-asset diagonal fixtures compare minimum variance to normalized inverse variance and risk parity to normalized inverse volatility. Binding bounds, a singular matrix, zero variance, missing observations and classes, small universes and simulated optimization failures exercise diagnostics. The shrinkage reference computes the empirical covariance, identity target and finite-sample shrinkage directly from centered outer products. The risk engine and calibrated optimizer share the selected columns. Changing an excluded UUP input changed dataset provenance while preserving the primary E decisions.

Each arm was replayed after changing future SPY marks and withholding the next IEF fill. Earlier decisions and targets matched. The fill moved by one session. C retained its training allocation. D–F responded only at subsequent decisions. Extended quarterly cases verified all 16 weights for A–F. EB remained monthly and independent of unrelated missing marks. Paired checks reject mismatched snapshots and EB. Injected solver failures produced inconclusive coverage. The API rejected quarantine and unimplemented strategy requests.

The [validation results](MILESTONE_4_PHASE_4_REPORT.md) use the genuine frozen training and validation partitions. F's maximum absolute risk-share deviation reached 6.03 percentage points across decisions. Its constrained objective and signed contributions are retained for audit. No regime-aware comparisons, cost sensitivities or final significance tests were conducted.
