"""Portfolio objectives and efficient frontier for one estimation snapshot."""
import numpy as np
import pandas as pd
from scipy.optimize import linprog, minimize
from scipy.sparse import csr_matrix, eye, hstack, vstack

from ..data_engine import dataset_version
from ..risk.benchmark import benchmark_metrics
from ..risk.covariance import decompose, estimate_covariance
from ..risk.inputs import prepare_returns, prices_at
from ..risk.performance import performance
from ..risk.tail import empirical_tail, estimate_tail
from .constraints import FeasibleSet, TOLERANCE, asset_class


def expected_asset_returns(returns, assets, config, annualization):
    if config.method == "custom":
        if set(config.annual_returns) != set(assets):
            raise ValueError("custom annual returns must cover exactly the selected assets")
        means = np.array([config.annual_returns[asset] for asset in assets])
    elif config.method == "zero":
        means = np.zeros(len(assets))
    else:
        means = returns.mean().to_numpy() * annualization
    if not np.isfinite(means).all() or np.max(np.abs(means)) > 100:
        raise ValueError("annual expected returns must be finite fractions between -100 and 100")
    return means


class PortfolioOptimizer:
    def __init__(self, prices, source, request, *, calibrated=None, turnover_penalty=0.):
        prices = prices_at(prices, request.as_of)
        self.request = request
        self.assets = request.assets
        self.probabilities = None
        self.turnover_penalty = turnover_penalty
        if calibrated is None:
            universe = set(self.assets) | ({request.benchmark} if request.benchmark else set())
            returns, self.frequency, self.annual = prepare_returns(prices, universe, request.return_frequency)
            sample = returns.tail(request.estimation_window)
            selected = sample[self.assets]
            self.returns = selected.dropna()
            covariance, self.covariance_details = estimate_covariance(
                selected, request.covariance, request.rolling_window, request.covariance_span)
            self.means = expected_asset_returns(self.returns, self.assets, request.expected_returns, self.annual)
        else:
            self.returns, covariance, self.covariance_details, daily_mean, self.probabilities = calibrated
            sample = self.returns
            self.frequency, self.annual = "daily", 252
            self.means = daily_mean*self.annual
        self.covariance = covariance
        self.matrix = covariance.to_numpy() * self.annual
        self.variance_scale = max(float(np.diag(self.matrix).max()), 1e-12)
        self.constraints = FeasibleSet(self.assets, request.constraints)
        self.penalty_gradient = np.r_[np.zeros(len(self.assets)), np.full(self.constraints.size-len(self.assets), turnover_penalty/2)]
        self.initial = self.constraints.linear(np.zeros(self.constraints.size)).x
        equal = np.full(len(self.assets), 1 / len(self.assets))
        candidate = self.constraints.vector(equal)
        self.equal = candidate
        if self.constraints.violation(candidate) <= TOLERANCE:
            self.initial = candidate
        self.benchmark_sample = sample[request.benchmark].reindex(self.returns.index) if request.benchmark else None
        missing = len(sample) - len(self.returns)
        self.metadata = {"dataset_id": dataset_version(prices, source), "source": source,
                         "estimation_start": self.returns.index[0], "estimation_end": self.returns.index[-1],
                         "observations": len(self.returns), "annualization": self.annual,
                         "return_frequency": self.frequency, "covariance": self.covariance_details,
                         "expected_returns": request.expected_returns,
                         "expected_asset_returns": dict(zip(self.assets, self.means)),
                         "assumptions": ["Long-only, fully invested, periodic rebalancing without costs.",
                                         "Expected returns are annual arithmetic estimates.",
                                         "Minimum CVaR uses equally weighted one-period historical losses."],
                         "warnings": [*self.covariance_details["warnings"]]}
        if missing:
            self.metadata["warnings"].append(f"Excluded {missing} incomplete portfolio return rows.")
        if len(sample) < request.estimation_window:
            self.metadata["warnings"].append("The dataset provides fewer periods than the requested window.")

    def variance(self, weights):
        return float(weights @ self.matrix @ weights)

    def quadratic(self, aversion=0):
        matrix = self.matrix
        means = self.means
        if aversion:
            scale = max(aversion*self.variance_scale, np.max(np.abs(means)), 1e-12)
            return lambda w: ((aversion/2*self.variance(w) - means@w)/scale,
                              (aversion*(matrix@w)-means)/scale)
        return lambda w: (self.variance(w)/self.variance_scale, 2*(matrix@w)/self.variance_scale)

    def nonlinear(self, objective, starts, floor=None):
        feasible = self.constraints
        n = feasible.n
        bounds, constraints = feasible.nonlinear_constraints(floor)

        def evaluate(vector):
            value, gradient = objective(vector[:n])
            return value + self.penalty_gradient@vector, feasible.pad(gradient) + self.penalty_gradient

        results = [minimize(evaluate, start, jac=True, method="SLSQP", bounds=bounds,
                            constraints=constraints, options={"ftol": 1e-12, "maxiter": 500})
                   for start in starts]
        successful = [result for result in results if result.success and np.isfinite(result.fun)
                      and feasible.violation(result.x, floor) <= TOLERANCE]
        if not successful:
            raise ValueError(f"portfolio solver did not converge: {results[0].message}")
        return min(successful, key=lambda result: result.fun)

    def cvar(self):
        feasible = self.constraints
        sample = self.returns.to_numpy()
        probabilities = (np.full(len(sample), 1/len(sample)) if self.probabilities is None else self.probabilities)
        active = probabilities > 0
        sample = sample[active]
        observations = len(sample)
        alpha = 1-self.request.confidence
        # Variables are weights, optional turnover auxiliaries, the quantile, and excess losses.
        zeros = csr_matrix((observations, feasible.size-feasible.n))
        loss_rows = hstack([csr_matrix(-sample), zeros,
                            csr_matrix(-np.ones((observations, 1))), -eye(observations)])
        existing = hstack([csr_matrix(feasible.rows), csr_matrix((len(feasible.rows), observations+1))])
        budget = csr_matrix(np.r_[feasible.budget, np.zeros(observations+1)].reshape(1, -1))
        result = linprog(np.r_[self.penalty_gradient, 1, probabilities[active]/alpha],
                         A_ub=vstack([existing, loss_rows], format="csr"),
                         b_ub=np.r_[feasible.limits, np.zeros(observations)], A_eq=budget, b_eq=[1],
                         bounds=[*zip(feasible.lower, feasible.upper), (None, None), *[(0, None)]*observations],
                         method="highs")
        if not result.success:
            raise ValueError(f"CVaR solver did not converge: {result.message}")
        return result

    def risk_budget(self, weights):
        scaled = self.matrix / self.variance_scale
        marginal = scaled @ weights
        variance = float(weights @ marginal)
        if variance <= 1e-16:
            return None, None
        contributions = weights*marginal
        budget = contributions / variance
        jacobian = (np.diag(marginal) + weights[:, None]*scaled - np.outer(budget, 2*marginal))/variance
        return budget, jacobian

    def alternative_objective(self, method):
        if method == "risk_parity":
            def objective(weights):
                shares, jacobian = self.risk_budget(weights)
                if shares is None:
                    return 1e6, np.zeros_like(weights)
                error = shares - 1/len(weights)
                return float(error @ error), 2*jacobian.T @ error
        else:
            standalones = np.sqrt(np.diag(self.matrix).clip(min=0) / self.variance_scale)
            scaled = self.matrix / self.variance_scale

            def objective(weights):
                numerator = float(weights @ standalones)
                if numerator <= 1e-12:
                    return 1e6, np.zeros_like(weights)
                variance = self.variance(weights) / self.variance_scale
                # Minimizing inverse squared diversification avoids a singular denominator at a perfect hedge.
                return variance/numerator**2, 2*(scaled@weights - variance/numerator*standalones)/numerator**2
        return objective

    def allocation(self, vector, floor=None):
        if not np.isfinite(vector).all() or self.constraints.violation(vector, floor) > TOLERANCE:
            raise ValueError("solver returned an allocation outside constraint tolerance")
        weights = vector[:len(self.assets)].clip(min=0)
        weights /= weights.sum()
        if self.constraints.violation(self.constraints.vector(weights), floor) > TOLERANCE:
            raise ValueError("normalized allocation violates the requested constraints")
        weight_map = dict(zip(self.assets, map(float, weights)))
        risk = decompose(self.covariance, pd.Series(weight_map), self.annual)
        return {"weights": weight_map, "expected_return": float(self.means @ weights),
                "annualized_volatility": risk["annualized_volatility"]}, weights

    def frontier(self):
        minimum = self.nonlinear(self.quadratic(), [self.initial]).x
        low, _ = self.allocation(minimum)
        maximum = self.constraints.linear(-self.constraints.pad(self.means)).x
        high_return = self.means @ maximum[:len(self.assets)]
        points = [low]
        if high_return - low["expected_return"] <= 1e-9:
            return points
        previous = minimum
        for target in np.linspace(low["expected_return"], high_return, self.request.frontier_points)[1:]:
            floor = (self.means, float(target))
            # A convex combination supplies a feasible starting point for each increasing target.
            prior = self.means @ previous[:len(self.assets)]
            fraction = np.clip((target-prior)/(high_return-prior), 0, 1) if high_return > prior else 0.
            start = (1-fraction)*previous + fraction*maximum
            previous = self.nonlinear(self.quadratic(), [start], floor).x
            point, _ = self.allocation(previous, floor)
            points.append(point)
        return points

    def compare_benchmark(self, portfolio):
        if self.benchmark_sample is None:
            return None
        b = self.benchmark_sample.dropna()
        if len(b) < 2:
            self.metadata["warnings"].append("Insufficient aligned returns for benchmark comparison.")
            return None
        p = portfolio.loc[b.index]
        benchmark = benchmark_metrics(self.returns, p, b, self.annual, 0)
        self.metadata["warnings"].extend(benchmark["warnings"])
        bench_perf, port_perf = performance(b, self.annual, 0), performance(p, self.annual, 0)
        return {"ticker": self.request.benchmark, "observations": len(b),
                "benchmark_annualized_return": bench_perf["annualized_return"],
                "benchmark_annualized_volatility": bench_perf["realized_annualized_volatility"],
                "portfolio_annualized_return": port_perf["annualized_return"],
                "portfolio_annualized_volatility": port_perf["realized_annualized_volatility"],
                "tracking_error": benchmark["tracking_error"], "beta": benchmark["beta"]}

    def optimize(self, *, include_frontier=True):
        method = self.request.method
        feasible = self.constraints
        warnings = []
        status = "converged"
        budget_error = None
        if method == "equal_weight":
            if feasible.violation(self.equal) > TOLERANCE:
                raise ValueError("equal weights violate the requested portfolio constraints")
            vector = self.equal.copy()
            solver, status, message, iterations = "direct", "evaluated", "Exact uniform weights", 0
        elif method == "minimum_cvar":
            result = self.cvar()
            vector = result.x[:feasible.size]
            solver, status, message, iterations = "HiGHS", "optimal", result.message, result.nit
        else:
            solver = "SLSQP"
            starts = [self.initial]
            if method in ("risk_parity", "maximum_diversification"):
                objective = self.alternative_objective(method)
                if method == "risk_parity":
                    # Try feasible endpoints along each asset axis in addition to the central starting point.
                    for axis in np.eye(feasible.n):
                        endpoint = feasible.linear(-feasible.pad(axis)).x
                        starts.append(.5*(self.initial+endpoint))
            else:
                objective = self.quadratic(self.request.risk_aversion if method == "mean_variance" else 0)
            result = self.nonlinear(objective, starts)
            vector, message, iterations = result.x, result.message, result.nit
        allocation, weights = self.allocation(vector)
        portfolio = self.returns @ weights
        if self.probabilities is None:
            tails = estimate_tail(portfolio, self.request.confidence, 1, "historical")
            warnings.extend(tails["warnings"])
        else:
            active = self.probabilities > 0
            var, es = empirical_tail(-portfolio.to_numpy()[active], self.probabilities[active], 1-self.request.confidence)
            tails = {"var": var, "expected_shortfall": es}
            if (1-self.request.confidence)/(self.probabilities@self.probabilities) < 10:
                warnings.append("Fewer than ten effective tail observations.")
        if method == "minimum_cvar":
            objective_value = tails["expected_shortfall"]
        elif method == "mean_variance":
            objective_value = self.request.risk_aversion/2*self.variance(weights) - allocation["expected_return"]
        elif method == "risk_parity":
            shares, _ = self.risk_budget(weights)
            if shares is None:
                raise ValueError("risk parity is undefined at zero portfolio variance")
            errors = shares - 1/len(weights)
            objective_value = float(errors @ errors)
            budget_error = float(np.max(np.abs(errors)))
            if budget_error > 1e-4:
                warnings.append("Equal risk budgets were not attained under the selected constraints and covariance.")
        elif method == "maximum_diversification":
            if not allocation["annualized_volatility"]:
                raise ValueError("diversification ratio is undefined at zero portfolio variance")
            objective_value = -float(weights @ np.sqrt(np.diag(self.matrix).clip(min=0)) /
                                     allocation["annualized_volatility"])
        else:
            objective_value = self.variance(weights)
        groups = {}
        for ticker, weight in allocation["weights"].items():
            group = asset_class(ticker)
            groups[group] = groups.get(group, 0.) + weight
        benchmark = self.compare_benchmark(portfolio)
        return {**allocation, "method": method, "frontier": self.frontier() if include_frontier else [], "metadata": self.metadata,
                "diagnostics": {"solver": solver, "status": status, "message": str(message),
                                "iterations": int(iterations), "objective": objective_value,
                                "max_constraint_violation": feasible.violation(feasible.vector(weights)),
                                "max_risk_budget_error": budget_error, "warnings": warnings},
                "asset_class_exposure": groups, "turnover": feasible.turnover(weights),
                "historical_var": tails["var"], "historical_es": tails["expected_shortfall"],
                "confidence": self.request.confidence, "benchmark": benchmark}
