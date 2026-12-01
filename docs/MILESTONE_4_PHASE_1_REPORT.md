# Milestone 4 Phase 1 · Research design and hypotheses

The project and configured GitHub remote were verified from Milestone 3 `main` at `f6da1eb62c570c14827b8646be94f8756388a07d`. The release evidence covers 21 audited mathematical families, seven numerical fixtures, verified native builds and 222 backend and five frontend tests. Docker runtime is still unavailable in this environment. Process-local job storage and missing original data vintages were release limitations, rather than blockers for this design stage.

## Prespecified design

The study asks whether regime-conditioned covariance and portfolio allocation improve out-of-sample risk-adjusted performance and risk forecasting compared with conventional methods. The sole primary contrast pairs predictive-mixture minimum variance with rolling Ledoit–Wolf minimum variance on net Sharpe. Covariance forecast loss, tail forecast loss, the 25 bps adverse-cost case and hard versus weighted conditioning are secondary, with Holm adjustment. The design reports negative, null and inconclusive outcomes.

The inspected daily cache has 16 ETFs and 5,499 dated sessions. The primary universe uses 11 earlier-coverage ETFs. The extended design includes all 16. HYG availability constrains the model feature start to 2007-04-11. Training ends 2017-12-29, validation comprises 2018–2021, and 2022-01-03 through 2026-11-10 is a quarantined historical candidate only. Earlier platform work used dates in that range. A genuinely unseen or prospective partition is needed to substantiate a fresh confirmatory claim.

The [strategy specification](BENCHMARK_STRATEGIES.md) defines equal weight, static policy, fixed and rolling minimum variance, shrinkage and conventional risk parity, plus conditional variants and a contextual 60/40 comparison. The [experimental protocol](EXPERIMENTAL_PROTOCOL.md) uses delayed fills, drifted positions, the half-L1 turnover convention, a 10 bps primary cost, a capped 24-candidate validation search, forecast-loss selection, and prespecified ablations. The [statistical plan](STATISTICAL_EVALUATION_PLAN.md) describes all evaluation metrics, paired circular moving-block inference, tail-score validity and the economic Sharpe margin.

## Configuration and safeguards

The [metadata-only design manifest](../research/configs/m4-phase1-design-v1.json) binds `ds_9f1fbdd3cb0e`, split IDs, full data digest, settings, costs and seeds. Its canonical configuration SHA-256 is `e82b07ecdc6fc5b0b36a31d1e6563e7810fd50a299a837f7153debdabccf61ae`. The Pydantic records are recursively frozen and reject inconsistent versions, coverage, asset lists, costs and date boundaries. The Phase 1 guard checks recorded validation fit, feature, decision, fill and outcome dates, binds dataset and configuration hashes, and refuses every final-test execution request. The experiment record and duplicate-ID guard are in-memory design infrastructure. There is no reader or runner for this research protocol, no data refresh, no agent-facing entry point and no held-out results artifact.

Future integration will use Phase 9 trace identifiers and typed metadata. Final-test approval must be recorded separately from model configuration and tied to an immutable selected artifact under an independent reviewer. This is a procedural boundary. A local configuration cannot enforce data secrecy against someone with filesystem or existing analysis API access.

## Verification

- Baseline before changes: 222 backend and five frontend tests passed.
- Final: **254 backend tests passed**, including **32 research design tests** rerun separately. No failures or skips. The full run reported 996 existing dependency or numerical library warnings.
- Five frontend state tests and strict TypeScript passed. No frontend application source, existing numerical engines or API registrations changed.
- Coverage inspection used a dataset digest, provider coverage metadata and the date index. No experiment using the new protocol was executed and no locked-test strategy outcome was inspected. Existing regression tests exercised their established application fixtures and historical smoke requests.
- The [literature framework](RESEARCH_LITERATURE_FRAMEWORK.md) documents verified references and a cost citation that still requires full verification.

New files are the research schema and policy modules, one test module, the public JSON design and research-directory README, and the Phase 1 hypothesis, strategy, experiment, statistics, data, lock, literature and reporting documents. The existing Milestone 4 plan and development checklist were updated.

## Open research work

Phase 2 must separate storage, validate the actual session calendar and predecision eligibility, and propose a new genuinely unseen or prospective confirmatory interval. Authoritative historical publication times, early vendor vintages and realistic execution-cost estimates remain unavailable. The future experiment runner, durable ledger and agent integrations are outside this phase. Milestone 4 Phase 2 was not started.
