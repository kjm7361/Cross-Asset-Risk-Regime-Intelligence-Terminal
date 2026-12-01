# Proposed multi-agent research integration

This is a proposal for Milestones 6–8 informed by research interests in LLM-agent evaluation with Professor Yubai Yuan. It describes prospective work and conveys no faculty approval. The current release contains typed analytical tools and traces. Agent services, provider integrations and experimental evidence remain planned.

## Research workflow

1. A future orchestrator records the research question, dataset checkpoint, admissible model assumptions, tool budget and experiment ID.
2. Market Regime, Portfolio Optimization, Quantitative Risk, Monte Carlo, and Stress Testing solver roles submit validated numerical jobs. A tool call references an experiment, agent role, parent message, correlation ID and attempt.
3. The critic checks cutoff alignment, input constraints, units and unsupported conclusions. It cites numerical evidence and can request a bounded, logged revision.
4. The judge evaluates the final output with a prespecified rubric. The orchestrator assembles the research answer with numerical evidence, caveats and trace references.

The existing `GET /api/tools` contract supplies input and output schemas. `POST /api/jobs` supports contextual identifiers and structured errors. The server records receipt, queue and execution times and parent request links. Future clients will be responsible for tool-result acknowledgement, message delivery, solver deliberation, critic and judge timings, token accounting and end-to-end experiment latency. Production research would require durable tracing and job storage plus authentication and isolation.

## Evaluation protocol

Compare a single model, a single model with tools, solver–critic, solver–critic–judge, and specialist configurations. Lock prompt versions, model versions, timeouts, tool calls, data version, repetition count and scoring before evaluating. Record numerical accuracy, violations of portfolio constraints, unsupported claims, correction rates, latency, tool counts, retries, token consumption, costs and failure categories. Use matched trials and architecture ablations. Treat judge scores as a separate measurement from deterministic validation.

The seven public quantitative benchmarks and four critique fixtures are development resources. Generate and version held-out tasks separately, with access-controlled answer keys. Release only prompts and allowed market data to evaluated systems. Keep grading services separate from the analytical tool registry and collect final evaluations under blinded case IDs. See [Quantitative benchmarks](QUANTITATIVE_BENCHMARKS.md) and [tool contracts](QUANTITATIVE_TOOL_REGISTRY.md).
