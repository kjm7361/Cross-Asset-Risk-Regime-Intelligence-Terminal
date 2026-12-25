# Paired circular bootstrap

Follow the [registered plan](STATISTICAL_EVALUATION_PLAN.md). The left leg minus the right leg favors the regime method when positive. H1 and H4 recompute two separate annualized Sharpe ratios. H2, H3 and H5 subtract paired mean losses. Calendar rows retain exclusions. Require 756 valid daily pairs or 36 valid forecast opportunities and 95% coverage.

NumPy default_rng with seed 20260401 draws uniform block starts. Add contiguous offsets modulo calendar length, concatenate and truncate to the original length. Both legs and their masks share all indices. Apply masks after sampling. No model refits occur. Use batches of 128 for 9,999 replicates, 21 daily sessions (10 and 42 sensitivities) or 3 monthly opportunities (2 and 6 sensitivities). Undefined statistics count against the 95% valid draw requirement. Failed screens yield INCONCLUSIVE.

For observed d and valid replicates b, the one-sided p-value is (1 + count[b − d ≥ d]) / (1 + count[b]). Report sample SD, mean and mean minus d. Basic limits subtract linearly interpolated replicate quantiles from 2d, using .95 for the lower bound and .975 and .025 for the interval. The artifact includes histogram edges and counts.

H1 alone uses α=.05. Holm orders H2–H5, multiplies by 4, 3, 2, 1, takes running maxima capped at one and restores labels. Missing tests occupy a slot at one but retain unavailable outputs. Sensitivities do not enter Holm. Local dependence must be sufficiently stable. Structural breaks and only 48 monthly opportunities limit precision. The procedure conditions on realized strategy paths and does not correct for model selection.
