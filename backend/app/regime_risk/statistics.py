from dataclasses import dataclass

import numpy as np
import pandas as pd

from ..portfolio.constraints import asset_class
from ..risk.covariance import decompose, validate_covariance
from ..risk.inputs import prepare_returns
from ..risk.performance import drawdown_path
from ..risk.tail import empirical_tail, gaussian_loss
from .tails import mixture_tail


@dataclass
class Estimate:
    state: int | None
    label: str
    count: int
    ess: float
    weights: np.ndarray
    mean: np.ndarray | None = None
    covariance: pd.DataFrame | None = None
    details: dict | None = None
    warning: str | None = None

    def serialize(self):
        if self.covariance is None:
            return {"state": self.state, "label": self.label, "observations": self.count,
                    "effective_observations": self.ess, "mean": None, "covariance": None,
                    "correlation": None, "annualized_asset_volatility": None, "diagnostics": None,
                    "warning": self.warning}
        sd = np.sqrt(np.diag(self.covariance).clip(min=0))
        scale = sd[:, None]*sd
        correlation = np.divide(self.covariance.to_numpy(), scale,
                                out=np.full_like(scale, np.nan), where=scale>0).clip(-1, 1)
        assets = list(self.covariance)
        return {"state": self.state, "label": self.label, "observations": self.count, "effective_observations": self.ess,
                "mean": dict(zip(assets, self.mean)), "annualized_asset_volatility": dict(zip(assets, sd*np.sqrt(252))),
                "covariance": self.covariance.to_dict(orient="index"), "diagnostics": self.details,
                "correlation": {ticker: {other: float(value) if np.isfinite(value) else None
                                         for other, value in zip(assets, row)} for ticker, row in zip(assets, correlation)},
                "warning": self.warning}


def weighted_moments(values, weights):
    probabilities = weights/weights.sum()
    mean = probabilities @ values
    denominator = 1-probabilities@probabilities
    if denominator <= 0:
        raise ValueError("weighted covariance requires two effective observations")
    centered = values-mean
    return mean, (centered*probabilities[:, None]).T @ centered / denominator


def total_covariance(means, covariances, probabilities):
    mean = probabilities @ means
    diffs = means-mean
    covariance = np.einsum("i,ijk->jk", probabilities, covariances) + (diffs*probabilities[:, None]).T@diffs
    return mean, covariance


def fit_estimate(frame, weights, state, label, minimum, shrinkage=0.):
    total = weights.sum()
    probabilities = weights/total if total else weights
    ess = float(1/(probabilities@probabilities)) if total else 0.
    mask = weights > 0
    result = Estimate(state, label, int(mask.sum()), ess, probabilities)
    if ess < minimum-1e-8:
        result.warning = f"{label}: effective observations {ess:.2f} below minimum {minimum}."
        return result
    mean, covariance = weighted_moments(frame.to_numpy(), weights)
    if shrinkage:
        covariance = (1-shrinkage)*covariance+shrinkage*np.diag(np.diag(covariance))
    detail = {"estimator": "sample", "observations": result.count, "start": frame.index[mask][0],
              "end": frame.index[mask][-1], "missing_rows": 0,
              "adjustment": f"Weighted diagonal shrinkage intensity {shrinkage:g}" if shrinkage else None}
    matrix, detail = validate_covariance(pd.DataFrame(covariance, columns=frame.columns, index=frame.columns), detail)
    result.mean, result.covariance, result.details = mean, matrix, detail
    return result


def mixture_estimate(states, probabilities, frame):
    if any(state.covariance is None and p > 0 for state,p in zip(states, probabilities)):
        return Estimate(None, "Predictive mixture", 0, 0., np.zeros(len(frame)),
                        warning="Predictive mixture unavailable because a positive-probability state lacks data.")
    active = [(state,p) for state,p in zip(states, probabilities) if p > 0]
    models, p = zip(*active)
    means, covariances = np.stack([s.mean for s in models]), np.stack([s.covariance for s in models])
    mean, covariance = total_covariance(means, covariances, np.asarray(p))
    weights = sum(weight*state.weights for state,weight in active)
    detail = {"estimator": "sample", "observations": int((weights>0).sum()), "start": frame.index[0],
              "end": frame.index[-1], "missing_rows": 0}
    matrix, detail = validate_covariance(pd.DataFrame(covariance, columns=frame.columns, index=frame.columns), detail)
    return Estimate(None, "Predictive mixture", detail["observations"], float(1/(weights@weights)), weights, mean, matrix, detail)


