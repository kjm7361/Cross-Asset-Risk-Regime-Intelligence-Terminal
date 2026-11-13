# Mathematical Models

## Returns and covariance

Arithmetic returns are `r_t = P_t/P_(t-1) - 1`; log returns are `log(P_t/P_(t-1))`. Missing prices are not converted to zero returns. Sample covariance uses aligned observations and `n-1` normalization. Volatility annualization is frequency-aware: 252 for daily, 52 for weekly, and 12 for monthly observations, inferred from the median timestamp interval.

## Risk

Historical VaR at confidence `c` is the positive loss `-Q_(1-c)(r)`. Expected Shortfall is the negative mean return in the empirical tail at or below that quantile. Maximum drawdown is the minimum of `W_t/max_(s<=t) W_s - 1`, where `W` is compounded wealth.

## Regime baseline

The baseline compares rolling annualized equal-weight market volatility with its expanding historical median, then separates positive and negative contemporaneous market returns. It is deterministic, interpretable, and intentionally weaker than the proposed latent-state models. It must not be read as causal or predictive.

## Gaussian latent-state model

For a Gaussian HMM, `z_t` follows a first-order Markov chain and `x_t | z_t=k ~ N(mu_k, Sigma_k)`. Candidate state counts 2–5 use full covariance matrices and are compared with AIC, BIC, and chronological validation likelihood. The selected model maximizes validation log likelihood per observation. Training-only standardization prevents validation leakage. Trading simulations may use only filtered `P(z_t|x_1:t)` or one-step predicted probabilities after model selection; smoothed `P(z_t|x_1:T)` is hindsight-only.

The macro-aware feature path uses the observed FRED high-yield option-adjusted spread change and 10-year minus 2-year Treasury slope. Missing historical macro values are never synthesized. If no FRED cache exists, the model explicitly reports ETF proxy features instead. The walk-forward endpoint uses expanding training windows and records the final training date for every subsequent probability estimate.

## Covariance and PCA

The API implements sample covariance, exponentially weighted covariance, Ledoit–Wolf shrinkage, and rolling pairwise covariance. Matrices are symmetrized after estimation. PCA is fit to standardized complete-case returns and reports eigenvalues, explained-variance ratios, and loadings. Components are statistical directions; their signs are arbitrary and they are not automatically economic factors.

