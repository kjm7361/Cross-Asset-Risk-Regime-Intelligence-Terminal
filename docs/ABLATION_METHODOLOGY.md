# Component comparisons

**VALIDATION-ONLY · EXPLORATORY MODEL DEVELOPMENT · SUBJECT TO MODEL-SELECTION BIAS · NOT CONFIRMATORY EVIDENCE**

The frozen [protocol](EXPERIMENTAL_PROTOCOL.md) and [statistical plan](STATISTICAL_EVALUATION_PLAN.md) govern this matrix. Each comparison uses 11 ETFs, training ending December 2017, 2018–2021 validation, next valid close execution and 10 bps per unit of cash-inclusive half-L1 turnover unless explicitly varied. Targets earn returns after the fill. Full gross paths remain in the parent experiments.

| Arm | Comparison | Interpretation limits |
|---|---|---|
| A1 | C → D | Frozen last 504 complete training returns versus rolling 252. Both updating and sample length change. |
| A2 | D → R1 | Hard filtering changes conditional sample size, estimation and potential fallback. |
| A3 | R1 → R2 | Same selected rank and observation dates, hard versus forward probability weights. Cross-check the H5 point estimate. |
| A4 | R3 → R4 | For each state replace Σ by .85Σ + .15 diag(Σ). Preserve means. The additional LW-target blend is exploratory. |
| A5 | R2 → R3 | Single conditional state versus transition-based mixture. Allocation uses mean occupation over horizons 2 through m+1. Forecast scoring uses pP². |
| A6 | R3 → penalized R3 | Existing scaled minimum variance plus λ times half-L1 distance to signal-time drift. Use the redundant unit turnover bound to activate the existing absolute-value auxiliaries. Opening and fallback E targets carry no penalty. Actual fees depend on fill-time drift. |
| A7 | Gross → four nonzero rates | Same R3 targets and execution dates. All 13 descriptive cost paths are also retained. Rank changes count positions differing from gross net-Sharpe ordering among the 12 non-contextual strategies. |
| A8 | Two → three, four, five states | Rank by training volatility then mean. Different state counts change fit complexity and support. Do not equate rank labels across state counts. |

Return and allocation differences are alternative minus baseline. Forecast differences are baseline loss minus alternative loss. Use matched calendar masks and 9,999 circular bootstrap draws at each frozen block length. No new test enters the Holm family. The selection score uses raw standardized covariance loss on the common dates, never these exploratory p-values. Models using E fallback may look similar to E by construction.
