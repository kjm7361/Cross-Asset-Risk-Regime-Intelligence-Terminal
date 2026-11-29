# Mathematical Models

## Returns and covariance

Arithmetic returns are `r_t = P_t/P_(t-1) - 1`; log returns are `log(P_t/P_(t-1))`. Missing prices are not converted to zero returns. Sample covariance uses aligned observations and `n-1` normalization. Volatility annualization is frequency-aware: 252 for daily, 52 for weekly, and 12 for monthly observations, inferred from the median timestamp interval.

## Portfolio risk

### Observations, weights, and annualization

Let `r_(i,t)=P_(i,t)/P_(i,t-1)-1` denote an asset's simple adjusted-close return. The periodic portfolio return is `r_t=Σ_i w_i r_(i,t)`. Target weights are finite, nonnegative, and sum to one. Allocations within a tolerance of `10^-6` are normalized. Zero-weight assets have no data requirements. Fixed targets imply rebalancing at each observation boundary at zero cost. Custom benchmark weights follow the same conventions.

Native frequency is inferred from the median spacing of the first 21 price timestamps. Available frequencies are daily, weekly and monthly with annualization factors `A` of 252, 52 and 12. Downsampling uses the last recorded row in completed Friday-ending weeks or calendar months. The resampled observation is dated at the bin close. This conservative labeling can delay recognition after an exchange holiday. The source dataset determines the daily calendar. A day absent from the entire source cannot be distinguished from a market closure. Explicit weekly/monthly gaps and incomplete asset returns remain missing. Calculations never forward-fill or replace them with zeros.

The estimation window is measured in scheduled return periods. Aligned complete observations supply descriptive moments, and rolling or compounded horizons require consecutive complete rows. Descriptive wealth and duration use observed returns only, so omissions can understate risk and elapsed time. The API reports usable dates and counts. The constant effective annual risk-free rate `f` becomes the periodic hurdle `q=(1+f)^(1/A)-1`.

### Performance and drawdown

| Metric | Calculation and interpretation |
| --- | --- |
| Periodic and daily volatility | `s=sd(r_t, ddof=1)` measures realized dispersion from at least two returns. Daily volatility is available with daily data. |
| Annualized volatility | Realized volatility is `sqrt(A)s`. Modeled portfolio volatility instead uses the chosen asset covariance, as described below. Square-root annualization summarizes periodic variance under a zero-autocovariance convention. |
| Rolling volatility | Apply `sqrt(A)sd(r_t, ddof=1)` to the trailing complete window at each timestamp. |
| Annualized return | `exp(A mean(log(1+r_t)))−1`, the constant compounded annual growth rate over usable observations. |
| Downside deviation | `sqrt(A mean(min(r_t−q,0)^2))`. The denominator includes every usable period. The hurdle determines which observations count as downside. |
| Sharpe ratio | `sqrt(A) mean(r_t−q)/s`. Measures arithmetic excess return per unit of realized volatility. |
| Sortino ratio | `A mean(r_t−q)/downside_deviation`. Measures arithmetic excess return per unit of downside risk. |
| Maximum drawdown | `D_t=W_t/max_(0≤s≤t)W_s−1`, with `W_0=1` and `W_t=∏(1+r_t)`. The minimum is a signed peak-to-trough return. |
| Rolling maximum drawdown | Recompute maximum drawdown within each complete trailing window, including the wealth immediately before the first return in that window. |
| Drawdown duration | Number of usable periods from the last preceding high-water mark to the first trough of the worst drawdown. A null peak date can denote initial wealth before the first return. |
| Recovery duration | Usable periods from that trough to the first return to peak wealth. Null indicates an unrecovered drawdown. Underwater duration runs from peak to recovery or through the end of the sample. |
| Calmar ratio | Annualized compounded return divided by the absolute maximum drawdown. Both use the selected sample. |

Ratios with zero denominators are undefined and return null. Historical ratios are sample-sensitive, especially with few downside observations or a short drawdown history.

### Benchmark regression

Align the portfolio, its constituents, and the requested benchmark by usable portfolio/benchmark timestamps. At least two aligned observations are needed. Let `p_t` and `b_t` be aligned periodic returns, `a_t=p_t−b_t`, and `q` be the periodic hurdle.

