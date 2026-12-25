# State support and tail calibration

**VALIDATION-ONLY · EXPLORATORY MODEL DEVELOPMENT · SUBJECT TO MODEL-SELECTION BIAS · NOT CONFIRMATORY EVIDENCE**

Replay each saved default HMM from the training posterior and fitted scaler, advancing only through each signal date. Reconcile each state's Kish ESS = (Σw)² / Σw² against the corrected Phase 7 daily record. Mass is the sum of historical filtered probabilities, occupancy is mass divided by 252. ESS measures concentration of weights and does not establish independence. Normalized filtered entropy is −Σp log(p)/log(K), with a zero term for zero mass. Change is half-L1 distance from the preceding posterior. A transition flag denotes a change of maximum-probability rank. State labels follow within-fit historical volatility rank.

All 42 unavailable forecasts occurred at the end of validation, for outcomes November 2 through December 31, 2021. The first failed signal on October 29 followed a refit and a 0.982 probability change. The higher-volatility state had only 0.1084 units of probability mass in 252 observations and ESS 1.31, while its two-step probability was 1.27%. It remained required. At the last signal ESS was 2.51, still below 30. All failures involved rank zero as the most probable current state. Two occurred at refits, one at a rank change. Average normalized entropy was approximately zero on failures versus 0.056 on supported signals. Mean probability change was 0.023 versus 0.029. This is persistent sparse support following a transition, with little evidence of persistent high uncertainty.

| Signal group | Scheduled | Missing | Gaussian exceptions / scored | Mixture exceptions / scored |
|---|---:|---:|---:|---:|
| Above training volatility threshold | 222 | 1 | 19/221 | 11/221 |
| Other | 785 | 41 | 48/744 | 52/744 |
| Refit | 48 | 2 | 2/46 | 2/46 |
| No refit | 959 | 40 | 65/919 | 61/919 |
| Rank changed | 26 | 1 | 2/25 | 3/25 |
| Rank unchanged | 981 | 41 | 65/940 | 60/940 |
| Lower volatility rank | 446 | 42 | 23/404 | 30/404 |
| Higher volatility rank | 561 | 0 | 44/561 | 33/561 |

Groups overlap. Refit and rank-change groups are low power. Volatility uses the measured 20-session SPY feature at the signal versus the frozen training threshold. Outcome exceptions are diagnostic only. The Gaussian model showed more breaches in high volatility (8.60% versus 6.45%). The mixture showed more outside high volatility (6.99% versus 4.98%). Neither split by itself explains clustered breaches. Unsupported dates are concentrated and missingness may be informative. Both models retain the Phase 7 calibration limitations. Conditional volatility and heavier-tailed innovations are future Milestone 5 questions only.
