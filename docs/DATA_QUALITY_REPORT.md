# Research data quality report

The pinned daily source has 85,946 observed price cells. Its 2,038 missing cells all precede the respective first cached quotes. Every XNYS session on the frozen interval has all 16 adjusted closes. No observations were imputed, removed as outliers, or revised during preparation.

| Severity | Validation and handling |
| --- | --- |
| Critical | Reject duplicate or out-of-order dates, unexpected sessions, finite nonpositive or infinite prices, prices before fund inception, invalid acquisition columns or metadata, and negative reported volume. A digest mismatch stops preparation or reading. |
| Warning | Record missing expected sessions and post-inception gaps. Report pre-quarantine absolute daily moves above 50% without removing them. Missing marks break the adjacent-return chain for two sessions. |
| Informational | Count cells before the first observed quote and record coverage separately from launch date. Count quarantined valid adjacent pairs using price availability only. |

No publication-time or original-vintage ETF dataset was available. Adjusted closes are distributions-adjusted fund return proxies, with possible retrospective vendor revisions. Corporate-action examples in pytest use raw and adjusted prices whose implied returns can be checked by hand. The new vendor retrieval includes action fields for traceability. Raw observations and the frozen snapshot are held locally and excluded from Git.
