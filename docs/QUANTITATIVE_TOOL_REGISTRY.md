# Quantitative tool registry

Each entry in `GET /api/tools` is derived from the same typed Pydantic inputs and outputs as its synchronous FastAPI endpoint. It describes the calculation, original methodological assumptions, validation, execution errors and provenance. Execute by posting `operation`, `configuration` and optional `context` to the [job API](EXECUTION_TRACING.md). A successful result uses the numerical endpoint's original shape. Polling job status exposes tool schema version, timestamps and dataset identity separately.

| ID | Calculation |
| --- | --- |
| `market.transitions` | Point-in-time HMM and future state probabilities |
| `market.covariance` | Cross-asset covariance, correlation and rolling dependencies |
| `portfolio.optimize` | Constrained portfolio allocation |
| `portfolio.frontier` | Constrained efficient frontier |
| `risk.summary` | Portfolio risk, exposure and attribution |
| `risk.backtest` | Chronological VaR forecasts and exceptions |
| `simulation.run` | Seeded portfolio Monte Carlo |
| `regime.simulate` | Seeded Markov switching |
| `regime.risk` | Regime-conditioned portfolio risk |
| `regime.covariance` | Weighted state and predictive covariance |
| `stress.compare` | Historical and hypothetical stress comparison |
| `stress.simulate` | Baseline and stressed Monte Carlo |

The registry holds explicit references to supported computational routes. To add a future experiment tool, first expose a stateless typed numerical route, define its model and dataset identifiers and resource limits, then register it. Requests can be joined by their research context without introducing provider SDKs into quantitative engines.

The seven Phase 8 reference benchmarks and four critique cases remain public development fixtures. The registry exposes calculation endpoints only. Future held-out tasks and reference answers belong in separate controlled storage.

Phase 10 verifies the 12 tool identifiers and compares the simulation descriptor's input properties with OpenAPI. Agent orchestration, message acknowledgement and controlled grading remain proposed in the [multi-agent integration plan](MULTI_AGENT_INTEGRATION_PLAN.md).
