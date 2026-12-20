# Session handoff

Milestone 4 Phase 3 followed the Phase 2 recovery and shared-history acceptance fix. Branch `milestone-4-phase-3` includes both the GitHub merge and local acceptance commit. The integrated base is `de271c9518a8a47de145c0291cd5587c68db826e`. The recovery documents and Phase 3 modifications remain uncommitted.

The validation-only runner lives in `backend/app/research/walkforward.py`. The Phase 2 reader gained validation marks in `dataset.py`. Local bounded jobs use `replay_jobs.py`. See `backend/tests/test_walkforward.py`, `backend/benchmarks/walkforward.py`, the [implementation report](MILESTONE_4_PHASE_3_REPORT.md), and [status](PROJECT_STATUS.md). The checklist, research plan, context and handoff reflect the new phase.

Verification passed 288 backend tests including 19 new cases, seven independent mathematical references, five frontend tests, strict TypeScript and the production build. Full-suite legacy dates used synthetic prices after 2021. Real validation benchmarks covered both universes and schedules. The quarantine was checked only by file digest.

Next, read [benchmark definitions](BENCHMARK_STRATEGIES.md) and [execution protocol](EXPERIMENTAL_PROTOCOL.md). Begin Phase 4 with conventional strategy contracts and independent tests for A, B and the training-frozen C target. Follow with D, E, F and the separate EB diagnostic. Preserve the 30% cap for the main comparisons and treat EB separately. Phase 5 owns conditional strategy support and Phase 6 owns nonzero costs. Keep confirmation pending until an independently controlled unseen or prospective sample exists.
