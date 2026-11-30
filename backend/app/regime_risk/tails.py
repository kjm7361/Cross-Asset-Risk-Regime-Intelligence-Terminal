import numpy as np
from scipy.stats import norm


def mixture_tail(means, sigmas, weights, confidence):
    """Normal-mixture loss quantile and integrated ES, including zero-variance atoms."""
    varying = sigmas > 0
    def cdf(value):
        mass = np.where(means <= value, 1., 0.)
        mass[varying] = norm.cdf((value-means[varying])/sigmas[varying])
        return float(weights@mass)
    spread = max(float(sigmas.max()), 1e-8)
    low, high = float(means.min()-12*spread), float(means.max()+12*spread)
    for _ in range(100):
        mid = (low+high)/2
        if high-low <= 1e-13*max(1.,abs(mid)):
            break
        if cdf(mid) < confidence:
            low = mid
        else:
            high = mid
    var = high
    z = (var-means[varying])/sigmas[varying]
    excess = np.maximum(means-var, 0)
    excess[varying] = sigmas[varying]*norm.pdf(z)+(means[varying]-var)*norm.sf(z)
    return var, float(var+(weights@excess)/(1-confidence))
