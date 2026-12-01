# Research hypotheses

Asset returns and covariance can change over time. A regime-conditioned model might adapt more quickly than a conventional covariance estimate, but it also estimates additional parameters from smaller effective samples. Any apparent advantage can disappear with realistic trading delays, transaction costs, or a simpler adaptive benchmark. Negative or inconclusive results are valid.

**Central question:** Do regime-conditioned covariance estimation and portfolio allocation methods improve out-of-sample risk-adjusted performance and risk forecasting compared with conventional allocation methods across asset classes?

Define every paired difference so that a positive value favors the regime-aware strategy. Below, “expected” refers to the target schedule and eligible universe, with model choices frozen after validation. For each registered comparison, H0 is a nonpositive difference and H1 is a positive difference.

| ID | Classification | Prespecified contrast and outcome |
| --- | --- | --- |
| H1 | Sole primary confirmatory outcome | R3 minus E difference in annualized **net Sharpe**, with 10 bps per unit of half-L1 turnover on the primary universe. |
| H2 | Secondary | E loss minus R3 loss for the first executable daily covariance forecast, averaged across paired rebalance opportunities. Use normalized squared Frobenius loss. |
| H3 | Secondary | E baseline tail forecast pinball loss minus conditional-mixture pinball loss at 95%, evaluated on the **same E portfolio weights and losses**. Coverage and joint VaR/ES diagnostics supplement the comparison. |
| H4 | Secondary | R3 minus E difference in net Sharpe at the prespecified adverse cost of 25 bps per unit of half-L1 turnover. H1 answers the primary cost case, and H4 tests sensitivity to a higher cost. |
| H5 | Secondary | R1 loss minus R2 loss for covariance forecasting, with the same specified target state, timing, shrinkage configuration, sample policy and estimator choices except for the observation weights. Turnover and allocation stability comparisons are exploratory. |

Supporting questions address covariance accuracy, out-of-sample net Sharpe, drawdowns in high-volatility conditions, tail calibration, costs, hard versus weighted estimates, state count and lookback sensitivity, and whether added complexity earns a benefit beyond conventional adaptive models. Prespecify high volatility as trailing measured market volatility above the training 80th percentile. Report complete-sample drawdowns and flagged-window loss or drawdown summaries separately. HMM labels do not define this comparison. Exact scoring, evidence thresholds, and multiple-testing rules are in the [statistical plan](STATISTICAL_EVALUATION_PLAN.md).
