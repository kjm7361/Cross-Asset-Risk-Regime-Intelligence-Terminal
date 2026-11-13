# Cross-Asset Risk & Regime Intelligence Terminal

A research-oriented platform for studying cross-asset dependence, market states, and portfolio risk. Milestones 1 and 2 provide a working Next.js terminal, FastAPI quantitative engine, daily-data ingestion, Gaussian HMM model selection, filtered/predicted/smoothed probabilities, covariance estimators, PCA, and an interactive correlation network.

## Quick start

Requirements: Node 22+, Python 3.11+, and `uv`.

```bash
cd backend
uv sync --extra test
uv run uvicorn app.main:app --reload
```

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000`; API documentation is at `http://localhost:8000/docs`.

To fetch current public data, call `POST /api/data/refresh`. The operation requests daily observations from 2005 onward, writes a versioned local Parquet cache plus coverage metadata, and returns provider failures explicitly. The checked-in default remains a small deterministic sample of real month-end ETF adjusted closes. HMM fitting displays an unavailable state until at least 120 complete observations exist.

## Architecture

- `frontend/`: strict TypeScript Next.js App Router UI, ECharts, Framer Motion.
- `backend/`: FastAPI schemas, provider-aware data engine, validation, and quantitative calculations.
- `data/raw`: reserved for immutable provider payloads; `data/processed` contains ignored local caches.
- `docs/`: methodology, model, provenance, architecture, and paper-foundation notes.

## Tests and builds

```bash
cd backend && uv run pytest
cd frontend && npm run build
```

## Market-regime research

The regime endpoint fits 2–5 state full-covariance Gaussian HMM candidates on a chronological 75/25 train/validation split. Scalers and parameters use training observations only. Model selection uses validation log likelihood per observation. Filtered and one-step predicted probabilities are separated from smoothed hindsight probabilities; the API records the first date after which the selected model is decision-eligible.

The feature set uses SPY returns, trailing SPY volatility, trailing SPY–IEF correlation, and—when the FRED cache is present—the observed `BAMLH0A0HYM2` high-yield option-adjusted spread and `T10Y2Y` yield-curve slope. Without the macro cache, the API explicitly labels HYG-minus-LQD and IEF-minus-SHY as ETF proxy fallbacks. Expanding-window walk-forward estimates refit on configurable historical intervals and record each model's `trained_through` date.

Advanced portfolio optimization, stress testing, experiment persistence, and causal network analysis remain outside Milestone 2. ETF returns are proxies and are not equivalent to direct holdings. Yahoo availability and adjusted-price conventions can change and should be reviewed for publication-grade research.

## Research roadmap

1. Add GMM and Markov-switching comparison models.
2. Add portfolio optimization and risk decomposition.
3. Add durable asynchronous experiments with locked test sets and block-bootstrap intervals.
4. Add scenario sensitivity models, VaR backtests, and research exports.

