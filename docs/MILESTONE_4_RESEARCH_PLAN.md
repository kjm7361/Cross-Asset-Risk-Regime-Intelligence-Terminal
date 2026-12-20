# Milestone 4 research plan

**Central question:** Do regime-conditioned covariance estimation and portfolio allocation methods improve out-of-sample risk-adjusted performance and risk forecasting compared with conventional allocation methods across asset classes?

The primary confirmatory comparison is R3 predictive-mixture minimum variance against E rolling Ledoit–Wolf minimum variance, measured by the difference in paired net Sharpe ratios. An advantage remains an empirical question. Model complexity, turnover, transaction costs and state support can offset gains. The frozen specification and dataset coverage are recorded in the [machine-readable design](../research/configs/m4-phase1-design-v1.json).

- [Hypotheses](RESEARCH_HYPOTHESES.md) defines one primary outcome and four secondary contrasts.
- [Data protocol](RESEARCH_DATA_PROTOCOL.md) records the 16 ETFs, the primary 11, and the observed history and data limits.
- [Benchmark and candidate strategies](BENCHMARK_STRATEGIES.md) specifies the conventional comparators and six regime-aware strategies.
- [Experimental protocol](EXPERIMENTAL_PROTOCOL.md) fixes delayed fills, drifted holdings, costs, candidate search and ablations.
- [Statistical plan](STATISTICAL_EVALUATION_PLAN.md) fixes loss functions, dependence-aware inference, minimum sample sizes and economic significance.
- [Locked-test policy](LOCKED_TEST_POLICY.md) defines date boundaries and authorization. The historical candidate was previously visible. An independently held unseen or prospective sample is required before making a fresh confirmatory claim.
- [Literature framework](RESEARCH_LITERATURE_FRAMEWORK.md) links the supporting scholarship.
- [Phase 1 report](MILESTONE_4_PHASE_1_REPORT.md) documents implementation scope and verification.

Phase 2 prepared and physically separated the data. [Phase 3](MILESTONE_4_PHASE_3_REPORT.md) implemented the validation runner. Later phases will implement costs, statistical evaluation, ablations and the experiment laboratory. No locked experiment is part of Phase 1.

Future agents can explain versioned manifests, request allowed quantitative calculations, and critique completed authorized results. Preserve experiment and request/job links from Phase 9. The future registry must keep locked empirical returns and private agent-evaluation keys outside model selection tools. Milestones 6–8 remain separate proposed work. See the [multi-agent integration plan](MULTI_AGENT_INTEGRATION_PLAN.md).
