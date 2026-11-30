from datetime import date

import numpy as np
import pandas as pd

from ..analytics import classify_regime
from ..risk.inputs import prepare_returns
from ..risk.performance import drawdown
from ..simulation.paths import portfolio_paths

PERIODS = {
    "gfc_2008": ("2008 Global Financial Crisis", "2008-09-12", "2009-03-09"),
    "europe_2011": ("2011 European Sovereign Debt Crisis", "2011-07-01", "2011-10-03"),
    "taper_2013": ("2013 Taper Tantrum", "2013-05-21", "2013-09-05"),
    "china_2015": ("2015–2016 China and commodity turbulence", "2015-06-12", "2016-02-11"),
    "volatility_2018": ("February 2018 volatility shock", "2018-02-01", "2018-02-09"),
    "covid_2020": ("March 2020 COVID-19 market crisis", "2020-02-28", "2020-03-31"),
    "inflation_2022": ("2022 inflation and interest-rate shock", "2021-12-31", "2022-12-30"),
    "banking_2023": ("March 2023 banking sector turbulence", "2023-03-08", "2023-03-31"),
}


def definition(selection):
    if selection.scenario:
        if selection.scenario not in PERIODS:
            raise ValueError("unknown historical stress scenario")
        label, start, end = PERIODS[selection.scenario]
        return selection.scenario, label, date.fromisoformat(start), date.fromisoformat(end)
    return "custom", "Custom historical window", selection.start, selection.end


def coverage(prices, assets, scenario, label, start, end):
    info = {"scenario": scenario, "label": label, "start": start, "end": end,
            "available": False, "observations": 0, "reason": None}
    try:
        first, last = pd.Timestamp(start), pd.Timestamp(end)
        if (last-first).days > 1830:
            raise ValueError("historical stress windows are limited to five years")
        available = prices.loc[:last]
        previous = available.index[available.index <= first]
        if not len(previous) or (first-previous[-1]).days > 7 or (last-available.index[-1]).days > 7:
            raise ValueError("dataset lacks a starting or ending quote near the requested dates")
        daily, _, _ = prepare_returns(available, set(assets), "daily")
        window = daily.loc[(daily.index > previous[-1]) & (daily.index <= last), assets]
        info["observations"] = int(len(window.dropna()))
        if len(window) < 3 or len(window.dropna()) != len(window):
            raise ValueError("requires at least three consecutive complete market return rows for all assets and benchmark")
        if (window <= -1).any().any() or not np.isfinite(window.to_numpy()).all():
            raise ValueError("invalid asset returns in the requested window")
        info["available"] = True
        return info, window, previous[-1]
    except ValueError as exc:
        info["reason"] = str(exc)
        return info, None, None


def attributed_returns(values, weights, interval):
    """Arithmetic asset P&L in units of initial wealth."""
    holdings = weights.copy()
    contribution = np.zeros_like(weights)
    for step, row in enumerate(values, start=1):
        gains = holdings*row
        contribution += gains
        holdings += gains
        if interval and step % interval == 0:
            holdings = holdings.sum()*weights
    return contribution


def replay(prices, weights, portfolio, selection):
    assets = list(weights)
    columns = list(dict.fromkeys([*assets, *([selection.benchmark] if selection.benchmark else [])]))
    details, daily, base_date = coverage(prices, columns, *definition(selection))
    if daily is None:
        raise ValueError(details["reason"])
    r = daily[assets].to_numpy()
    w = np.asarray(list(weights.values()))
    wealth = portfolio_paths(r[None], w, portfolio.rebalance_interval)[0]
    contributions = attributed_returns(r, w, portfolio.rebalance_interval)
    if not np.isclose(contributions.sum(), wealth[-1]-1, atol=1e-12):
        raise ValueError("historical attribution failed reconciliation")
    values = pd.Series(np.r_[1., wealth], index=pd.DatetimeIndex([base_date, *daily.index]))
    realized = values.pct_change().iloc[1:]
    dd = drawdown(realized)
    drawdowns = 1-values/values.cummax()
    benchmark = (1+daily[selection.benchmark]).cumprod() if selection.benchmark else None
    asset_returns = np.prod(1+r, axis=0)-1
    regime = None
    if "SPY" in prices and len(prices.loc[:base_date]) >= 7:
        prior, _, _ = prepare_returns(prices.loc[:base_date], {"SPY"}, "daily")
        if len(prior.dropna()) >= 6:
            regime = str(classify_regime(prior.dropna(), 5).iloc[-1]["regime"])
    notional = portfolio.notional
    path = [{"date": day, "value": float(value*notional), "drawdown": float(drawdowns[day]),
             "benchmark_value": (float((1. if day == base_date else benchmark[day])*notional)
                                 if benchmark is not None else None)}
            for day, value in values.items()]
    terminal = float(wealth[-1]-1)
    benchmark_return = float(benchmark.iloc[-1]-1) if benchmark is not None else None
    return {"coverage": details, "return_fraction": terminal, "monetary_pnl": terminal*notional,
            "maximum_drawdown": -dd["max_drawdown"], "annualized_volatility": float(realized.std()*np.sqrt(252)),
            "worst_daily_loss": float(-realized.min()), "recovery_duration": dd["recovery_duration"],
            "benchmark_return": benchmark_return,
            "relative_return": terminal-benchmark_return if benchmark_return is not None else None,
            "starting_regime": regime, "path": path,
            "assets": {asset: {"asset_return": float(value), "contribution": float(contribution),
                               "monetary_pnl": float(contribution*notional)}
                       for asset, value, contribution in zip(assets, asset_returns, contributions)}}
