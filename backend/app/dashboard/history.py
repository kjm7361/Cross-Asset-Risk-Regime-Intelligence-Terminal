"""Bounded historical chart and dependency data built from Phase 3 inputs."""
from datetime import date

import numpy as np
import pandas as pd
from pydantic import BaseModel, Field, model_validator

from ..dependencies import correlation_network
from ..risk.covariance import estimate_covariance
from ..risk.performance import drawdown_path
from ..risk.inputs import normalize_assets, prepare_returns, prices_at
from ..risk.schemas import Confidence, Metadata, PortfolioRequest, RiskSettings, Window
from ..risk.service import PortfolioSnapshot, metadata
from ..risk.tail import CONFIDENCES, empirical_tail, horizon_returns
from ..simulation.statistics import histogram

MAX_VISIBLE_ROWS = 756


class HistoryRequest(PortfolioRequest):
    displayed_from: date | None = None
    displayed_through: date | None = None

    @model_validator(mode="after")
    def dates_ordered(self):
        if self.displayed_from and self.displayed_through and self.displayed_from >= self.displayed_through:
            raise ValueError("history start must precede history end")
        if self.displayed_from and self.as_of and self.displayed_from >= self.as_of:
            raise ValueError("history start must precede the valuation cutoff")
        return self


class HistoryRow(BaseModel):
    date: date
    portfolio_index: float | None
    benchmark_index: float | None
    drawdown: float | None
    volatility: float | None
    sharpe: float | None
    var: float | None
    es: float | None


class Distribution(BaseModel):
    edges: list[float]
    counts: list[int]


class TailComparison(BaseModel):
    confidence: Confidence
    historical_var: float
    historical_es: float


class AssetStatistics(BaseModel):
    mean_daily_return: float
    annualized_volatility: float


class HistoryResponse(BaseModel):
    metadata: Metadata
    rows: list[HistoryRow]
    return_distribution: Distribution | None
    loss_distribution: Distribution | None
    horizon_observations: int
    sensitivities: list[TailComparison]
    assets: dict[str, AssetStatistics]
    display_start: date
    display_end: date


class DependencyRequest(RiskSettings):
    assets: list[str] = Field(min_length=1, max_length=16)
    estimation_window: Window = 252
    rolling_window: int = Field(default=60, ge=10, le=252)
    covariance_span: int = Field(default=60, ge=2, le=5000)
    displayed_from: date | None = None
    displayed_through: date | None = None
    pair: tuple[str, str] | None = None

    @model_validator(mode="after")
    def pair_selected(self):
        self.assets = normalize_assets(self.assets)
        if self.pair and (self.pair[0] == self.pair[1] or not set(self.pair) <= set(self.assets)):
            raise ValueError("correlation pair must contain two distinct calibration assets")
        if self.displayed_from and self.displayed_through and self.displayed_from >= self.displayed_through:
            raise ValueError("history start must precede the display end")
        return self


class CorrelationPoint(BaseModel):
    date: date
    value: float


class NetworkNode(BaseModel):
    id: str
    name: str
    asset_class: str
    volatility: float
    return_: float = Field(alias="return")


class NetworkEdge(BaseModel):
    source: str
    target: str
    correlation: float
    weight: float


class Network(BaseModel):
    nodes: list[NetworkNode]
    edges: list[NetworkEdge]
    window: int
    warning: str


class DependencyResponse(BaseModel):
    metadata: Metadata
    correlation: dict[str, dict[str, float | None]]
    covariance: dict[str, dict[str, float]]
    mean_pairwise_correlation: float | None
    previous_mean_correlation: float | None
    pair: tuple[str, str] | None
    rolling_correlation: list[CorrelationPoint]
    network: Network | None


def display_slice(data, request):
    subset = data.loc[request.displayed_from:request.displayed_through]
    if subset.empty:
        raise ValueError("no observations in the selected display dates")
    return subset.tail(MAX_VISIBLE_ROWS), len(subset) > MAX_VISIBLE_ROWS


def finite_or_none(value):
    return float(value) if np.isfinite(value) else None


