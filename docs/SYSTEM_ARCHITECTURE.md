# System architecture

This is a single-server quantitative research terminal. FastAPI validates requests and preserves typed model outputs. pandas handles time and asset labels, NumPy and SciPy handle arrays and solvers, scikit-learn provides shrinkage and PCA, and hmmlearn fits Gaussian emissions. Next.js and React organize the original ECharts workspaces. The application uses a local file cache and a bounded execution pool, which fit the measured interactive workloads and their reproducibility requirements.

## Data to interface

```mermaid
flowchart LR
    Y[Yahoo adjusted closes] --> P[Versioned Parquet cache]
    F[FRED observations] --> P
    B[Bundled monthly ETF sample] --> D[Data engine]
    P --> D
    D --> A[FastAPI quantitative routes]
    A --> C[Typed TypeScript API clients]
    C --> U[Next.js workspaces]
    U --> E[Research JSON and CSV]
```

## Quantitative dependencies

```mermaid
flowchart LR
    D[Historical observations and cutoff] --> R[Aligned periodic returns]
    R --> C[Covariance, PCA and correlation]
    R --> H[HMM regime estimation]
    C --> O[Constrained portfolio optimization]
    H --> M[Conditional moments and transition forecasts]
    M --> O
    R --> K[Portfolio risk and backtesting]
    O --> K
    M --> K
    K --> S[Simulation and stress analytics]
    M --> S
```

Return frequency and lookback belong to each calculation. A risk horizon counts observations in that frequency. VaR backtests associate forecasts with subsequent returns. Regime displays distinguish filtered and predicted probabilities from retrospective smoothed values. See [Mathematical models](MATHEMATICAL_MODELS.md) and the [validation matrix](MATHEMATICAL_VALIDATION_MATRIX.md).

## Analytical execution

```mermaid
flowchart LR
    R[API request and request ID] --> V[Input validation]
    V --> J{Execution mode}
    J -->|Direct| E[Existing typed engine]
    J -->|Job| Q[Bounded queue]
    Q --> C{Exact cache key}
    C -->|Miss| E
    C -->|Hit or shared| S[Structured result]
    E --> S
    Q --> T[Execution trace]
    S --> T
```

Caches bind dataset identity and validated inputs, including timestamps and random seeds. A cache hit returns the original calculation result. Observation and delivery timestamps in an export describe different events. A queued job can cancel before execution. Running native calculations retain admission capacity until they stop. Local SQLite stores explicitly saved stress scenarios. Jobs and analytical caches remain process-local. See [Execution tracing](EXECUTION_TRACING.md) and [API inventory](API_INVENTORY.md).

## Proposed agent integration

```mermaid
flowchart LR
    Q[Research question] --> O[Future orchestrator]
    O --> S[Specialist solvers]
    S --> T[Current quantitative tool registry]
    T --> E[Typed numerical engines]
    E --> C[Future critic]
    C -->|Revision| S
    C --> J[Future judge]
    J --> R[Evidence-linked research output]
```

Only the registry, quantitative engines and execution context exist today. The proposed evaluation architecture is described in the [Multi-agent integration plan](MULTI_AGENT_INTEGRATION_PLAN.md).
