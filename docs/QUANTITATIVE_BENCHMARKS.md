# Deterministic quantitative reference benchmarks

The public development fixture set is `backend/tests/benchmarks/quantitative_reference.json`. Run `cd backend && .venv/bin/python -m pytest -q tests/test_quantitative_audit.py -k reference_fixture`. Each case specifies the task, inputs, constraints, independent expected result, absolute tolerance, derivation and a diagnostic example of an incorrect answer.

| Fixture | Reference |
| --- | --- |
| GMV-2 | Two-asset stationary minimum with 10.52631579% in asset one |
| NORMAL-95 | Analytical normal VaR and ES with a positive-loss convention |
| DISCRETE-95 | Weighted inverse CDF and fractional tail mass |
| MIX-COV | Total expectation and within/between component variance |
| MARKOV-HIT | Terminal occupation of 28% and first visit of 36% |
| GAP-RETURN | Missing session breaks both adjoining returns |
| DRAWDOWN-4 | 28% peak-to-trough loss and unobserved recovery |

The fixture set is for development and must be treated as public. Controlled future evaluation requires independently generated held-out queries and answer keys outside the repository. Deliver only questions and stated assumptions to evaluated agents. Score exact provenance and methodological flags separately from numeric accuracy. For example, an otherwise numerically plausible answer fails a chronology check if it uses observations after a decision. A reported annualized volatility fails if it multiplies daily volatility by 252 rather than √252. Constraint errors include weights that sum to a value other than one. Avoid inferring causation or investment suitability from these scores.

The test suite also includes independent latent-path likelihood and smoothing enumeration, PCA reconstruction, Euler finite differences, shared-universe shrinkage, and seeded Monte Carlo tail accuracy. These are deterministic software checks. They do not establish statistical power on trading data or certify outputs outside their stated assumptions.

The final acceptance review added four machine-readable critique cases under `methodology_fixtures`: incorrect annualization, future-information leakage, an invalid allocation budget, and unsupported causal inference. Each provides a candidate output and an expected rejection code. The audited numerical fixtures also retain deliberately incorrect variants for the VaR sign and predictive covariance. A contract test checks case identifiers, partition, provenance fields and the independent arithmetic and date-order expectations. These cases are public development material.

For the Phase 10 rerun, execute all backend tests and run `pytest -q tests/test_quantitative_audit.py -k reference_fixture` separately. The release workflows consume no held-out tasks and do not modify the public fixture answer keys.