def history(prices, source, request):
    full = PortfolioSnapshot(prices, source, request.model_copy(update={"estimation_window": None}))
    returns = full.portfolio
    visible, cropped = display_slice(returns, request)
    annual = full.annualization
    window = request.estimation_window or request.rolling_window
    moments = returns.rolling(window)
    volatility = moments.std(ddof=1)
    excess = moments.mean() - np.expm1(np.log1p(request.risk_free_rate) / annual)
    sharpe = (excess / volatility.where(volatility>0))*np.sqrt(annual)
    # Risk displayed on the close of the window. Backtest forecasts use later realized windows.
    compounded = horizon_returns(returns, request.horizon)
    period_returns = compounded.to_numpy()
    tail_windows = {}
    positions = returns.index.get_indexer(visible.index)
    for pos, timestamp in zip(positions, visible.index):
        begin = pos-window+request.horizon
        sample = period_returns[begin:pos+1]
        if pos+1 >= window and len(sample)>=2 and np.isfinite(sample).all():
            losses = -sample
            tail_windows[timestamp] = empirical_tail(losses, np.full(len(losses),1/len(losses)),1-request.confidence)
    dd = drawdown_path(visible.dropna()).reindex(visible.index)
    if full.benchmark_returns is not None:
        aligned = full.benchmark_returns.reindex(visible.index).where(visible.notna())
        comparable = visible.where(aligned.notna())
    else:
        aligned = None
        comparable = visible
    wealth = 100*(1+comparable).cumprod()
    benchmark = 100*(1+aligned).cumprod() if aligned is not None else pd.Series(np.nan,index=visible.index)
    rows = [{"date": timestamp, "portfolio_index": finite_or_none(wealth[timestamp]),
             "benchmark_index": finite_or_none(benchmark[timestamp]),"drawdown": finite_or_none(dd[timestamp]),
             "volatility": finite_or_none(volatility[timestamp]*np.sqrt(annual)), "sharpe": finite_or_none(sharpe[timestamp]),
             "var": tail_windows.get(timestamp,(None,None))[0], "es": tail_windows.get(timestamp,(None,None))[1]}
            for timestamp in visible.index]
    sample_returns = returns.tail(window)
    outcomes = horizon_returns(sample_returns,request.horizon).dropna().to_numpy()
    sensitivities = []
    if len(outcomes) >= 2:
        weights = np.full(len(outcomes),1/len(outcomes))
        for confidence in CONFIDENCES:
            var, es = empirical_tail(-outcomes,weights,1-confidence)
            sensitivities.append({"confidence":confidence,"historical_var":var,"historical_es":es})
    assets = full.assets.tail(window).dropna()
    stats = {ticker: {"mean_daily_return": float(assets[ticker].mean()),
                     "annualized_volatility": float(assets[ticker].std(ddof=1)*np.sqrt(annual))}
             for ticker in assets if len(assets)>=2}
    warnings = list(full.warnings)
    if cropped:
        warnings.append(f"Charts show the most recent {MAX_VISIBLE_ROWS} rows inside the requested range.")
    if full.benchmark_returns is not None and benchmark.count()<visible.count():
        warnings.append("Indexed portfolio/benchmark curves use paired dates. Drawdown and rolling risk use the portfolio's available observations.")
    if len(outcomes)*(1-request.confidence)/request.horizon < 10:
        warnings.append("Few effective tail observations. Historical tail estimates can be unstable.")
    recent = full.response(warnings, {"rolling": "Trailing complete rows through the plotted close.", "window": window})["metadata"]
    usable = sample_returns.dropna()
    recent.update(estimation_start=usable.index[0] if len(usable) else None,
                  estimation_end=usable.index[-1] if len(usable) else None,
                  observations=len(usable),requested_estimation_window=window)
    return {"metadata": recent,"rows":rows,
            "return_distribution":histogram(outcomes) if len(outcomes)>=2 else None,
            "loss_distribution":histogram(-outcomes) if len(outcomes)>=2 else None,
            "horizon_observations":len(outcomes),"sensitivities":sensitivities,"assets":stats,
            "display_start":visible.index[0],"display_end":visible.index[-1]}


def dependencies(prices, source, request):
    prices = prices_at(prices, request.as_of)
    assets, frequency, annual = prepare_returns(prices, set(request.assets), request.return_frequency)
    assets = assets[request.assets]
    selected = assets.tail(request.estimation_window)
    matrix, details = estimate_covariance(selected,request.covariance,20,request.covariance_span)
    values = matrix.to_numpy()
    volatility = np.sqrt(np.diag(values).clip(min=0))
    denominator = volatility[:,None]*volatility
    corr = np.divide(values,denominator,out=np.full_like(values,np.nan),where=denominator>0).clip(-1,1)
    columns = list(matrix.columns)
    correlation = {a:{b:finite_or_none(corr[i,j]) for j,b in enumerate(columns)} for i,a in enumerate(columns)}
    window = request.rolling_window
    recent = assets.tail(window)
    previous = assets.iloc[-2*window:-window]
    def average(frame):
        if len(frame)!=window or frame.isna().any().any():
            return None
        result = frame.corr().to_numpy()[np.triu_indices(len(columns),1)]
        return float(result.mean()) if len(result) and np.isfinite(result).all() else None
    rolling = []
    if request.pair:
        a,b = request.pair
        series = assets[a].rolling(window).corr(assets[b])
        visible,_ = display_slice(series, request)
        rolling = [{"date":day,"value":float(np.clip(value,-1,1))} for day,value in visible.items() if np.isfinite(value)]
    network = None
    if frequency=="daily" and average(recent) is not None:
        # The existing graph is enabled only on a complete, nonconstant selected universe.
        network = correlation_network(prices[columns],window,.35)
    warnings = list(details["warnings"])
    if network is None:
        warnings.append("Network requires a complete recent window and at least two nonconstant selected assets.")
    info = metadata(prices, source, request, selected.dropna(), frequency, annual, "descriptive",
                    {"rolling": "Complete paired Pearson correlations.",
                     "diversification": "Mean pairwise Pearson correlation in adjacent nonoverlapping windows."},
                    warnings, request.covariance)
    info.update(estimation_start=details["start"],estimation_end=details["end"],observations=details["observations"])
    return {"metadata":info,"correlation":correlation,"covariance":matrix.to_dict(orient="index"),
            "mean_pairwise_correlation":average(recent),"previous_mean_correlation":average(previous),
            "pair":request.pair,"rolling_correlation":rolling,"network":network}
