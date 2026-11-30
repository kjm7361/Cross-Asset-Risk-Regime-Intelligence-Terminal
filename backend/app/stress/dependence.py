import numpy as np
import pandas as pd

from ..portfolio.constraints import asset_class
from ..risk.covariance import decompose, estimate_covariance, validate_covariance
from ..risk.inputs import prepare_returns
from ..risk.tail import gaussian_loss


def transform(matrix, details, scenario):
    assets = list(matrix.columns)
    if set(scenario.asset_multipliers)-set(assets):
        raise ValueError("volatility multipliers must refer to calibrated assets")
    values = matrix.to_numpy()
    sd = np.sqrt(np.diag(values).clip(min=0))
    scale = sd[:, None]*sd
    correlation = np.divide(values, scale, out=np.eye(len(sd)), where=scale > 0)
    classes = [asset_class(asset) for asset in assets]
    if scenario.mode == "equity_crowding":
        equity = np.asarray([group == "Equities" for group in classes], dtype=float)
        target = np.outer(equity, equity) + np.diag(1-equity)
    elif scenario.mode == "cross_asset_crowding":
        target = np.ones_like(correlation)
    elif scenario.mode == "equity_bond_reversal":
        signs = np.array([-1 if group == "Fixed income" else 1 for group in classes])
        target = signs[:, None]*correlation*signs
    else:
        if scenario.strength:
            raise ValueError("correlation strength requires a correlation stress mode")
        target = correlation
    shifted = ((1-scenario.strength)*correlation + scenario.strength*target)
    scaled = sd*scenario.volatility_multiplier*np.array([scenario.asset_multipliers.get(asset, 1.) for asset in assets])
    return validate_covariance(pd.DataFrame(scaled[:, None]*shifted*scaled, index=assets, columns=assets), details)


def risk_view(matrix, weights, mean, confidence):
    w = pd.Series(weights).reindex(matrix.columns, fill_value=0.)
    parts = decompose(matrix, w, 252)
    daily_sd = parts["annualized_volatility"]/np.sqrt(252)
    var, es = gaussian_loss(-float(w.to_numpy()@mean), daily_sd, confidence)
    return {"annualized_volatility": parts["annualized_volatility"], "gaussian_var": var, "gaussian_es": es,
            "diversification_ratio": parts["diversification_ratio"], "assets": parts["assets"],
            "covariance": matrix.to_dict(orient="index")}


def fit_covariance(prices, weights, calibration, scenario, mean_shocks=None):
    assets = list(weights)
    if set(mean_shocks or {})-set(assets):
        raise ValueError("mean shocks must refer to calibrated portfolio assets")
    daily, _, _ = prepare_returns(prices, set(assets), "daily")
    sample = daily[assets].tail(calibration.estimation_window)
    clean = sample.dropna()
    if len(clean) < 20:
        raise ValueError("covariance stress requires at least 20 complete daily observations")
    base, details = estimate_covariance(sample, calibration.covariance, 20, 60)
    stressed, stressed_details = transform(base, details, scenario)
    means = clean.mean().to_numpy()
    stressed_means = means + np.array([(mean_shocks or {}).get(asset, 0.) for asset in assets])
    if np.any(stressed_means <= -1):
        raise ValueError("daily stressed drift implies a return at or below −100%")
    before = risk_view(base, weights, means, calibration.confidence)
    after = risk_view(stressed, weights, stressed_means, calibration.confidence)
    return {"baseline": before, "stressed": after,
            "annualized_volatility_change": after["annualized_volatility"]-before["annualized_volatility"],
            "var_change": after["gaussian_var"]-before["gaussian_var"], "es_change": after["gaussian_es"]-before["gaussian_es"],
            "estimation_start": clean.index[0], "estimation_end": clean.index[-1], "observations": len(clean)}, (
            base, stressed, details, stressed_details, means, stressed_means)
