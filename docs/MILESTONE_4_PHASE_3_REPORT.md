# Milestone 4 Phase 3 · Walk-forward engine

The development branch `milestone-4-phase-3` integrates the GitHub merge `3f5face` and the local shared-history fix `3bc7f07` at `de271c9518a8a47de145c0291cd5587c68db826e`. Verification covered the working tree on that base. The tracked manifest matched the installed snapshot and all three partition SHA-256 digests matched. Quarantine inspection covered file hashes only.

## Local entry points

Run from `backend/` with the existing virtual environment and the pinned snapshot installed.

```python
from pathlib import Path
from app.research.walkforward import Config, EqualWeight, run

result = run(Config(), EqualWeight())
artifact = result.save(Path("../data/research/results"))
```

The default replay uses validation, monthly signals, a 252-session rolling return matrix and the primary universe. The fixed reference accepts an ordered mapping of all eligible symbols subject to the plan cap. The reference strategies test mechanics. Neither performs model selection. The optional HMM is disabled by default. Use `Config(hmm=True)` to exercise filtering.

For local asynchronous execution, instantiate `ReplayJobs` from `app.research.replay_jobs`, call `enqueue(Request())`, then use the returned ID with `lookup`, `cancel` and `result`. The existing Jobs framework bounds admission, traces execution, reports failures and discards cancelled results. Shut down the pool when the local client exits. Jobs are process-local. Save completed results explicitly for durable records. No public research routes were added.

## Timing and accounting

XNYS close timestamps are UTC. Event array order breaks ties at a close. The runner marks prior shares before trading and calculates targets after that session's events. The training-end signal initializes cash. Fill dates, scheduled first outcomes and actual availability are separate. Delays retain the original target. A pending target expires at the next signal or terminal mark. There is no forced liquidation. A missing held mark yields no NAV for that close. The next valid mark reconciles multi-session wealth separately from daily inference.

Records contain portfolio shares, market values, cash, drift, target and pretrade weights, turnover, missingness, eligibility changes, fit parameters and provenance. Turnover includes opening cash. The zero-cost policy reports gross NAV and returns only. The frozen design's 10 bps setting is recorded for provenance. Phase 6 owns the cost study. Coverage is per replay. Phase 7 must intersect eligible dates across strategies and enforce the paired threshold.

The Phase 2 decision reader supplies isolated prefix inputs. A separate validation mark reader supplies accounting. Strategies receive copied matrices and state. Use trusted Python plugins only. In-process Python cannot prevent deliberately importing arbitrary filesystem or application APIs. The bounded developer interface accepts only the two reference implementations. No vendor point-in-time claim follows from these cutoff checks.

The optional HMM fits a training-only scaler and full-covariance Gaussian model before the conditional window. Expanding HMM mode expands the fitting prefix and preserves a separate conditional window. Without HMM, expanding mode grows the return matrix from the training origin. The filter advances in chronological batches at decision or refit events. Parameters retain native state order with a saved alignment permutation. Outputs include aligned filtered, one-step predicted and two-step executable probabilities. Invalid fits and insufficient history produce logged unavailable decisions. Conditional strategy ESS and fallback selection belong to Phase 5.

## Verification and performance

The isolated backend baseline passed 269 tests. After implementation 288 passed with zero failures or skips and 1,229 warnings. The suite used real application marks through 2021 and a deterministic synthetic extension for legacy date requirements. Nineteen new tests cover arithmetic and drift, timing, cancellation, missing marks, turnover, windows, refits, mutation, replay, invalid allocations, jobs and access guards. Seven independent mathematical references and five frontend tests passed. Strict TypeScript and the production build passed. Chromium was outside this rerun.

A real validation smoke run through 2018-04-04 used quarterly HMM refits and monthly equal-weight targets. Two fits and four fills completed without recorded model warnings. The result passed a JSON round trip. No comparative strategy performance was calculated.

Run `.venv/bin/python -m benchmarks.walkforward` from `backend/`. Measurements below use equal weights without HMM. Time covers replay after loading the reader. Memory is cumulative process peak RSS in execution order, including imports and shared caches. These single-run local measurements are workload observations.

| Validation span | Schedule and window | Universe | Sessions | Fills | Seconds | Peak MiB |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| 2018 | Monthly rolling | Primary | 251 | 12 | 0.572 | 225.3 |
| 2018 | Quarterly expanding | Extended | 251 | 4 | 0.108 | 243.1 |
| 2018–2021 | Monthly rolling | Primary | 1,008 | 48 | 0.811 | 260.2 |
| 2018–2021 | Quarterly expanding | Extended | 1,008 | 16 | 0.344 | 275.2 |

The registered R3 versus E comparison, cost sensitivities, significance tests, selection and controlled final evaluation remain pending. Original vendor vintages and publication times remain unavailable. The historical quarantine was previously visible and cannot support fresh confirmatory inference.
