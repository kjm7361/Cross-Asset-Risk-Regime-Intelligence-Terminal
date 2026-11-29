# Milestone 3 Phase 3 · Quantitative Risk Engine

**Status: open.** The risk backend and manual Portfolio Laboratory passed verification. The checkout and the only remote branch, `main`, were based on Milestone 2 commit `c8d3961`. The working tree contained partial risk code, and the navigation contained a disabled Portfolio Laboratory entry. The completed optimizer and its laboratory workflow were unavailable, so the acceptance check for passing optimized weights to risk remains open. The checked-out project had no development checklist file. [Development checklist](DEVELOPMENT_CHECKLIST.md)

## Delivered calculations

| Area | Implementation |
| --- | --- |
| Performance and volatility | Periodic and daily realized volatility when daily data are available, annualized realized and modeled volatility, annualized compounded return, rolling volatility, downside deviation, Sharpe, Sortino, Calmar, worst and rolling drawdown, peak/trough/recovery dates and durations |
| Benchmark risk | Ticker or target-weight portfolio benchmark, portfolio and asset beta, annualized excess-return alpha, tracking error, information ratio, benchmark correlation, systematic and residual variance |
| VaR | Historical inverse CDF, Gaussian fitted to compounded horizon losses, Cornish–Fisher using adjusted sample moments, and exponentially weighted historical quantiles |
| Expected shortfall | Historical and weighted integrated upper-tail mass, plus analytical normal ES. Decimal portfolio fractions and monetary losses are returned at 90%, 95%, 97.5%, and 99% confidence. |
| Contributions | Marginal, component, and fractional volatility contributions, signed class aggregation, diversification ratio, HHI, and effective holdings |
| Covariance | Reused sample, EWMA, and Ledoit–Wolf estimators with a full trailing sample window for rolling covariance. Finite, symmetry, rank, PSD, and conditioning diagnostics accompany the modeled risk. Roundoff-scale eigenvalue clipping is reported when used. |
| VaR backtesting | Chronological nonoverlapping forecast periods, date-stamped information sets, realized losses, exceptions, expected and observed frequencies, Kupiec coverage, Christoffersen independence, and conditional coverage |
| Sensitivity | Baseline, adjusted, and difference values for portfolio/covariance choices, confidence, window, concentration, and volatility shocks. Diagonal covariance congruence preserves PSD. |

The existing data pipeline provides versioned adjusted prices. Complete-date estimation preserves missing-return gaps for rolling and horizon calculations. Dated backtests use weights available by the prior close and distinguish fixed-weight hypothetical results from a historical-weight replay. The formulas, sign conventions, assumptions, availability rules, and limitations are documented per metric. [Mathematical models](MATHEMATICAL_MODELS.md)

## API

All entries are `POST` routes with Pydantic request and response models. Each successful response includes dataset ID, data source, UTC calculation time, estimation dates and counts, return frequency, horizon, confidence, covariance estimator where applicable, assumptions, and warnings.

| Route | Primary output |
| --- | --- |
| `/api/risk` | Integrated portfolio summary |
| `/api/risk/var` | Four VaR methods with percentage fractions and monetary amounts |
| `/api/risk/expected-shortfall` | Three ES methods and matching VaR thresholds |
| `/api/risk/contributions` | Asset and class risk decomposition with covariance diagnostics |
| `/api/risk/rolling` | Rolling volatility and rolling maximum drawdown |
| `/api/risk/drawdown` | Drawdown path and worst drawdown event |
| `/api/risk/benchmark` | Benchmark and asset exposures on the aligned sample |
| `/api/risk/backtest` | Forecasts, exceptions, and likelihood-ratio tests |
| `/api/risk/sensitivity` | Baseline, modified values and differences |
| `/api/risk/covariance-comparison` | Modeled risk under four estimators and any unavailability reasons |

## Portfolio Laboratory

The existing navigation opens a minimal view using the terminal's dark theme. It accepts a ticker and percentage per line, a covariance estimator, an estimation window, and an optional benchmark ticker. Valid changes trigger a debounced request with cancellation of superseded calculations. The view shows volatility, annualized return, drawdown, historical VaR and ES, Sharpe, beta, signed risk allocation, and data provenance. The reusable `getPortfolioRisk` client accepts weight maps for a future optimizer handoff in the intended branch.

In a headless Chrome session against the production frontend and live local API, annualized volatility moved from **9.23%** for 60/40 SPY/IEF with a 60-period sample, to **11.17%** after changing weights to 75/25, to **10.08%** after selecting Ledoit–Wolf, to **10.66%** after extending the window to 120 periods. Each matched the API. The browser also verified weight-validation feedback, server errors for an unknown ticker, and recovery with valid inputs.

## Historical example

Dataset `ds_d899a3c8b3de` was the local Yahoo Finance adjusted-close cache. The descriptive sample contained 252 daily portfolio returns from 2025-11-10 through 2026-11-10. Target weights were 60% SPY and 40% IEF, benchmark SPY, risk-free rate 0%, confidence 97.5%, horizon five trading observations, and notional USD 1 million.

