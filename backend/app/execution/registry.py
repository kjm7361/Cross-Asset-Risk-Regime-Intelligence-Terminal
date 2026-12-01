"""Quantitative contracts sourced directly from the validated FastAPI routes."""
from dataclasses import dataclass
from typing import get_type_hints

from fastapi.routing import APIRoute


@dataclass(frozen=True)
class Tool:
    ident: str
    route: APIRoute
    description: str

    @property
    def input_type(self):
        return next(value for key,value in get_type_hints(self.route.endpoint).items() if key != "return")

    def describe(self):
        return {
            "id": self.ident, "description": self.description, "model_version": "phase9-tools-v1",
            "input_schema": self.input_type.model_json_schema(),
            "output_schema": self.route.response_model.model_json_schema(),
            "validation": "The original endpoint validates inputs and outputs.",
            "assumptions": "Original numerical conventions and limitations are carried in the analytical result.",
            "provenance": "Dataset version and model metadata are returned by the analytical endpoint.",
            "errors": ["INVALID_TOOL_INPUT", "ANALYTICS_CAPACITY", "DATASET_CHANGED", "JOB_TIMEOUT", "CALCULATION_FAILED"],
        }


SPECS = {
    "market.transitions": ("/api/regime-risk/transitions", "Fit a point-in-time Gaussian HMM and forecast state probabilities."),
    "market.covariance": ("/api/risk/dashboard/dependencies", "Estimate covariance and the rolling dependence structure."),
    "portfolio.optimize": ("/api/portfolio/optimize", "Solve a constrained portfolio allocation."),
    "portfolio.frontier": ("/api/portfolio/efficient-frontier", "Calculate a constrained efficient frontier."),
    "risk.summary": ("/api/risk", "Calculate portfolio risk and exposure metrics."),
    "risk.backtest": ("/api/risk/backtest", "Evaluate chronological VaR forecasts."),
    "simulation.run": ("/api/simulation/run", "Run seeded portfolio Monte Carlo."),
    "regime.simulate": ("/api/regime-risk/simulate", "Run a seeded Markov switching comparison."),
    "regime.risk": ("/api/regime-risk/risk", "Calculate conditional regime-aware risk."),
    "regime.covariance": ("/api/regime-risk/covariance", "Estimate state and predictive mixture covariance."),
    "stress.compare": ("/api/stress/compare", "Evaluate multiple portfolios under historical and hypothetical shocks."),
    "stress.simulate": ("/api/stress/monte-carlo", "Run paired baseline and stressed scenarios."),
}


def registry(app):
    routes = {route.path:route for route in app.routes if isinstance(route, APIRoute) and "POST" in route.methods}
    # Newer FastAPI can keep included routers grouped until flattening the schema.
    if not all(path in routes for path,_ in SPECS.values()):
        for route in app.routes:
            original = getattr(route,"original_router",None)
            if original:
                routes.update({item.path:item for item in original.routes if isinstance(item,APIRoute) and "POST" in item.methods})
    return {ident:Tool(ident,routes[path],description) for ident,(path,description) in SPECS.items()}
