import numpy as np

from .factors import factor_fit
from .schemas import Shock

# Illustrative scenario inputs, not historical observations.
TREASURY_DURATIONS = {"SHY": 2., "IEF": 7.5, "TLT": 16.}
PRESETS = {
    "equity_decline": ("Broad equity decline", {"SPY": -.20, "QQQ": -.20, "IWM": -.20, "EFA": -.20, "EEM": -.20}, {}, 0),
    "technology_decline": ("Technology-weighted equity decline", {"QQQ": -.25}, {}, 0),
    "small_cap_decline": ("Small-cap equity decline", {"IWM": -.25}, {}, 0),
    "emerging_market_decline": ("Emerging market decline", {"EEM": -.25}, {}, 0),
    "treasury_yield_up": ("Treasury yield increase (+100 bp)", {}, {}, 100),
    "treasury_yield_down": ("Treasury yield decrease (−100 bp)", {}, {}, -100),
    "curve_steepening": ("Yield curve steepening (+50 bp)", {}, {"yield_curve_bp": 50}, 0),
    "curve_flattening": ("Yield curve flattening (−50 bp)", {}, {"yield_curve_bp": -50}, 0),
    "credit_spread_widening": ("Credit-spread widening (+100 bp)", {}, {"credit_spread_bp": 100}, 0),
    "oil_shock": ("Oil ETF decline", {"USO": -.30}, {}, 0),
    "gold_shock": ("Gold ETF increase", {"GLD": .15}, {}, 0),
    "commodity_shock": ("Broad commodity ETF increase", {"DBC": .20}, {}, 0),
    "dollar_appreciation": ("US dollar ETF appreciation", {"UUP": .10}, {}, 0),
    "dollar_depreciation": ("US dollar ETF depreciation", {"UUP": -.10}, {}, 0),
    "global_recession": ("Global recession", {"SPY": -.25, "QQQ": -.28, "IWM": -.3, "EFA": -.22, "EEM": -.27,
                                             "HYG": -.12, "DBC": -.18, "GLD": .08}, {}, -100),
    "inflation_resurgence": ("Inflation resurgence", {"SPY": -.12, "QQQ": -.18, "DBC": .20, "USO": .25}, {}, 125),
    "liquidity_crisis": ("Liquidity crisis proxy", {"SPY": -.18, "IWM": -.26, "HYG": -.15, "LQD": -.08, "UUP": .08}, {}, 0),
    "stagflation": ("Stagflation", {"SPY": -.20, "QQQ": -.23, "IWM": -.23, "DBC": .12, "GLD": .09}, {}, 75),
    "flight_to_quality": ("Flight to quality", {"SPY": -.15, "HYG": -.08, "GLD": .08, "UUP": .05}, {}, -100),
    "equity_bond_selloff": ("Equity and bond simultaneous selloff", {"SPY": -.18, "QQQ": -.22, "IWM": -.20,
                                                                  "EFA": -.16, "EEM": -.20, "LQD": -.12, "HYG": -.15}, {}, 100),
}


def compile_shocks(shock, weights):
    if len(set(shock.presets)) != len(shock.presets):
        raise ValueError("select each shock preset at most once")
    direct, factors, bp = {}, {}, 0.
    uses_preset_duration = False
    for preset in shock.presets:
        if preset not in PRESETS:
            raise ValueError(f"unknown shock preset: {preset}")
        _, values, exposure, change = PRESETS[preset]
        uses_preset_duration |= bool(change)
        bp += change
        for key, value in values.items():
            if key in weights:
                direct[key] = direct.get(key, 0.)+value
        for key, value in exposure.items():
            factors[key] = factors.get(key, 0.)+value
    if set(shock.asset_shocks)-set(weights):
        raise ValueError("direct asset shocks must refer to portfolio holdings")
    direct.update(shock.asset_shocks)
    factors.update(shock.factor_shocks)
    bp += shock.treasury_yield_bp
    durations = {asset: duration for asset, duration in TREASURY_DURATIONS.items() if asset in weights and uses_preset_duration}
    if set(shock.durations)-set(weights):
        raise ValueError("durations must refer to portfolio holdings")
    durations.update(shock.durations)
    if bp and not durations and not uses_preset_duration:
        raise ValueError("Treasury shocks require explicit modified duration assumptions")
    if (factors and (direct or (durations and bp))) or (bp and set(direct) & set(durations)):
        if not shock.allow_overlap:
            raise ValueError("combined direct, duration and factor exposures require explicit allow_overlap")
    return direct, factors, bp, durations


def evaluate_shock(prices, macro, weights, notional, shock: Shock, calibration):
    direct, factors, bp, durations = compile_shocks(shock, weights)
    fit = factor_fit(prices, macro, list(weights), list(factors), calibration) if factors else None
    contributions = {factor: sum(weights[asset]*fit["assets"][asset]["coefficients"][factor]*magnitude
                                 for asset in weights) for factor, magnitude in factors.items()}
    if bp:
        contributions["treasury_duration"] = sum(weights[asset]*(-duration*bp/10_000)
                                                for asset, duration in durations.items())
    output = {}
    for asset, weight in weights.items():
        value = direct.get(asset, 0.) - durations.get(asset, 0.)*bp/10_000
        if fit:
            value += sum(fit["assets"][asset]["coefficients"][factor]*magnitude for factor, magnitude in factors.items())
        if not np.isfinite(value) or value <= -1:
            raise ValueError(f"scenario implies an invalid return for {asset}")
        output[asset] = {"asset_return": value, "contribution": weight*value, "monetary_pnl": weight*value*notional}
    result = sum(row["contribution"] for row in output.values())
    return {"return_fraction": result, "monetary_pnl": result*notional, "assets": output,
            "direct_returns": direct, "factor_contributions": contributions, "fit": fit}, durations
