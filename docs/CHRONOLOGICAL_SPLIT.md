# Chronological research separation

The frozen snapshot retains Phase 1 split `daily-2007-2017-2021-2026-v1`. XNYS sessions use exchange-calendars 4.13.4. Both endpoints are inclusive.

| Partition | Sessions | Price cells | Adjacent return cells | Complete primary return dates |
| --- | ---: | ---: | ---: | ---: |
| Training · 2007-04-11 to 2017-12-29 | 2,702 | 43,232 | 43,216 | 2,701 |
| Validation · 2018-01-02 to 2021-12-31 | 1,008 | 16,128 | 16,128 | 1,008 |
| Quarantine · 2022-01-03 to 2026-11-10 | 1,219 | 19,504 | 19,504 | 1,219 |
| Total | 4,929 | 78,864 | 78,848 | 4,928 |

Quarantine counts describe structural coverage. Preparation computed no quarantined numerical return series, forecasts or strategy performance. The split begins at the first shared quote of the full feature and asset panel. The first validation return can use the final training close. The primary common-history universe has 11 fixed ETFs. The extended view uses the same frozen session bounds and up to 16 ETFs with cutoff-specific eligibility. Both views share source and storage.

Eligibility requires a quote on the decision session, at least 504 valid adjacent returns in 756 sessions and 98% valid quotes over the trailing availability interval. Preparation rejects quotes before fund inception. Both the individual ETFs and the panel of eligible ETFs must satisfy the history requirements. An incomplete fixed universe yields no eligible primary allocation. The decision contract interprets the date as the exchange session after the close is available. A separate validation outcome contract starts after a verified fill session and ends within validation.

The historical quarantine overlaps earlier application usage. A genuinely unseen confirmatory evaluation requires independently controlled prospective data or another demonstrably unexamined partition under a versioned protocol.
