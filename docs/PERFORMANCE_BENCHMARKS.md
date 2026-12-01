# Phase 9 performance benchmarks

The baseline was checked out separately at Phase 8 acceptance commit `c769de2`. The compared runs used the same real adjusted-close cache of 5,499 rows and 16 ETFs, the same interpreter and the same FastAPI TestClient workload. Typical portfolio runs selected two or three assets. Monte Carlo used 5,000 paths over 21 trading sessions unless labeled otherwise. The large workload used 100,000 Gaussian paths, 252 sessions and all 16 ETFs. The tests ran on ARM64 macOS 26.0.1 with eight logical CPUs, Python 3.12.2, NumPy 2.5.4, pandas 2.3.3, SciPy 1.18.1 and FastAPI 0.162.4.

Run from `backend` using `.venv/bin/python -m benchmarks.phase9`. Use `--uncached --repeats 3` for explicitly cleared data and calculation caches, `--large --repeats 3` for the large workload, and `--concurrency --repeats 3` for direct API load. Run `.venv/bin/python -m benchmarks.job_load` for mixed queued work. The baseline script can be copied into the parent checkout and run with that checkout on PYTHONPATH and DATA_DIR pointing at the same cache.

The timings below are milliseconds. The repeat run used five trials, including its first call. Uncached and large runs used three. A fresh process opens the cache before iteration to record dataset size. Its first measurements therefore represent the first invocation of each operation, excluding imports and initial dataset inspection. OS file caches were left intact. P95 is an interpolated local estimate with small samples. Tracemalloc measures tracked peak allocation during one additional repeat and excludes some native allocations. CPU-ms is elapsed process CPU time, summed over threads.