class ConditionalStatistics:
    def __init__(self, model):
        self.model = model
        valid = model.returns.notna().all(axis=1).to_numpy()
        self.frame = model.returns.loc[valid]
        self.posterior = model.filtered[valid]
        self.labels = self.posterior.argmax(axis=1)
        settings = model.request
        shrinkage = settings.shrinkage if settings.covariance == "shrinkage" else 0
        self.states = []
        for k,state in enumerate(model.states):
            weights = (self.labels==k).astype(float) if settings.assignment == "hard" else self.posterior[:, k]
            self.states.append(fit_estimate(self.frame, weights, k, state["label"], settings.minimum_observations, shrinkage))
        self.unconditional = fit_estimate(self.frame, np.ones(len(self.frame)), None, "Unconditional",
                                          settings.minimum_observations)
        if self.unconditional.covariance is None:
            raise ValueError(self.unconditional.warning)
        self.mixture = mixture_estimate(self.states, model.mixture_weights, self.frame)

    def covariance(self):
        warnings = [fit.warning for fit in [*self.states, self.mixture] if fit.warning]
        return {"metadata": self.model.metadata("filtered dated observations; predicted occupation mixture", warnings=warnings),
                "states": [state.serialize() for state in self.states], "unconditional": self.unconditional.serialize(),
                "mixture": self.mixture.serialize(), "predictive_probabilities": self.model.mixture_weights.tolist()}

    def risk(self, fit, weights, confidence, benchmark=None, *, components=None):
        if fit.covariance is None:
            return None
        w = pd.Series(weights, dtype=float).reindex(self.frame.columns, fill_value=0.)
        r = self.frame @ w
        p = fit.weights
        parts = decompose(fit.covariance, w, 252)
        loss_mean = -float(fit.mean @ w)
        if components is None:
            var, es = gaussian_loss(loss_mean, parts["annualized_volatility"]/np.sqrt(252), confidence)
        else:
            state_models, probabilities = components
            active = [(state, probability) for state,probability in zip(state_models, probabilities) if probability>0]
            loss_means = np.array([-float(state.mean@w) for state,_ in active])
            deviations = np.array([np.sqrt(max(0., float(w @ state.covariance @ w))) for state,_ in active])
            var, es = mixture_tail(loss_means, deviations, np.array([probability for _,probability in active]), confidence)
        groups = {}
        for ticker,value in weights.items():
            group = asset_class(ticker)
            groups[group] = groups.get(group, 0.)+value
        outcome = {"label": fit.label, "annualized_volatility": parts["annualized_volatility"],
                   "downside_deviation": None, "benchmark_beta": None, "mean_conditioned_drawdown": None, "drawdown_95": None,
                   "gaussian_var": var, "gaussian_es": es, "historical_var": None, "historical_es": None,
                   "observations": fit.count, "effective_observations": fit.ess, "effective_tail_observations": None,
                   "asset_class_weights": groups, "asset_class_risk": parts["asset_class_percent"], "warnings": []}
        if not len(p):
            return outcome
        selected = p > 0
        historical_var, historical_es = empirical_tail(-r.to_numpy()[selected], p[selected], 1-confidence)
        drawdowns = -drawdown_path(r).to_numpy()
        drawdown_95, _ = empirical_tail(drawdowns[selected], p[selected], .05)
        outcome.update(historical_var=historical_var, historical_es=historical_es,
                       effective_tail_observations=fit.ess*(1-confidence),
                       downside_deviation=float(np.sqrt(252*(p@np.minimum(r,0)**2))),
                       mean_conditioned_drawdown=float(p @ drawdowns), drawdown_95=drawdown_95)
        if outcome["effective_tail_observations"] < 10:
            outcome["warnings"].append("Fewer than ten effective tail observations; empirical tail estimates are fragile.")
        if benchmark:
            b, _, _ = prepare_returns(self.model.prices, {benchmark}, "daily")
            b = b[benchmark].reindex(r.index)
            observed = b.notna().to_numpy() & selected
            if observed.sum() >= 2:
                sample = np.column_stack([r[observed],b[observed]])
                _, cov = weighted_moments(sample,p[observed]) if np.sum((p[observed]/p[observed].sum())**2)<1 else (None,np.zeros((2,2)))
                if cov[1,1]>0:
                    outcome["benchmark_beta"] = float(cov[0,1]/cov[1,1])
        return outcome

    def risk_summary(self, request):
        rows = [self.risk(fit, request.weights, request.confidence, request.benchmark) for fit in self.states]
        warnings = [fit.warning for fit in [*self.states,self.mixture] if fit.warning]
        return {"metadata": self.model.metadata("filtered dated observations and predicted occupation mixture", request.weights, warnings),
                "confidence": request.confidence, "states": rows, "current": rows[self.model.current_state],
                "unconditional": self.risk(self.unconditional,request.weights,request.confidence,request.benchmark),
                "mixture": self.risk(self.mixture,request.weights,request.confidence,request.benchmark,
                                       components=(self.states,self.model.mixture_weights)),
                "predictive_probabilities": self.model.mixture_weights.tolist()}
