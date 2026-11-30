import numpy as np
import pandas as pd

from ..data_engine import dataset_version
from ..risk.inputs import prepare_returns

PROXIES = {"equity": "SPY", "dollar": "UUP", "commodity": "DBC", "volatility": "SPY"}
MACRO = {"yield_curve_bp": ("yield_curve_slope", "FRED T10Y2Y"),
         "credit_spread_bp": ("credit_spread", "FRED BAMLH0A0HYM2")}


def regress(x, y, regression, ridge_alpha):
    centered = x-x.mean(axis=0)
    scale = centered.std(axis=0)
    if np.any(scale <= 1e-12):
        raise ValueError("factor regression has a constant explanatory series")
    standardized = centered/scale
    rank = int(np.linalg.matrix_rank(standardized))
    condition = float(np.linalg.cond(standardized)) if rank == x.shape[1] else None
    if regression == "ols":
        if rank < x.shape[1]:
            raise ValueError("OLS factor design is rank deficient; use ridge or remove collinear factors")
        fitted = np.linalg.lstsq(standardized, y-y.mean(axis=0), rcond=None)[0]
    else:
        fitted = np.linalg.solve(standardized.T@standardized+ridge_alpha*np.eye(x.shape[1]),
                                 standardized.T@(y-y.mean(axis=0)))
    beta = fitted/scale[:, None]
    intercept = y.mean(axis=0)-x.mean(axis=0)@beta
    residual = y-x@beta-intercept
    rss = np.sum(residual**2, axis=0)
    tss = np.sum((y-y.mean(axis=0))**2, axis=0)
    return beta, intercept, residual, rss, tss, rank, condition


def factor_fit(prices, macro, assets, factors, calibration):
    if calibration.as_of:
        prices = prices.loc[:pd.Timestamp(calibration.as_of)]
    if not len(prices):
        raise ValueError("no prices available at the calibration cutoff")
    tickers = set(assets) | {PROXIES[factor] for factor in factors if factor in PROXIES}
    returns, _, _ = prepare_returns(prices, tickers, "daily")
    frame, sources, units = {}, {}, {}
    warnings = []
    for factor in factors:
        if factor in MACRO:
            series, source = MACRO[factor]
            if macro is None or series not in macro:
                raise ValueError(f"{factor} needs the corresponding local FRED cache")
            macro_levels = macro.loc[:prices.index[-1], series].dropna().sort_index()
            # A prior-day observation convention prevents same-session release leakage.
            levels = macro_levels.reindex(prices.index.union(macro_levels.index)).ffill(limit=5).reindex(prices.index)
            frame[factor] = (levels.diff()*100).shift(1).reindex(returns.index)
            sources[factor], units[factor] = source, "basis points"
            warnings.append("FRED features use latest cached marks lagged one trading row. Revised vintages and exact publication timestamps are unavailable.")
        else:
            series = returns[PROXIES[factor]]
            frame[factor] = (series.rolling(20).std().pct_change(fill_method=None)
                             if factor == "volatility" else series)
            units[factor] = "decimal return" if factor != "volatility" else "decimal relative change"
            sources[factor] = ("SPY 20-session rolling realized volatility" if factor == "volatility"
                               else f"{PROXIES[factor]} adjusted close")
    design = pd.DataFrame(frame, index=returns.index)
    aligned = pd.concat({"factors": design, "returns": returns[assets]}, axis=1).tail(calibration.estimation_window)
    aligned = aligned.replace([np.inf, -np.inf], np.nan).dropna()
    if len(aligned) < max(30, 5*(len(factors)+1)):
        raise ValueError("insufficient aligned observations for regression; at least 30 complete daily rows are required")
    beta, intercept, residual, rss, tss, rank, condition = regress(
        aligned["factors"].to_numpy(), aligned["returns"].to_numpy(),
        calibration.regression, calibration.ridge_alpha)
    if condition is None or condition > 100:
        warnings.append("Factor design is ill-conditioned. Coefficients may be unstable.")
    output = {}
    for i, asset in enumerate(assets):
        score = float(1-rss[i]/tss[i]) if tss[i] > 1e-20 else None
        if score is None or score < .1:
            warnings.append(f"{asset} has weak or undefined explanatory fit.")
        output[asset] = {"coefficients": dict(zip(factors, map(float, beta[:, i]))),
                         "intercept": float(intercept[i]), "r_squared": score,
                         "annualized_residual_volatility": float(residual[:, i].std(ddof=1)*np.sqrt(252))}
    return {"start": aligned.index[0], "end": aligned.index[-1], "observations": len(aligned),
            "condition_number": condition, "design_rank": rank, "assets": output, "units": units, "sources": sources,
            "factor_dataset_id": dataset_version(aligned, "Aligned stress factors"), "warnings": list(dict.fromkeys(warnings))}
