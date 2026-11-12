# Data Provenance

The initial universe uses liquid US-listed ETFs as imperfect cross-asset proxies. The checked-in sample contains month-end historical adjusted-close observations for 2022–2023 sourced through Yahoo Finance and is clearly labeled as bundled historical data. It enables deterministic offline startup but is too short and low-frequency for robust regime inference.

The local Milestone 2 refresh produced dataset `ds_d899a3c8b3de`: 5,499 trading-date rows from 2005-01-03 through 2026-11-10 across 16 assets. The HMM common-date universe is SPY, IEF, LQD, HYG, and SHY, with 4,929 aligned prices beginning 2007-04-11 because HYG has the latest inception in that subset. Exact per-asset counts and missing observations are stored beside the ignored Parquet cache in `data/processed/prices.metadata.json`; future refreshes generate a new content hash.

The Yahoo provider refresh downloads available adjusted closes and preserves differing inception dates. No missing observation is replaced by a zero return. Processed data are cached locally as Parquet and identified by a content hash. Future provider work must preserve raw payloads, record retrieval timestamps, review redistribution terms, and document corporate-action adjustment changes.

Yahoo Finance is an unofficial public interface and may change, throttle, or revise history. ETF total-return proxies have fees, tracking error, market-hours effects, and inception constraints; they are not identical to the underlying asset class.

