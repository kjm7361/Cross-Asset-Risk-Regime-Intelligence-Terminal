# Stability diagnostics

**VALIDATION-ONLY · EXPLORATORY MODEL DEVELOPMENT · SUBJECT TO MODEL-SELECTION BIAS · NOT CONFIRMATORY EVIDENCE**

For symmetric daily forecasts record eigenvalue extremes. Flag an eigenvalue below −max(1e−15, 1e−10 times spectral radius) as a PSD violation. Within the tolerance of zero, flag singularity and leave ill-defined condition numbers unavailable. Effective rank exponentiates entropy of normalized positive eigenvalues. Movement is Frobenius distance from the preceding available estimate, also divided by its norm. Model-implied durations use 1/(1−Pkk), returning null at an absorbing state. Near-absorbing durations can be extremely large.

| Mean over observed decisions | E | R3 | R4 |
|---|---:|---:|---:|
| Minimum eigenvalue | 6.80e−6 | 2.12e−7 | 3.18e−7 |
| Maximum eigenvalue | 9.84e−4 | 1.19e−3 | 1.05e−3 |
| Condition number | 196.9 | 8864.1 | 4359.5 |
| Effective rank | 3.65 | 3.59 | 4.44 |
| Target absolute movement | .06686 | .15244 | .11713 |
| Effective holdings | 4.05 | 3.95 | 4.03 |
| Asset-space loss | .073452 | .108152 | .093078 |
| Common E projected squared error | 1.3071e−10 | 1.3224e−10 | 1.2540e−10 |

Effective holdings are the reciprocal of target squared-weight concentration. Movement excludes opening. Absolute change in percentage variance contributions uses each construction covariance. The 30% cap bound at every E, R3 and R4 decision. Both E and R3 allocated 30% each to IEF and SHY on average. Mean SPY exposure was 3.65% versus 4.63%, and LQD was 21.13% versus 21.77%. Full-matrix loss differed more proportionally than projected error. The small positive realized Sharpe gap is compatible with poorer covariance forecasts because constrained allocations, realized returns, turnover and weighting of risk directions differ. These associations do not identify cause.

For the supported R3 construction mixtures the average trace contributions were 0.00148382 within and 0.000001611 between. The between term is small but mandatory. R4 preserves both traces while reducing off-diagonal covariances. It reduced average condition number and turnover without increasing observed net Sharpe. Daily pP² scoring remains separate.

R3 minus E cumulative return gaps at 0, 5, 10, 25 and 50 bps were 1.1441, 1.0240, 0.9044, 0.5480 and −0.0374 percentage points. R3 had 0.472% compounded drag versus 0.273% for E at 10 bps. Among twelve strategies, 0, 4, 4, 6 and 10 Sharpe rank positions changed versus gross. No extrapolation or preferred-cost selection was performed.