| Workload | Baseline mean / median / p95 | Phase 9 mean / median / p95 | First call before / after | Cleared-cache median | Median improvement | Tracked peak MB before / after | CPU-ms before / after |
| --- | --- | --- | --- | --- | --- | --- | --- |
| load_prices | 3.46 / 3.51 / 3.65 | 0.06 / 0.06 / 0.09 | 3.51 / 0.10 | 4.60 | +98.4% | 2.33 / 0.71 | 4.59 / 0.06 |
| returns | 2.49 / 2.45 / 2.61 | 2.89 / 2.66 / 3.59 | 2.62 / 3.79 | 3.46 | -8.5% | 3.00 / 2.32 | 2.49 / 2.88 |
| covariance | 9.52 / 7.78 / 15.21 | 6.79 / 4.83 / 12.68 | 17.00 / 14.57 | 11.72 | +37.9% | 3.93 / 3.08 | 10.47 / 6.68 |
| correlation | 9.91 / 9.81 / 10.33 | 7.26 / 7.11 / 8.11 | 10.43 / 8.32 | 12.07 | +27.6% | 3.93 / 3.08 | 10.94 / 7.16 |
| pca | 10.28 / 8.22 / 16.55 | 6.49 / 4.82 / 11.57 | 18.59 / 13.21 | 10.47 | +41.4% | 3.93 / 3.08 | 10.09 / 5.75 |
| hmm_fit | 225.56 / 220.45 / 244.26 | 109.37 / 74.65 / 206.41 | 246.02 / 233.49 | 241.18 | +66.1% | 4.59 / 3.81 | 1518.48 / 473.55 |
| regime_probabilities | 101.37 / 101.17 / 103.58 | 67.99 / 61.67 / 92.45 | 99.81 / 100.06 | 103.47 | +39.0% | 2.41 / 2.24 | 693.99 / 326.50 |
| equal_weight | 9.73 / 9.60 / 10.71 | 6.22 / 5.74 / 7.69 | 10.92 / 8.12 | 10.96 | +40.2% | 2.37 / 1.17 | 14.32 / 9.51 |
| minimum_variance | 9.44 / 9.34 / 9.87 | 5.93 / 5.89 / 6.17 | 9.95 / 6.20 | 10.60 | +36.9% | 2.37 / 1.17 | 10.42 / 5.77 |
| mean_variance | 10.78 / 10.68 / 11.11 | 5.82 / 5.74 / 6.06 | 11.19 / 6.11 | 10.54 | +46.3% | 2.37 / 1.17 | 11.76 / 5.69 |
| risk_parity | 13.34 / 13.29 / 13.53 | 9.20 / 9.18 / 9.31 | 13.53 / 9.07 | 14.12 | +31.0% | 2.38 / 1.17 | 14.29 / 9.07 |
| maximum_diversification | 9.66 / 9.47 / 10.26 | 6.38 / 6.40 / 6.59 | 10.38 / 6.51 | 10.80 | +32.4% | 2.37 / 1.17 | 10.65 / 6.22 |
| minimum_cvar | 11.42 / 11.24 / 12.08 | 7.79 / 7.63 / 8.11 | 12.27 / 8.15 | 12.60 | +32.1% | 2.37 / 1.17 | 12.40 / 7.65 |
| efficient_frontier | 11.13 / 11.07 / 11.72 | 7.78 / 7.72 / 8.06 | 11.80 / 8.10 | 12.54 | +30.3% | 2.37 / 1.16 | 12.03 / 7.64 |
| var_es | 10.20 / 10.06 / 10.58 | 7.26 / 6.83 / 8.43 | 10.64 / 8.75 | 11.62 | +32.1% | 2.37 / 1.30 | 11.08 / 6.96 |
| backtest | 130.68 / 130.94 / 131.27 | 125.34 / 125.37 / 125.83 | 129.44 / 125.85 | 130.47 | +4.3% | 2.37 / 1.32 | 131.62 / 125.21 |
| gaussian | 14.00 / 13.81 / 14.53 | 10.09 / 9.83 / 11.09 | 14.46 / 11.37 | 14.67 | +28.8% | 3.22 / 3.05 | 15.04 / 9.80 |
| student_t | 15.92 / 15.87 / 16.57 | 11.60 / 11.59 / 11.81 | 16.72 / 11.84 | 16.38 | +27.0% | 3.22 / 3.05 | 16.76 / 11.45 |
| bootstrap | 12.03 / 11.94 / 12.37 | 8.24 / 8.25 / 8.44 | 12.47 / 8.48 | 12.67 | +30.9% | 3.22 / 3.05 | 12.95 / 8.07 |
| moving_block | 12.11 / 12.15 / 12.36 | 8.30 / 8.30 / 8.41 | 12.40 / 8.43 | 12.94 | +31.7% | 3.22 / 3.05 | 13.05 / 8.13 |
| switching | 127.39 / 127.25 / 128.65 | 81.91 / 82.23 / 82.37 | 125.91 / 81.44 | 126.00 | +35.4% | 3.62 / 3.45 | 902.84 / 82.04 |
| historical_stress | 10.58 / 10.57 / 11.38 | 6.69 / 6.45 / 7.73 | 11.57 / 8.02 | 12.07 | +39.0% | 2.47 / 2.40 | 11.72 / 6.51 |
| factor_stress | 7.38 / 6.91 / 8.88 | 3.50 / 3.21 / 4.38 | 9.37 / 4.64 | 8.32 | +53.6% | 2.37 / 1.50 | 8.23 / 3.20 |
| reverse_stress | 5.40 / 5.37 / 5.73 | 1.76 / 1.74 / 1.84 | 5.79 / 1.85 | 6.35 | +67.6% | 2.37 / 1.10 | 6.48 / 1.57 |
| stressed_mc | 18.89 / 18.72 / 19.60 | 13.92 / 13.84 / 14.21 | 19.67 / 14.26 | 19.74 | +26.1% | 2.37 / 1.92 | 19.74 / 13.74 |
| gaussian_100k_252_16 | 2924.73 / 2896.18 / 2990.95 | 2914.64 / 2848.26 / 3059.26 | 3001.48 / 2812.94 | — | +1.7% | 39.30 / 39.14 | 2921.98 / 2841.75 |

