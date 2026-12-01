# Statistical evaluation plan

## Portfolio outcomes

All returns below are decimal fractions. Report percentages and basis points only as labeled display units. Let rₜ be the daily simple net portfolio return, including fill costs, and bₜ the aligned comparator. Let M=252, N be the number of valid daily observations, and rf=0 in the primary design. For cumulative wealth and CAGR retain valid observed multi-session changes across price gaps and count elapsed exchange sessions for annualization. Exclude intervals spanning a missing mark from daily moments and record the reconciliation. Show unmatched opportunities and selection/fallback frequencies.

| Metric | Formula and interpretation |
| --- | --- |
| Cumulative net return | Final net wealth divided by initial wealth minus 1. Include opening fill costs. |
| Annual return and CAGR | Arithmetic annual mean M·mean(r) and geometric (terminal wealth/initial wealth)^(M/elapsed sessions)−1. |
| Relative return | Ratio of terminal growth factors R3/E minus 1 on the common evaluation interval. |
| Volatility | √M times sample standard deviation of net daily returns. |
| Maximum drawdown and duration | Minimum Wₜ/maxₛ≤ₜWₛ−1; report peak-to-trough and recovery in sessions, with unrecovered drawdowns censored. |
| Downside deviation and realized tails | √(M·mean(min(r−rf,0)²)); report empirical 95% VaR and exact upper-tail mean loss of −r. |
| Sharpe | √M·mean(r−rf)/sample SD(r−rf). H1 uses the paired difference of two independently recomputed ratios. |
| Sortino and Calmar | M·mean(r−rf)/annual downside deviation and CAGR/absolute maximum drawdown. |
| Information ratio | √M·mean(r−b)/sample SD(r−b). The benchmark is E unless the table specifies a different comparator. |
| Implementation | Average and cumulative one-way T, total cost drag, concentration Σwᵢ², drift-adjusted weight movement, failed trades and constraint violations at fill. |

A zero denominator makes the associated ratio unavailable. No finite substitute is imputed. Winner labeling requires both an estimate and its uncertainty.

## Forecast outcomes

**Covariance.** H2 compares the first executable daily forecast at scheduled rebalances using the same selected assets and covariance dates. Take a common training-only mean μ₀. Let z=r(t+2)−μ₀ be the first executable daily vector and Q=zzᵀ. Score L(Σ,Q)=||Σ−Q||²_F / a, with a the mean training squared Frobenius norm of Q on complete rows. Use daily covariance on both sides. If a is zero, the comparison is unavailable. Record realized common-holdings variance error (wᵀΣw−(wᵀz)²)² as exploratory and freeze w to the E portfolio known at the signal. Missing first executable returns or delayed fills leave the prespecified t+2 forecast unscored. Single realized outer products are noisy rank-one proxies.

**Tail forecasts.** For H3 obtain daily out-of-sample forecasts of the two-step daily return for a common, fixed-at-signal E weight vector, independent of subsequent trades. The realized loss is −wᵀr(t+2). Compare unconditional Gaussian VaR on trailing projected portfolio returns against the complete predictive Gaussian mixture with probabilities p(t)P². Define q as the 95th percentile of positive-signed loss, with larger values worse. Rank the primary tail forecasts by pinball loss (.95−1[L<q])(L−q). Record VaR exceptions L>q and their frequency. State loss observations may be positive or negative. The joint VaR/ES score is exploratory and uses FZ0 in loss orientation, `1[L≥q](L−q)/(.05·e) + q/e + log(e)−1` for ES e>0; require e≥q for both models. Report missing or invalid domains without clipping. Coverage diagnostics use established unconditional/conditional coverage tests on successive nonoverlapping one-day outcome intervals. Model inference must account for serial dependence, and conditional coverage failure to reject is not proof of calibration.

## Paired inference and decision rules

- Require at least 756 paired valid daily observations for a confirmatory daily-return or tail comparison, at least 36 paired scheduled rebalance opportunities for H2/H5, and at least 95% paired session coverage for strategy evaluation. Report expected and realized tail exceptions. Treat diagnostics based on fewer than ten expected or observed exceptions as low-power descriptive evidence.
- For the sole primary contrast, resample calendar-contiguous paired daily outcome rows using the circular moving-block bootstrap, 9,999 replicates, seed 20260401, block length 21 sessions. Keep both strategies together in each draw and recompute both Sharpe ratios. Avoid stitching across ineligible observations without retaining their calendar masks. The null-centered bootstrap distribution is obtained by subtracting the observed statistic from each replicate; the plus-one upper-tail p-value counts centered replicates at least as large as the observed contrast. Report a one-sided 95% basic lower confidence bound and a two-sided 95% basic interval. Treat a comparison as inconclusive if fewer than 95% of replicates yield valid statistics.
- Use block lengths 10 and 42 as fixed sensitivity checks. For H2/H5, preserve the paired dated opportunities and resample contiguous groups of three rebalance opportunities, with sensitivity blocks of two and six. Resampling preserves local dependence but assumes sufficiently stable dependence within the evaluation sample. Disclose structural breaks, small effective sample sizes and unstable intervals.
- Use one-sided α=.05 for H1 and Holm adjustment within the four H2–H5 secondary comparisons. Report all tested arms and unadjusted values as well. Sensitivities and ablations are exploratory. Do not replace the primary candidate after seeing results.
- Treat an estimated net Sharpe improvement of 0.10 as the minimum practically interesting effect, in addition to positive statistical evidence. Report the interval relative to 0.10, net return differences, costs and the adverse-cost case. Distinguish an inconclusive result from evidence of no material benefit. Locked outcomes cannot repair validation instability.
