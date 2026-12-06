# Data Provenance

The initial universe uses liquid US-listed ETFs as imperfect cross-asset proxies. The checked-in sample contains month-end historical adjusted-close observations for 2022–2023 sourced through Yahoo Finance and is clearly labeled as bundled historical data. It enables deterministic offline startup but is too short and low-frequency for robust regime inference.

The local Milestone 2 refresh produced dataset `ds_d899a3c8b3de`: 5,499 trading-date rows from 2005-01-03 through 2026-11-10 across 16 assets. The HMM common-date universe is SPY, IEF, LQD, HYG, and SHY, with 4,929 aligned prices beginning 2007-04-11 because HYG has the latest inception in that subset. Exact per-asset counts and missing observations are stored beside the ignored Parquet cache in `data/processed/prices.metadata.json`; future refreshes generate a new content hash.

The Yahoo provider refresh downloads available adjusted closes and preserves differing inception dates. No missing observation is replaced by a zero return. Processed data are cached locally as Parquet and identified by a content hash. Future provider work must preserve raw payloads, record retrieval timestamps, review redistribution terms, and document corporate-action adjustment changes.

Yahoo Finance is an unofficial public interface and may change, throttle, or revise history. ETF total-return proxies have fees, tracking error, market-hours effects, and inception constraints; they are not identical to the underlying asset class.

## FRED macro features

Milestone 2 caches `BAMLH0A0HYM2` (ICE BofA US High Yield Option-Adjusted Spread) and `T10Y2Y` (10-year minus 2-year Treasury spread). The local refresh on 2026-11-13 produced 5,715 calendar rows through 2026-11-12, but the downloaded high-yield series has non-missing values only from 2023-11-14. A model requiring both observed macro features therefore has 749 complete dates. The application does not backfill missing spread history; when the macro cache is absent it explicitly labels the longer-history ETF proxy fallback.


## Release reproducibility

Phase 8 introduced the schema-aware price hash. The 5,499-row cache cited above now reports `ds_9f1fbdd3cb0e` under that scheme. Phase 10 exposes the full SHA-256 of the schema and indexed rows, its scheme name, per-asset coverage and installed numerical package versions through `GET /api/datasets/current`. Risk dashboard exports include this current source provenance alongside request and result metadata. Each calculation can identify a historical prefix with a distinct dataset ID. Full current-cache provenance does not replace the cutoff-specific metadata on an analytical result.

Reproduction requires the original data files, since refreshes may revise previous observations and some conditions depend on the separate FRED dataset. The chronological tests isolate code behavior when future rows change. They cannot identify revisions or availability times for earlier data.

## Milestone 4 research snapshot inputs

The pinned Yahoo daily adjusted-close cache was retrieved 2026-11-12T01:54:32.504867Z. Its logical SHA-256 is `9f1fbdd3cb0ed53e091280f674775702255ca7c89debe5b117867c1001ab9b3f`. The independent 2026-12-03T14:55:36.508013Z retrieval requested 2007-04-11 through 2026-11-10 inclusive with auto-adjust disabled and corporate actions enabled. It returned daily Open, High, Low, Close, Adj Close, Volume, Dividends, Stock Splits and Capital Gains. Raw Parquet SHA-256 is `340faa0e39fd4c3b363465f65fe7f40fd859d38549f4bcf8895cc58061a2bbff`. No retrieval errors were recorded.

The pinned local price Parquet has byte SHA-256 `e8ff3707b9f2fa0008a99e9d1fc4a8b60c84bb79db3565a13a933810cef9485f`. The original Yahoo response payload for that cache is unavailable. The separate audit retrieval has its own provenance and byte hash.

The FRED cache timestamp is 2026-11-13T19:23:28.725239Z and its logical SHA-256 is `614c736c0d038c60aaa5f2609b6de6502fe528a2871f72073f8531144d8959fb`. The bundled demonstration file's retrieval timestamp is unavailable and its logical SHA-256 is `1e0e2737cc325368cd133e46220a87482572ae9a3ee1bd682ed155978ad8e470`.

Adjusted closes proxy fund total returns. USO, DBC and UUP include fund expenses, derivative exposure and potential roll effects. The later retrieval cannot independently establish original publication times, prior vendor adjustments, or exact achievable trading fills. The ETF list was chosen from currently observed funds and is exposed to selection and survivorship bias. Keep local provider files subject to provider redistribution terms.
