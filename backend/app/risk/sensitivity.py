from .schemas import PortfolioRequest
from .service import PortfolioSnapshot, TAIL_ASSUMPTIONS


def sensitivity(prices, source, request):
    settings = request.model_dump(exclude={"scenario"})
    scenario = request.scenario
    overrides = scenario.model_dump(exclude_none=True, include={"weights", "covariance", "confidence", "estimation_window"})
    modified = {**settings, **overrides}
    if scenario.concentration_power != 1:
        weights = {ticker: weight ** scenario.concentration_power for ticker, weight in modified["weights"].items()}
        total = sum(weights.values())
        modified["weights"] = {ticker: weight / total for ticker, weight in weights.items()}

    def calculate(snapshot):
        components, covariance = snapshot.covariance()
        tail = snapshot.tail(("historical", "gaussian"))
        warnings = covariance["warnings"] + [warning for estimate in tail.values() for warning in estimate["warnings"]]
        values = {"annualized_volatility": components["annualized_volatility"], "hhi": components["hhi"]}
        for method, estimate in tail.items():
            values.update({f"{method}_var": estimate["var"],
                           f"{method}_es": estimate["expected_shortfall"],
                           f"monetary_{method}_var": estimate["monetary_var"]})
        return values, covariance, warnings

    baseline = PortfolioSnapshot(prices, source, PortfolioRequest(**settings))
    adjusted = PortfolioSnapshot(prices, source, PortfolioRequest(**modified), scenario.volatility_multipliers)
    original, original_cov, original_warnings = calculate(baseline)
    changed, changed_cov, changed_warnings = calculate(adjusted)
    assumptions = {**TAIL_ASSUMPTIONS,
                   "scenario": "Concentration raises weights to a power then renormalizes. Volatility shocks scale centered returns, inducing covariance DΣD. Covariance choice changes modeled volatility only.",
                   "scenario_inputs": scenario.model_dump(exclude_none=True)}
    base_meta = baseline.response(original_warnings, TAIL_ASSUMPTIONS, baseline.settings.covariance)["metadata"]
    return adjusted.response(changed_warnings, assumptions, adjusted.settings.covariance,
                             baseline=original, modified=changed,
                             difference={key: changed[key] - value for key, value in original.items()},
                             baseline_metadata=base_meta, baseline_covariance=original_cov,
                             modified_covariance=changed_cov, modified_weights=modified["weights"])