| Metric | Calculation and interpretation |
| --- | --- |
| Portfolio and asset beta | `β=Cov(p,b)/Var(b)` and `β_i=Cov(r_i,b)/Var(b)`. These are historical linear slopes with an intercept. |
| Portfolio alpha | `A[mean(p−q)−β mean(b−q)]`, an arithmetic annualization of the excess-return regression intercept. |
| Tracking error | `sqrt(A)sd(a_t, ddof=1)`, the annualized dispersion of active returns. |
| Information ratio | `A mean(a_t)/tracking_error`. |
| Benchmark correlation | `Cov(p,b)/(sd(p)sd(b))`. |
| Systematic and residual risk | Annualized variance contributions `Aβ² Var(b)` and `A Var(p−βb)`, which add to annualized realized portfolio variance. |

A benchmark is a ticker or a constant-target weight map. Zero benchmark variance leaves regression metrics undefined. Linear exposures can change over time and alpha is relative to the specified benchmark and hurdle.

### VaR and Expected Shortfall

The horizon `h` counts periodic observations. For each complete trailing horizon, form loss `L_(t,h)=1−∏_(j=0)^(h−1)(1+r_(t−j))`. Positive values denote loss and negative values denote gain. Units are decimal portfolio fractions. Monetary estimates multiply the fraction by the positive user-specified notional in the same currency units. Confidence `c` is 90%, 95%, 97.5%, or 99%. Set tail probability `a=1−c`.

| Model | VaR | Expected Shortfall and assumptions |
| --- | --- | --- |
| Historical | Smallest observed loss whose empirical CDF reaches `c`. Uses observed order statistics without interpolation. | `(1/a) ∫_c^1 Q(u) du`, averaging exactly the worst `a` probability mass, including fractional mass at the boundary. Assumes past losses represent the current distribution. |
| Exponentially weighted historical | Same inverse weighted CDF with probability proportional to `2^(−age/half_life)`. Age is in original horizon-end periods. | Same upper-tail integral using weighted probabilities. Assumes recent losses better represent current risk. Short half-lives concentrate probability and reduce effective sample size. |
| Gaussian | `m+sΦ⁻¹(c)`, where `m` and `s` are the sample mean and standard deviation of the compounded horizon losses. | `m+sφ(Φ⁻¹(c))/a`. Models horizon losses directly as normal, with potentially unbounded losses. Fat tails and asymmetry can make estimates unreliable. |
| Cornish–Fisher | `m+s[z+g_1(z²−1)/6+g_2(z³−3z)/24−g_1²(2z³−5z)/36]`. Here `z=Φ⁻¹(c)`, and `g_1`, `g_2` are bias-adjusted sample skewness and Fisher excess kurtosis of losses. | ES is unavailable for this method. The local quantile derivative must be positive. Even a locally increasing expansion can be unstable for extreme moments. |

Historical, weighted and Gaussian models need two complete horizon losses. Cornish–Fisher needs four. Below those minima the API reports null and a warning. It also warns when `a min(1/Σp_i², n/h)<10`, a rough effective-tail diagnostic. Overlapping estimation horizons provide dependent observations. Direct compounded-horizon estimation avoids extrapolating one-period moments by square-root-of-time. A zero-variance Gaussian collapses to a point mass.

### Covariance and contributions

Let `Σ` be annualized asset covariance, obtained by multiplying a periodic estimate by `A`. The risk engine reuses the Milestone 2 estimators on complete rows. Sample covariance divides centered cross-products by `n−1`. Rolling covariance applies that estimator to the most recent full rolling window and requires complete observations throughout. EWMA centers by its weighted mean and uses population normalization with observation weight proportional to `exp[−j n/((n−1) span)]`, where `j` counts rows back from the newest complete observation. Ledoit–Wolf shrinks empirical covariance toward a scaled identity using the fitted shrinkage intensity. Each approach answers a different question about persistence, recency, or estimation noise.

Matrices must be finite and symmetric. Materially negative eigenvalues are rejected. Roundoff-scale negative eigenvalues can be projected to zero, with the adjustment reported. Rank and condition diagnostics identify singular or ill-conditioned inputs. Singular PSD covariance is usable because the decomposition requires no inverse.