| Metric | Result |
| --- | ---: |
| Daily realized volatility | 0.5674% |
| Annualized modeled volatility, sample | 9.0072% |
| Annualized modeled volatility, rolling 20 | 12.8655% |
| Annualized modeled volatility, EWMA | 9.7977% |
| Annualized modeled volatility, Ledoit–Wolf | 8.9137% |
| Annualized compounded return | 6.7708% |
| Maximum drawdown | −6.0026% |
| Sharpe / Sortino / Calmar | 0.7723 / 1.1057 / 1.1280 |
| SPY beta / annualized tracking error | 0.6407 / 5.3005% |
| Share of sample covariance risk, SPY / IEF | 89.29% / 10.71% |

| Loss model | Five-period VaR | Five-period ES |
| --- | ---: | ---: |
| Historical | 1.9254% · $19,253.76 | 2.1740% · $21,740.39 |
| Gaussian | 2.0953% · $20,953.16 | 2.5237% · $25,237.11 |
| Cornish–Fisher | 1.9003% · $19,002.78 | Unavailable |
| Exponentially weighted historical | 1.8029% · $18,029.36 | 2.3046% · $23,046.40 |

The tail models fit 248 overlapping five-period losses. A sensitivity run with Ledoit–Wolf and a 20% SPY volatility increase raised annualized modeled volatility by 1.4921 percentage points and historical VaR by $3,556.91. The fixed-weight historical VaR backtest scored 1,049 nonoverlapping five-period forecasts. It observed 34 exceptions (3.2412%) against 26.225 expected (2.5%). Kupiec, Christoffersen independence, and conditional coverage p-values were 0.1412, 0.1186, and 0.1002. These numbers describe this dataset and specification.

## Verification

| Check | Result |
| --- | --- |
| Complete backend suite, local historical cache | 58 passed, 1,049 warnings |
| Complete backend suite, bundled monthly fallback | 58 passed, 1,049 warnings |
| Targeted quantitative and risk API suite | 48 passed, 3 warnings |
| All ten risk endpoints on cached daily data | HTTP 200 for each |
| Historical risk, optimizer-free browser path | Passed against the production UI and live local API |
| Strict TypeScript | `tsc --noEmit --strict --incremental false` passed |
| Production frontend | `npm run build` passed with Next.js 15.5.29 |
| Available Milestone 1 and 2 behavior | Backend dashboard, dataset, dependency, HMM, correlation and walk-forward regression tests passed |
| Leakage | Four estimators passed real-price perturbation and prefix checks. Further tests changed a realized horizon's prices and availability without changing its prior VaR. |
| Diff hygiene | `git diff --check` passed |

Warnings came from Starlette TestClient, pandas and hmmlearn compatibility with the installed dependencies, and joblib's physical-core detection in the sandbox. The analytical tests cover empirical quantiles, normal ES, Cornish–Fisher, signed contribution identities, drawdown and duration, covariance models, benchmark decomposition, likelihood ratios and zero exceptions, annualization, short samples, extreme concentration, monetary conversion, and missing observations.

## Files

- **New numerical modules** — `backend/app/risk/{__init__,inputs,performance,benchmark,tail,covariance,backtest,sensitivity}.py`.
- **New backend integration** — `backend/app/risk/{schemas,service,routes}.py` and `backend/tests/test_phase3_risk.py`.
- **Modified backend** — `backend/app/{analytics,main,schemas}.py` and `backend/tests/{test_api,test_quant}.py`.
- **New frontend** — `frontend/components/portfolio-laboratory.tsx`.
- **Modified frontend** — `frontend/components/{sidebar,workspace}.tsx`, `frontend/lib/api.ts`, and `frontend/app/globals.css`.
- **Documentation** — Updated `README.md` and `docs/MATHEMATICAL_MODELS.md`. Added this report and `docs/DEVELOPMENT_CHECKLIST.md`.

## Limitations and remaining acceptance work

- The provider cache uses adjusted-close history that can be revised. Historical-weight inputs should come from archived decisions. Date-based decisions represent availability by close, and the replay omits execution costs and slippage.
- Sparse tails, model misspecification, and extreme moments limit inference. Horizon estimation can use overlapping losses, while backtest scoring uses nonoverlapping realized horizons. Market and forecast error dependence can still affect asymptotic likelihood-ratio p-values.
- The bundled dataset contains monthly observations and cannot supply daily volatility or a long VaR backtest. The source trading calendar bounds missing-day detection. Descriptive drawdown duration counts usable observations.
- Resolve the remaining acceptance item by locating the completed Phase 1 and 2 checkout, wiring its optimizer result to the existing risk-summary client, and verifying optimized weights, covariance and window updates through that workflow. Phase 4 and the full Risk Intelligence Dashboard are outside this delivery.
