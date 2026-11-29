"""Linear feasible set for long-only, fully invested portfolios."""
import numpy as np
from scipy.optimize import Bounds as SolverBounds, LinearConstraint, linprog

from ..data_engine import UNIVERSE

TOLERANCE = 1e-7


def asset_class(ticker):
    return UNIVERSE.get(ticker, (ticker, "Other"))[1]


class FeasibleSet:
    def __init__(self, assets, configuration):
        self.assets = assets
        self.n = len(assets)
        self.previous = configuration.previous_weights
        self.max_turnover = configuration.max_turnover
        self.prior = np.array([self.previous.get(asset, 0.) for asset in assets]) if self.previous else None
        self.outside = sum(value for asset, value in (self.previous or {}).items() if asset not in assets)
        n = self.n
        self.size = 2*n if self.max_turnover is not None else n
        self.budget = self.pad(np.ones(n))
        if set(configuration.asset_weights) - set(assets):
            raise ValueError("asset weight bounds must refer to selected assets")
        default = configuration.default_weight
        lower, upper = [], []
        for asset in assets:
            override = configuration.asset_weights.get(asset)
            minimum = override.minimum if override and override.minimum is not None else default.minimum
            maximum = override.maximum if override and override.maximum is not None else default.maximum
            if minimum > maximum:
                raise ValueError(f"minimum weight exceeds maximum for {asset}")
            lower.append(minimum)
            upper.append(maximum)
        self.lower = np.array(lower + [0.]*(self.size-n))
        self.upper = np.array(upper + [1.]*(self.size-n))
        rows, limits = [], []
        for group, bound in configuration.asset_classes.items():
            if group not in {item[1] for item in UNIVERSE.values()} | {"Other"}:
                raise ValueError(f"unknown asset class: {group}")
            mask = self.pad(np.array([asset_class(asset) == group for asset in assets], dtype=float))
            rows.extend([mask, -mask])
            limits.extend([bound.maximum, -bound.minimum])
        if self.max_turnover is not None:
            identity = np.eye(n)
            rows.extend(np.block([[identity, -identity], [-identity, -identity]]))
            limits.extend(np.r_[self.prior, -self.prior])
            rows.append(np.r_[np.zeros(n), np.ones(n)])
            limits.append(2*self.max_turnover-self.outside)
        self.rows = np.array(rows).reshape(-1, self.size)
        self.limits = np.array(limits)

    def pad(self, weights):
        return np.pad(weights, (0, self.size-self.n))

    def vector(self, weights):
        if self.size > self.n:
            return np.r_[weights, np.abs(weights-self.prior)]
        return weights

    def turnover(self, weights):
        return float((np.abs(weights-self.prior).sum() + self.outside) / 2) if self.previous else None

    def inequalities(self, floor=None):
        if floor is None:
            return self.rows, self.limits
        means, target = floor
        return np.vstack([self.rows, -self.pad(means)]), np.r_[self.limits, -target]

    def violation(self, x, floor=None):
        rows, limits = self.inequalities(floor)
        return float(max(abs(self.budget @ x-1), np.max(rows @ x-limits, initial=0),
                         np.max(self.lower-x), np.max(x-self.upper)))

    def linear(self, objective, floor=None):
        rows, limits = self.inequalities(floor)
        result = linprog(objective, A_ub=rows if len(rows) else None,
                         b_ub=limits if len(rows) else None, A_eq=[self.budget], b_eq=[1],
                         bounds=list(zip(self.lower, self.upper)), method="highs")
        if not result.success:
            raise ValueError(f"portfolio constraints or return target are infeasible, or the solver failed: {result.message}")
        return result

    def nonlinear_constraints(self, floor=None):
        rows, limits = self.inequalities(floor)
        constraints = [LinearConstraint(self.budget, 1, 1)]
        if len(rows):
            constraints.append(LinearConstraint(rows, -np.inf, limits))
        return SolverBounds(self.lower, self.upper), constraints
