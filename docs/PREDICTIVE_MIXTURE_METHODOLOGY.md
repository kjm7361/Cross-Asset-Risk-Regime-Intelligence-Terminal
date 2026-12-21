# Predictive daily moments and executable forecasts

## Chronology

The training prefix ends strictly before the conditional moment window. Fit the scaler and Gaussian HMM on that prefix, calculate its final posterior and advance the forward recursion under frozen parameters. Between refits the runner processes newly available emissions in order. Aligned state ranks permute both axes of the transition matrix. Smoothing plays no role in these callbacks.

For a signal after close t, the nominal fill is t+1. Previous holdings earn that interval. The first new holding return ends at t+2. Compute a = pₜP². For m scheduled intervals between nominal fills, use π = (pₜP² + … + pₜPᵐ⁺¹)/m. The runner obtains m from the exchange calendar alone. A missing close delays the original target without revising the forecast. A pending order expires at the next signal. A terminal decision is recorded but never filled. Keep scheduled and actual dates for later forecast scoring.

## Conditional estimates

For complete return vectors xⱼ, normalize historical state probabilities into qⱼₖ by dividing by their sum across dates. Hard assignment uses zero-one indicators. Kish support is 1/Σⱼqⱼₖ². It measures weight concentration and does not establish independence. The weighted mean is μₖ = Σⱼqⱼₖxⱼ. Center complete vectors around μₖ and divide the weighted outer-product sum by 1−Σⱼqⱼₖ². Hard assignment recovers the sample denominator n−1. Every state carrying positive forecast mass must satisfy the default 30 effective observations. A deficient state triggers explicit fallback.

For any forecast weights b, let μ = Σₖbₖμₖ. The daily covariance is

Σ(b) = ΣₖbₖΣₖ + Σₖbₖ(μₖ−μ)(μₖ−μ)ᵀ.

R3 allocates with Σ(π) and preserves Σ(a) separately. R4 regularizes each Σₖ before combining terms. The daily mixture describes a randomly selected scheduled interval. Compounded holding-period returns would require the joint path distribution.

## Daily optimization

Minimum-variance arms minimize wᵀΣw. R5 minimizes Σᵢ[wᵢ(Σw)ᵢ/(wᵀΣw)−1/N]². R6 uses sⱼ = Σₖπₖqⱼₖ for the whole dated vector. It minimizes z + 20Σⱼsⱼuⱼ subject to uⱼ ≥ −wᵀxⱼ−z and uⱼ ≥ 0, with the same portfolio constraints. The recorded empirical threshold can be nonunique for discrete losses. A mixture of state tail statistics would generally yield a different result.