- Portfolio volatility `σ=sqrt(wᵀΣw)`; marginal contribution `MRC_i=(Σw)_i/σ`; component contribution `CRC_i=w_i MRC_i`; fractional contribution `PRC_i=CRC_i/σ`.
- The engine checks `Σ_i CRC_i=σ`. Negative contributions indicate hedging or diversification. Asset-class contributions sum the corresponding signed asset contributions.
- Diversification ratio is `Σ_i w_i sqrt(Σ_ii)/σ`. Concentration is `HHI=Σ_i w_i²`, with effective holdings `1/HHI`. Concentration measures allocation, while diversification depends on covariance.
- At zero modeled volatility, components are zero and the marginal, fractional, and diversification ratios are undefined.

### VaR backtesting

For each origin, take only the preceding estimation window, keeping the ending timestamp at the origin. Fit the chosen tail model to that window with weights available at the origin. Output the estimation dates, the ending date of the first forecast return, and the realized horizon end. Realized windows advance by `h` periods and do not overlap. Future price observations and future weight decisions cannot alter an earlier forecast threshold. A forecast with missing realized returns retains its estimate and is excluded from scoring.

A fixed weight vector represents a hypothetical portfolio. Dated decisions are assumed available by their stated close and are applied to subsequent periods. Realized horizons compound the allocations effective at each preceding close. The forecast distribution holds origin weights constant across the horizon, so subsequent reallocations can change realized exposure. The API cannot validate how supplied weights were constructed or reproduce point-in-time vendor history. Transaction costs, slippage, and execution constraints are outside this model.

An exception is `L_realized > VaR`, with exact ties unflagged. The nominal expected exception probability is `a` and the observed frequency is `k/n`. Discrete empirical losses can produce conservative coverage with ties. Let `ℓ(k,n,p)=k log(p)+(n−k)log(1−p)`, using the likelihood limit for zero counts.

- Kupiec coverage uses `LR_uc=2[ℓ(k,n,k/n)−ℓ(k,n,a)]`. Its reference distribution is asymptotic chi-square with one degree of freedom.
- Christoffersen independence uses `LR_ind=2[Σ_i ℓ(n_i1,n_i0+n_i1,p_i)−ℓ(n_01+n_11,Σ_ij n_ij,p_pool)]`, where `p_i=n_i1/(n_i0+n_i1)` and `p_pool` pools both transition rows. Gaps do not create transitions. The reference distribution is chi-square with one degree of freedom.
- Conditional coverage uses `LR_cc=LR_uc+LR_ind`, referenced to chi-square with two degrees of freedom. Missing transitions make independence and conditional coverage unavailable.

These diagnostics require at least 30 scored forecasts. Sparse events, unequal risk after allocation changes, and serial dependence from markets or window reuse can limit asymptotic inference despite nonoverlapping realized windows.

### Sensitivity

Recompute selected volatility, HHI, and historical/Gaussian tail losses under parameter overrides. Report baseline, modified values, and modified minus baseline. A concentration shock replaces `w_i` by `w_i^k/Σ_j w_j^k`, with `k>0`. An asset volatility multiplier scales its centered historical returns about its sample mean for sensitivity tail estimates. For covariance risk the method first estimates `Σ` on original returns, then applies the positive diagonal transformation `DΣD`. The congruence transformation preserves positive semidefiniteness and the fitted shrinkage structure. Shocks that create invalid simple returns are rejected. Covariance estimator changes affect modeled volatility. Tail models use the realized or shocked portfolio return series directly.

## Portfolio optimization

Let `w` be the selected asset weights, `Σ` the annualized covariance from the risk engine, and `μ` the vector of expected arithmetic annual returns. Historical means multiply the sample average by the annualization factor. The zero model sets every expectation to zero. The custom model requires an annual return for each selected asset. Realized benchmark comparisons use aligned compounded returns and realized annualized volatility.

