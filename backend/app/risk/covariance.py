import numpy as np
import pandas as pd
from ..data_engine import UNIVERSE
from ..dependencies import covariance_matrix

METHODS = ("sample", "rolling", "ewma", "ledoit_wolf")


def estimate_covariance(returns: pd.DataFrame, method: str, rolling_window: int, span: int):
    selected = returns.tail(rolling_window) if method == "rolling" else returns
    if method == "rolling" and len(selected) < rolling_window:
        raise ValueError("insufficient observations for requested rolling covariance window")
    clean = selected.dropna()
    if method == "rolling" and len(clean) < rolling_window:
        raise ValueError("rolling covariance window includes missing returns")
    matrix = covariance_matrix(clean, "sample" if method == "rolling" else method, span)
    details = {"estimator": method, "observations": len(clean), "start": clean.index[0],
               "end": clean.index[-1], "missing_rows": len(selected) - len(clean)}
    return validate_covariance(matrix, details)


def validate_covariance(matrix, details):
    values = matrix.to_numpy()
    if not np.isfinite(values).all():
        raise ValueError("covariance contains nonfinite entries")
    scale = max(float(np.linalg.norm(values, ord=np.inf)), np.finfo(float).tiny)
    tolerance = 64 * len(matrix) * np.finfo(float).eps * scale
    if not np.allclose(values, values.T, atol=tolerance, rtol=0):
        raise ValueError("covariance is asymmetric")
    eigenvalues, vectors = np.linalg.eigh(values)
    minimum = float(eigenvalues[0])
    if minimum < -tolerance:
        raise ValueError("covariance is not positive semidefinite")
    adjustment = None
    if minimum < 0:
        values = (vectors * eigenvalues.clip(min=0)) @ vectors.T
        matrix = pd.DataFrame(values, index=matrix.index, columns=matrix.columns)
        adjustment = "Clipped roundoff-scale negative eigenvalues to zero."
    rank = int(np.count_nonzero(eigenvalues > tolerance))
    warnings = []
    if rank < len(matrix):
        warnings.append("Covariance is numerically singular; quadratic risk remains defined.")
    elif eigenvalues[-1] / minimum > 1e8:
        warnings.append("Covariance is ill-conditioned.")
    if details["missing_rows"]:
        warnings.append("Incomplete rows excluded from covariance estimation.")
    metadata = {**details, "rank": rank, "minimum_eigenvalue": minimum,
                "adjustment": adjustment or details.get("adjustment"), "warnings": warnings,
                "condition_number": float(eigenvalues[-1] / minimum) if rank == len(matrix) else None}
    return matrix, metadata


def decompose(covariance: pd.DataFrame, weights: pd.Series, annualization: int) -> dict:
    matrix = covariance.to_numpy() * annualization
    w = weights.reindex(covariance.columns).to_numpy()
    gradient = matrix @ w
    variance = float(w @ gradient)
    tolerance = 64 * np.finfo(float).eps * float(np.abs(w) @ np.abs(matrix) @ np.abs(w))
    if variance < -tolerance:
        raise ValueError("negative portfolio variance")
    sigma = float(np.sqrt(max(variance, 0))) if variance > tolerance else 0.
    marginal = gradient / sigma if sigma else np.full_like(w, np.nan)
    component = w * marginal if sigma else np.zeros_like(w)
    if not np.isclose(component.sum(), sigma, rtol=1e-10, atol=1e-14):
        raise ValueError("component volatility does not sum to portfolio volatility")
    assets = {}
    classes = {}
    for asset, weight, mrc, crc in zip(covariance.columns, w, marginal, component):
        assets[asset] = {"weight": float(weight), "marginal": float(mrc) if sigma else None,
                         "component": float(crc), "percent": float(crc / sigma) if sigma else None}
        group = UNIVERSE.get(asset, (asset, "Other"))[1]
        classes[group] = classes.get(group, 0.) + float(crc)
    hhi = float(w @ w)
    return {"annualized_volatility": sigma, "assets": assets, "asset_classes": classes,
            "asset_class_percent": {group: value / sigma if sigma else None for group, value in classes.items()},
            "diversification_ratio": float(w @ np.sqrt(np.diag(matrix).clip(min=0)) / sigma) if sigma else None,
            "hhi": hhi, "effective_holdings": 1 / hhi}