Whole-process peak RSS was 281.5 → 279.1 MB for the representative suite and 344.1 → 333.5 MB for the large case. Faster warm reads and HMM reuse dominate the gains. Cold calls include key creation and validation. Standalone return hashing can cost more than recomputing returns on this dataset. Small differences in the heavy Monte Carlo timing are sensitive to run order and local load.

## Concurrency

Direct load used three bursts per concurrency level per endpoint. Latency includes backpressure responses. Errors in this table are rejected requests and do not indicate silent failures in the numerical model. The queue run used one mixed burst per cache state. Queue and health latencies are server-local TestClient measurements.

| Users | Direct endpoint | Requests | Rejected | Median / p95 ms | Last burst attempts/s |
| --- | --- | --- | --- | --- | --- |
| 1 | var_es | 3 | 0 | 7.95 / 13.62 | 144.5 |
| 1 | minimum_variance | 3 | 0 | 6.93 / 8.35 | 156.9 |
| 1 | gaussian | 3 | 0 | 10.42 / 11.77 | 95.7 |
| 1 | mixed | 3 | 0 | 7.47 / 7.59 | 139.8 |
| 5 | var_es | 15 | 3 | 30.18 / 31.08 | 160.2 |
| 5 | minimum_variance | 15 | 3 | 27.30 / 57.30 | 86.6 |
| 5 | gaussian | 15 | 9 | 4.49 / 18.56 | 265.9 |
| 5 | mixed | 15 | 3 | 25.28 / 31.99 | 172.5 |
| 10 | var_es | 30 | 18 | 5.32 / 31.80 | 307.4 |
| 10 | minimum_variance | 30 | 18 | 4.56 / 28.29 | 345.3 |
| 10 | gaussian | 30 | 24 | 4.76 / 19.31 | 494.0 |
| 10 | mixed | 30 | 18 | 5.00 / 32.59 | 293.6 |

| Mixed job burst | Completed | Errors | Median / p95 end-to-end ms | Queue p95 ms | Health p95 ms | Jobs/s | Hit / miss / shared |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1-cold | 1 | 0 | 108.53 / 108.53 | 0.04 | 23.51 | 9.0 | 0 / 1 / 0 |
| 1-warm | 1 | 0 | 9.91 / 9.91 | 0.02 | 1.73 | 82.8 | 1 / 0 / 0 |
| 5-cold | 5 | 0 | 62.24 / 74.84 | 50.93 | 9.21 | 61.9 | 2 / 3 / 0 |
| 5-warm | 5 | 0 | 15.05 / 15.24 | 3.70 | 3.70 | 310.2 | 5 / 0 / 0 |
| 10-cold | 10 | 0 | 116.18 / 117.16 | 75.83 | 17.18 | 83.2 | 6 / 3 / 1 |
| 10-warm | 10 | 0 | 22.92 / 23.64 | 6.31 | 6.10 | 374.7 | 10 / 0 / 0 |

Mixed queued-load process peak RSS was 260.6 MB. Direct excess concurrency received HTTP 503. These short, in-process bursts are regression measurements and do not establish deployment capacity.

## Numerical agreement

The regular Gaussian, Student-t, independent and moving-block bootstrap, stressed simulation and large Gaussian workload retained identical result digests after removing volatile timing and dataset metadata. The same applies to the six optimization methods, frontier, risk, backtest, covariance, correlation, PCA and the checked deterministic stresses. Regime probability and switching results differed at floating-point roundoff scale under separate process runs. The original seed, chunk ordering and numerical models remain intact. Phase 8 reference tests and held-out cutoff regressions passed.

## Phase 10 repeat run

A three-repetition rerun using the same 5,499-row, 16-ETF cache completed all 25 benchmark workloads without an error. Representative medians were 0.060 ms for repeated price load, 87.719 ms for HMM fitting through its API, 10.449 ms for the 5,000-path Gaussian API, and 124.780 ms for VaR backtesting. This rerun verifies the representative engineering behavior on the local machine. The large and mixed-load comparison above is the Phase 9 measurement.