| Method | Objective |
| --- | --- |
| Equal weight | Set each weight to `1/n` and verify feasibility. |
| Minimum variance | Minimize `wᵀΣw`. |
| Mean–variance | Minimize `λwᵀΣw/2 − μᵀw` for positive risk aversion `λ`. |
| Risk parity | Minimize the sum of squared deviations of `w_i(Σw)_i/(wᵀΣw)` from `1/n`. The constrained problem can have local optima. A deterministic multistart and the largest risk-budget deviation are reported. |
| Maximum diversification | Minimize `wᵀΣw/(wᵀs)²`, with `s_i=√Σ_ii`. The reported objective is the negative diversification ratio. The ratio requires positive portfolio volatility. |
| Minimum CVaR | Minimize `q + Σ_t u_t/[T(1−c)]` subject to `u_t ≥ max(0, −wᵀr_t − q)`. Here `q` is free, `c` is confidence, and `T` counts complete one-period return scenarios. The fitted loss is the historical Expected Shortfall defined above. |

Every allocation is long-only and fully invested. Default per-asset bounds can be overridden by ticker. Asset-class bounds apply to sums of selected weights in the class. Turnover is half the sum of absolute weight changes over the union of selected assets and prior holdings. Holdings outside the selection are liquidated for the turnover calculation. The linear programs introduce auxiliary variables for the absolute changes.

The optimizer verifies feasibility using HiGHS. The same solver handles historical CVaR as a sparse linear program. SLSQP with analytical gradients solves variance-based and risk-budget objectives. The final allocation is checked against the original constraints within `10^-7`. Solver failures and infeasible portfolios return an explicit error. Numerical convergence establishes a feasible candidate for risk parity and provides no global optimality certificate.

The efficient frontier solves minimum variance subject to a sequence of expected-return floors from the global minimum-variance allocation to the highest feasible expected return. When there is only one efficient expected-return level it reports one point. The selected allocation can lie below the frontier. The frontier and optimized estimates are in-sample and sensitive to model and data choices. The Phase 3 handoff independently recomputes risk for the returned weights. Its complete-case sample can differ when zero-weight tickers have missing history. Ledoit–Wolf can also produce a different volatility because the shrinkage target depends on the fitted asset universe.

## Monte Carlo simulation

### Calibration and asset returns

The simulation uses chronological adjusted-close simple returns `r_t=P_t/P_(t−1)−1` on a daily trading calendar. An optional `as_of` cutoff slices prices before building returns, estimating parameters, solving portfolio weights, or computing the dataset identifier. At least 20 complete daily observations are required. The requested trailing window counts dated rows before complete-case exclusion. Missing asset quotes produce missing returns and invalidate any moving block that spans the gap. A date absent from the source calendar cannot be distinguished from a market closure.

Manual portfolios and the Phase 1 optimizer share the same configuration for period, drift, and covariance. The common calibration universe can retain zero-weight tickers so shrinkage and aligned observations agree between optimization, Phase 3 risk, and simulation. Phase 3 calls without an explicit calibration universe retain their positive-weight behavior. Historical drift is the mean daily simple return. Zero drift sets the mean to zero. Custom arithmetic annual expectations divide by 252.

