import numpy as np
import pandas as pd


def benchmark_metrics(assets: pd.DataFrame, portfolio: pd.Series, benchmark: pd.Series,
                      annualization: int, annual_risk_free: float) -> dict:
    aligned = pd.concat([portfolio.rename("portfolio"), benchmark.rename("benchmark")], axis=1).dropna()
    if len(aligned) < 2:
        raise ValueError("insufficient aligned benchmark observations")
    p, b = aligned.portfolio, aligned.benchmark
    active = p - b
    active_sd = float(active.std(ddof=1)) if active.nunique() > 1 else 0.
    tracking = active_sd * np.sqrt(annualization)
    result = {"observations": len(aligned), "start": aligned.index[0], "end": aligned.index[-1],
              "tracking_error": tracking,
              "information_ratio": float(active.mean() * annualization / tracking) if tracking else None,
              "beta": None, "alpha": None, "benchmark_correlation": None, "systematic_variance": None,
              "residual_variance": None, "asset_beta": dict.fromkeys(assets.columns),
              "warnings": []}
    variance = float(b.var(ddof=1)) if b.nunique() > 1 else 0.
    if not variance:
        result["warnings"].append("Benchmark variance is zero; regression quantities are undefined.")
        return result
    beta = float(p.cov(b) / variance)
    rate = np.expm1(np.log1p(annual_risk_free) / annualization)
    def asset_beta(asset):
        paired = pd.concat([assets[asset].rename("asset"), b], axis=1).dropna()
        if len(paired) < 2 or paired.benchmark.nunique() < 2:
            return None
        return float(paired.asset.cov(paired.benchmark) / paired.benchmark.var(ddof=1))

    result.update(beta=beta, alpha=float(((p - rate).mean() - beta * (b - rate).mean()) * annualization),
                  benchmark_correlation=float(p.corr(b)) if p.nunique() > 1 else None,
                  systematic_variance=beta**2 * variance * annualization,
                  residual_variance=float((p - beta*b).var(ddof=1) * annualization),
                  asset_beta={asset: asset_beta(asset) for asset in assets})
    return result
