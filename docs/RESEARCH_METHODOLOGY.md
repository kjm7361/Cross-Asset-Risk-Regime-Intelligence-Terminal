# Research Methodology

Primary question: do regime-conditioned covariance estimates and allocations improve out-of-sample risk-adjusted performance over conventional cross-asset allocation?

The planned evaluation uses chronological training, validation, and locked test partitions with expanding or walk-forward refits. Transformations and model parameters are fit only on information available at each decision date. Comparisons will hold rebalance timing, transaction costs, constraints, and asset availability constant. Metrics include covariance forecast error, realized volatility, turnover, Sharpe ratio, drawdown, and Expected Shortfall. Confidence intervals will use block bootstrap methods that preserve local serial dependence.

Hypotheses are preregistered as questions, not findings. Ablations will compare static, rolling, regime-conditioned, shrinkage, and regime-aware optimization variants. Modifying observations after an evaluation date must leave earlier signals unchanged; automated leakage tests will enforce this invariant.