| Model | Conditional daily return vector |
| --- | --- |
| Gaussian | `r = μ + Lz`, with `z ~ N(0,I)` and `LLᵀ = Σ`. The joint draw preserves fitted linear covariance. Draws are independent through time. |
| Student-t | `r = μ + Lz √((ν−2)/Q)`, where `Q ~ χ²_ν` independently of `z`. One shared scale per vector creates joint tail dependence and `E[(ν−2)/Q]=1` ensures covariance `Σ` for `ν>2`. Degrees of freedom at or below four imply an infinite daily fourth moment. Draws are independent through time. |
| Independent historical bootstrap | Draw complete historical return rows uniformly with replacement. Each row keeps the observed cross-asset vector. The daily draws are independent. |
| Moving-block historical bootstrap | Draw starting indices uniformly among overlapping, consecutive complete blocks of length `b`. Concatenate independent blocks and trim the final block to the horizon. Within-block temporal and cross-sectional dependence survive. Dependence across block boundaries is lost. Edge observations have unequal marginal selection probabilities. [Künsch (1989)](https://doi.org/10.1214/aos/1176347265) |

The covariance factor uses `Σ=U diag(λ) Uᵀ` and `L=U diag(√max(0,λ))`. Phase 3 validates covariance before factorization and records any roundoff-scale PSD adjustment. A singular covariance produces legitimate degenerate draws. Bootstrap samples actual vectors, so custom or zero drift is rejected and the configured covariance estimator does not alter bootstrap draws. When weights are optimized, the chosen covariance estimator can still influence the allocation.

### Wealth, losses, and uncertainty

Starting wealth `W_0` equals notional. For buy-and-hold, `W_t=W_0 Σ_i w_i ∏_(j=1)^t(1+r_(i,j))`. For periodic rebalancing, the same weighted asset growth formula applies within each holding segment. At a rebalance boundary it uses segment-ending wealth as new starting wealth and resets the weights. Daily rebalancing is the special case `W_t=W_(t−1)(1+wᵀr_t)`. All paths use the full precision of the submitted allocation and omit fees and slippage. Simple-return draws at or below −100%, nonfinite returns, and nonpositive or overflowing wealth cause an explicit model error. The simulator never clamps or resamples an invalid draw.

Terminal return is `R=W_H/W_0−1`, and terminal loss is `L_H=−R`. Positive VaR and ES denote losses. VaR uses the inverse empirical CDF on all terminal losses. ES averages exactly the worst `1−c` probability mass, allowing partial mass at the boundary. Multiplying the loss fractions by notional gives monetary risk. The loss probabilities use strict exceedance `P(L_H>0)` and `P(L_H>threshold)`. Maximum drawdown is the largest `1−W_t/max_(0≤u≤t)W_u` within each path. Reported descriptive percentiles use linear interpolation. The one-period Gaussian VaR benchmark is the Phase 3 analytical `−wᵀμ + Φ⁻¹(c)√(wᵀΣw)`. [Rockafellar and Uryasev, upper-tail risk formulation](https://sites.math.washington.edu/~rtr/papers/rtr179-CVaR1.pdf)

Monte Carlo sampling intervals condition on the dataset, weights and fitted parameters. The mean uses a normal interval based on `s/√N`. Probabilities use Wilson intervals. Median and VaR use binomial rank intervals. ES uses an asymptotic normal interval with plug-in standard error `sd(max(L−VaR,0)/(1−c))/√N`. That approximation is fragile at discrete quantile boundaries and in sparse tails. Convergence uses nested prefixes of a single seeded run. Their estimates are dependent, and a narrower sampling interval leaves calibration, market regime, distribution choice, and data uncertainty unresolved.

Terminal analytics and drawdowns use every simulated path. The daily fan uses all paths up to 8,192 and a uniform seeded subset above that count. Only eight randomly selected paths accompany the fan. Separate seeded streams control return innovations, Student-t scale, and display sampling. Identical inputs and software produce reproducible numerical outputs apart from timing. Limits cap the horizon at 252 trading days, runs at 100,000 paths, assets at 40, and each model at 500 million asset-day draws. Intermediate asset output is processed in batches. These outputs describe simulated scenarios under chosen assumptions.

## Regime baseline

The baseline compares rolling annualized equal-weight market volatility with its expanding historical median, then separates positive and negative contemporaneous market returns. It is deterministic, interpretable, and intentionally weaker than the proposed latent-state models. It must not be read as causal or predictive.

## Gaussian latent-state model

For a Gaussian HMM, `z_t` follows a first-order Markov chain and `x_t | z_t=k ~ N(mu_k, Sigma_k)`. Candidate state counts 2–5 use full covariance matrices and are compared with AIC, BIC, and chronological validation likelihood. The selected model maximizes validation log likelihood per observation. Training-only standardization prevents validation leakage. Trading simulations may use only filtered `P(z_t|x_1:t)` or one-step predicted probabilities after model selection; smoothed `P(z_t|x_1:T)` is hindsight-only.

The macro-aware feature path uses the observed FRED high-yield option-adjusted spread change and 10-year minus 2-year Treasury slope. Missing historical macro values are never synthesized. If no FRED cache exists, the model explicitly reports ETF proxy features instead. The walk-forward endpoint uses expanding training windows and records the final training date for every subsequent probability estimate.

## Covariance and PCA

The API implements sample covariance, exponentially weighted covariance, Ledoit–Wolf shrinkage, and rolling pairwise covariance. Matrices are symmetrized after estimation. PCA is fit to standardized complete-case returns and reports eigenvalues, explained-variance ratios, and loadings. Components are statistical directions; their signs are arbitrary and they are not automatically economic factors.

