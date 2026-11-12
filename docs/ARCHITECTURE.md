# Architecture

The browser requests structured analytics from FastAPI; it never calculates or invents financial metrics. FastAPI loads the latest validated local Parquet cache or the bundled historical sample, computes returns and metrics, and responds with Pydantic-validated payloads. OpenAPI documents the contract.

Expensive model fitting will live behind durable experiment jobs in later milestones. PostgreSQL is reserved for experiment metadata and SQLite will remain the zero-configuration fallback. Raw provider observations, processed datasets, and synthetic scenarios remain physically and semantically separate.

