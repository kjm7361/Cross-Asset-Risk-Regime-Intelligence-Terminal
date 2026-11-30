"""Point-in-time HMM with an ordered, out-of-training emission window."""
from time import perf_counter

import numpy as np
import pandas as pd
from scipy.special import xlogy
from sklearn.preprocessing import StandardScaler

from ..data_engine import dataset_version
from ..regimes import build_features, filtered_probabilities, fit_gaussian_hmm
from ..risk.inputs import prepare_returns
from .transitions import forecasts, transition_matrix

LABELS = {2: ("Calm", "Stress"), 3: ("Calm", "Transition", "Stress"),
          4: ("Calm", "Transition", "Stress", "Crisis"),
          5: ("Calm", "Transition 1", "Transition 2", "Stress", "Crisis")}


def alignment(features, means):
    """Canonical volatility ranks, with market return as a deterministic tie-break."""
    volatility = features.index("realized_volatility")
    market = features.index("market_return")
    return np.lexsort((np.arange(len(means)), means[:, market], means[:, volatility]))


def check_convergence(model):
    trace = list(model.monitor_.history)
    delta = float(trace[-1]-trace[-2]) if len(trace) > 1 else None
    if delta is not None and not np.isfinite(delta):
        raise ValueError("HMM likelihood became non-finite")
    converged = delta is not None and -1e-3 <= delta < model.tol
    return converged, len(trace), delta


class RegimeModel:
    def __init__(self, prices, source, request):
        self.started = perf_counter()
        self.request = request
        self.prices = prices.loc[:pd.Timestamp(request.as_of)] if request.as_of else prices
        if self.prices.empty:
            raise ValueError("no observations are available at this decision cutoff")
        self.source = source
        self.assets = request.assets
        self.dataset_id = dataset_version(self.prices, source)
        self.warnings = []
        # ETF proxies are observable at the same close and do not depend on revised macro vintages.
        features = build_features(self.prices)
        returns, _, _ = prepare_returns(self.prices, set(self.assets), "daily")
        if len(features) < 120+request.estimation_window:
            raise ValueError("calibration requires at least 120 training features plus the requested out-of-training window")
        self.train = features.iloc[:-request.estimation_window].tail(request.training_window)
        self.features = features.tail(request.estimation_window)
        if self.features.index[-1] != self.prices.index[-1]:
            raise ValueError("regime features are missing at the decision close")
        if len(self.train) < request.training_window:
            self.warnings.append("Available training history is shorter than the requested window.")
        scaler = StandardScaler().fit(self.train)
        self.training_values = scaler.transform(self.train)
        self.model = fit_gaussian_hmm(self.training_values, request.states, request.seed)
        self.converged, self.iterations, self.delta = check_convergence(self.model)
        if not self.converged:
            self.warnings.append("HMM convergence criteria were not met. Conditional estimates can be unstable.")
        combined = pd.concat([self.train, self.features])
        x = scaler.transform(combined)
        filtered, predicted = filtered_probabilities(self.model, x)
        emissions = self.model._compute_log_likelihood(x)
        if not np.isfinite(filtered).all() or not np.isfinite(predicted).all() or not np.isfinite(emissions).all():
            raise ValueError("HMM produced non-finite emission or probability estimates")
        means = scaler.inverse_transform(self.model.means_)
        self.order = alignment(list(features.columns), means)
        self.means = means[self.order]
        self.matrix = transition_matrix(self.model.transmat_[np.ix_(self.order, self.order)])
        cut = len(self.train)
        self.filtered = filtered[cut:, self.order]
        self.predicted = predicted[cut:, self.order]
        self.emissions = emissions[cut:, self.order]
        self.current = self.filtered[-1]
        self.current_state = int(self.current.argmax())
        self.entropy = float(-np.sum(xlogy(self.current, self.current)))
        self.forecast = forecasts(self.current, self.matrix, request.forecast_horizon, request.selected_state)
        # Average daily occupancy weights across the forward holding period.
        self.mixture_weights = np.mean([point["probabilities"] for point in self.forecast], axis=0)
        self.smoothed = lambda: self.model.predict_proba(x)[cut:, self.order]
        self.returns = returns.loc[:, self.assets].reindex(self.features.index)
        if self.returns.isna().any(axis=1).any():
            self.warnings.append("Incomplete cross-asset returns are excluded without filling.")
        gaps = np.diff(self.means[:, list(features.columns).index("realized_volatility")])
        if np.any(gaps < .0005):
            self.warnings.append("Adjacent volatility profiles are close; rank alignment does not guarantee stable economic identities.")
        self.volatility_gaps = gaps.tolist()
        label = LABELS[request.states]
        self.states = [{"id": state, "label": label[state], "market_return": float(row[0]),
                        "trailing_volatility": float(row[1]),
                        "expected_duration": float(1/(1-self.matrix[state, state])) if self.matrix[state,state] < 1 else None}
                       for state, row in enumerate(self.means)]

    def metadata(self, probability_type, weights=None, warnings=()):
        meta = {"dataset_id": self.dataset_id, "source": self.source, "model_version": "gaussian-hmm-rank-v1",
                "seed": self.request.seed, "decision_timestamp": self.features.index[-1],
                "training_start": self.train.index[0], "training_end": self.train.index[-1],
                "estimation_start": self.features.index[0], "estimation_end": self.features.index[-1],
                "assignment": self.request.assignment, "probability_type": probability_type,
                "filtered_probabilities": self.current.tolist(), "predicted_probabilities": (self.current@self.matrix).tolist(),
                "forecast_horizon": self.request.forecast_horizon, "configuration": self.request.model_dump(mode="json"),
                "covariance_estimator": self.request.covariance,
                "elapsed_ms": (perf_counter()-self.started)*1000, "weights": weights, "assets": self.assets,
                "assumptions": ["HMM and scaler fit before the conditional estimation window. ETF proxies avoid macro vintage ambiguity.",
                                "State IDs align across refits by increasing fitted trailing SPY volatility, using mean return for ties.",
                                "Decision probabilities condition on information through the decision close. New weights apply afterward.",
                                "The HMM advances on complete feature rows; gaps lengthen the elapsed calendar time between modeled steps.",
                                "Filtered assignments condition descriptively on each close. Hindsight-smoothed values are diagnostic only."],
                "warnings": list(dict.fromkeys([*self.warnings, *warnings]))}
        return meta

    def overview(self):
        smoothed = self.smoothed()
        if not np.isfinite(smoothed).all():
            raise ValueError("HMM smoothing produced non-finite probabilities")
        timeline = [{"date": date, "state": int(f.argmax()), "filtered": f.tolist(),
                     "predicted": p.tolist(), "smoothed": s.tolist()}
                    for date, f, p, s in zip(self.features.index, self.filtered, self.predicted, smoothed)]
        return {"metadata": self.metadata("filtered and forward-predicted; smoothed history is descriptive"),
                "current_state": self.current_state, "filtered": self.current.tolist(), "states": self.states,
                "predicted": (self.current@self.matrix).tolist(), "transition_matrix": self.matrix.tolist(),
                "forecast": self.forecast, "timeline": timeline, "entropy": self.entropy,
                "normalized_entropy": self.entropy/np.log(len(self.states)), "selected_state": self.request.selected_state}
