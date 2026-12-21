# Accounting verification · 2026-12-21

From backend with the pinned environment and local frozen snapshot, run

```sh
.venv/bin/python -m pytest -q tests/test_costs.py
.venv/bin/python -m pytest -q tests/test_quantitative_audit.py -k reference_fixture
.venv/bin/python -m benchmarks.cost_validation > /private/tmp/phase6-validation.jsonl
```

Use the approved isolated application fixture for legacy regression tests. This run used DATA_DIR=/private/tmp/axiom-recovery.KTHZjd with pre-2022 history and synthetic later legacy observations. Chromium used the separate pre-2022 cache. Neither supplies the research experiment. The frozen manifest and three partition byte hashes matched. Only integrity checks touched quarantine. No downloads or FRED inputs.

The benchmark driver writes one new JSON per path under ignored data/research/results/phase6. Its stdout includes the matrix, paired coverage and resource counters. Fresh UUIDs, times and revision metadata may differ. The baseline field is null if earlier ignored artifacts are absent. All 13 monthly references were present here. Every gross NAV and turnover matched exactly. The zero overlay reproduced all daily gross returns. All 25 paths round-tripped through Result. An independent pass reconstructed turnover from positive weight changes and recomputed the terminal product and P&L identity across 125 cases. Maximum absolute wealth error was 8.88e−16 per initial unit.

Twenty tests cover analytical funding and reallocation, invalid inputs, 100 seeded drift draws, a share-based SPY price jump with ten unchanged assets at three capital scales, fee compounding and monotonicity, missing marks, stale and terminal orders, mutation isolation, duplicate rejection, JSON reconstruction, restricted API inputs and running cancellation. A synthetic month of missing SPY marks invalidated the replacement signal as well as cancelling the stale order. The test verifies zero fills, unchanged cash and sub-threshold coverage.

Baseline 340 passed in 23.04 s with 2,084 warnings. Final 360 passed in 25.98 s with 2,132 warnings, zero failed or skipped. Focused run of 20 accounting cases plus seven independent references passed in 3.79 s with 50 warnings and 17 deselected. Warnings include calendar, pandas, HMM and Starlette deprecations and joblib CPU detection. Arrow hardware queries were restricted during profiling. Five frontend tests passed with one Node module-type warning, zero failed or skipped. Strict TypeScript, isolated Next production build and Chromium dashboard workflow passed.

## Measured performance

One sequential driver run took 50.996 s including baseline reads, fitting, replays, serialization and reconstruction. Process peak RSS from getrusage was 429.16 MiB. The existing HMM cache recorded 490 hits and 98 misses. No separate fee cache is needed. Median wall times from perf_counter over 25 paths were 12.09 ms per five-rate replay, 1.53 ms within settlement construction across those rates, and 15.54 ms to serialize and save the complete result. A separate 10 bps replay of each saved path took 2.84 ms median. Largest result was 5,293,518 bytes. A running job cancelled under a deterministic barrier ended cancelled and result retrieval returned HTTP 409.
