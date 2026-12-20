# Session handoff

Phase 3 merged through PR #4. Phase 4 is complete locally on `milestone-4-phase-4`, based on `02ceb2d`. Verified source commit `7da3cd5` adds the seven conventional and contextual strategies, typed FastAPI jobs, forecast ledgers, pairing checks and technical replay harness. Documentation follows in a separate commit. No Phase 4 push or merge has occurred.

Start with [implementation](BENCHMARK_IMPLEMENTATION.md), [verification](BENCHMARK_VALIDATION.md) and [results](MILESTONE_4_PHASE_4_REPORT.md). The registry lives in `backend/app/research/benchmarks.py`. See `walkforward.py`, `benchmark_routes.py`, `replay_jobs.py`, `dataset.py`, `backend/tests/test_conventional.py` and `backend/benchmarks/conventional.py`. Local JSON artifacts are ignored under `data/research/results/phase4/`.

314 backend tests, seven independent references, five frontend tests, strict TypeScript, production build and Chromium passed. All six main arms shared 1,007 daily intervals in validation. EB is contextual. Costs are pending, and all reported results are gross.

Next task after Phase 4 review is Milestone 4 Phase 5. Read the frozen benchmark definitions and execution protocol, then define deterministic reference cases for R1 hard-state and R2 filtered-probability moments on matched eligible dates. Preserve the strictly separate training prefix, ESS checks, aligned E fallback and executable probability horizon. Keep R3 versus E frozen. No quarantine performance access or confirmatory claims.
