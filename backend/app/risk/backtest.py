"""Chronological forecasts and Bernoulli likelihood-ratio diagnostics."""
import numpy as np
import pandas as pd
from scipy.special import xlogy
from scipy.stats import chi2

from .inputs import weighted_returns
from .performance import date_label
from .tail import InsufficientTailData, estimate_tail, horizon_returns


def coverage_tests(flags: list[bool], alpha: float, linked: list[bool] | None = None) -> dict:
    n, hits = len(flags), sum(flags)
    transitions = np.zeros((2, 2), dtype=int)
    for i, (a, b) in enumerate(zip(flags, flags[1:])):
        if linked is None or linked[i]:
            transitions[int(a), int(b)] += 1

    def log_likelihood(misses, exceptions, probability):
        return float(xlogy(misses, 1 - probability) + xlogy(exceptions, probability))

    def fitted(row):
        return log_likelihood(*row, row[1] / row.sum()) if row.sum() else 0.

    def test(stat, df):
        stat = max(0., stat)
        return {"statistic": stat, "p_value": float(chi2.sf(stat, df))}

    uc = 2 * (log_likelihood(n - hits, hits, hits / n) - log_likelihood(n - hits, hits, alpha))
    ind = 2 * (sum(fitted(row) for row in transitions) - fitted(transitions.sum(axis=0)))
    independence = test(ind, 1)
    independence["transitions"] = {f"n{i}{j}": int(transitions[i, j]) for i in range(2) for j in range(2)}
    return {"kupiec": test(uc, 1), "christoffersen": independence,
            "conditional_coverage": test(uc + ind, 2)}


def backtest(returns: pd.DataFrame, weights: dict[str, float] | None, confidence: float,
             method: str, window: int, horizon: int, half_life: float = 60,
             schedule: list[tuple[pd.Timestamp, dict[str, float]]] | None = None,
             forecast_from=None) -> dict:
    if window < 20 or horizon < 1 or window - horizon + 1 < (4 if method == "cornish_fisher" else 2):
        raise ValueError("estimation window is too short for the horizon or method")
    if schedule:
        realized = pd.Series(np.nan, index=returns.index)
        cursor = 0
        held = None
        for pos in range(1, len(returns)):
            decision = returns.index[pos - 1]
            while cursor < len(schedule) and schedule[cursor][0] <= decision:
                held = schedule[cursor][1]
                cursor += 1
            if held is not None:
                realized.iloc[pos] = weighted_returns(returns.iloc[pos:pos+1], held).iloc[0]
    else:
        realized = weighted_returns(returns, weights)
    actual = horizon_returns(realized, horizon)
    forecasts = []
    skipped = 0
    unscored = 0
    flags = []
    previous_origin = None
    linked = []
    cursor = 0
    held = weights
    first_origin = max(window, int(returns.index.searchsorted(pd.Timestamp(forecast_from)))) if forecast_from else window
    for origin in range(first_origin, len(returns) - horizon + 1, horizon):
        train_end = returns.index[origin - 1]
        while schedule and cursor < len(schedule) and schedule[cursor][0] <= train_end:
            held = schedule[cursor][1]
            cursor += 1
        last = origin + horizon - 1
        if held is None:
            skipped += 1
            continue
        train = weighted_returns(returns.iloc[origin-window:origin], held)
        try:
            estimate = estimate_tail(train, confidence, horizon, method, half_life)
        except InsufficientTailData:
            skipped += 1
            continue
        threshold = estimate["var"]
        if threshold is None:
            skipped += 1
            continue
        actual_return = actual.iloc[last]
        realized_loss, exception = None, None
        if pd.isna(actual_return):
            unscored += 1
            actual_return = None
        else:
            actual_return = float(actual_return)
            realized_loss = -actual_return
            exception = realized_loss > threshold
            if previous_origin is not None:
                linked.append(origin - previous_origin == horizon)
            previous_origin = origin
            flags.append(exception)
        forecasts.append({"date": date_label(returns.index[last]), "forecast_start": date_label(returns.index[origin]),
                          "estimation_start": date_label(train.index[0]), "estimation_end": date_label(train_end),
                          "var": threshold, "return": actual_return, "actual_loss": realized_loss,
                          "exception": exception, "weights": held,
                          "estimation_observations": int(train.count()), "tail_observations": estimate["horizon_observations"],
                          "effective_tail_observations": estimate["expected_effective_tail_observations"]})
    n, hits = len(flags), sum(flags)
    alpha = 1 - confidence
    warnings = ["Test p-values use asymptotic chi-square approximations; serial dependence can affect inference."]
    if not schedule:
        warnings.append("Fixed weights produce a hypothetical historical analysis.")
    if skipped:
        warnings.append(f"{skipped} scheduled forecasts were unavailable because data, weights or the estimate were unavailable.")
    if unscored:
        warnings.append(f"{unscored} forecasts could not be scored because realized returns were missing.")
    if n * alpha < 5 or hits < 5 or n - hits < 5 or not all(linked):
        warnings.append("Sparse events or gaps limit coverage and independence inference.")
    if forecasts and min(point["effective_tail_observations"] for point in forecasts) < 10:
        warnings.append("At least one forecast was estimated with fewer than 10 expected effective tail observations.")
    available = n >= 30
    result = {"available": available, "observations": n, "exceptions": hits, "series": forecasts,
              "exception_rate": hits / n if n else None, "expected_exception_rate": alpha,
              "expected_exceptions": n * alpha, "warnings": warnings, "skipped": skipped, "unscored": unscored,
              "mode": "historical_weights" if schedule else "fixed_weight_hypothetical"}
    if available:
        result.update(coverage_tests(flags, alpha, linked))
        if not any(linked):
            result.update(christoffersen=None, conditional_coverage=None)
    else:
        result["reason"] = "at least 30 out-of-sample forecasts are required for likelihood-ratio tests"
    return result
