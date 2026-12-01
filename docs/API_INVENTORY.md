# API inventory

Open [Swagger UI](http://localhost:8000/docs), [ReDoc](http://localhost:8000/redoc), or the authoritative [OpenAPI JSON](http://localhost:8000/openapi.json) with the backend running. The OpenAPI component schemas define nested fields, defaults, bounds, and schema-derived example shapes in Swagger. Schema names below refer to that live document.

Examples are request bodies or query strings. Response illustrations list returned fields without implying numerical values. A 422 generally indicates invalid inputs, insufficient data, or an unavailable frequency. Analytical admission may return 503. Validation errors can use either FastAPI's field-error array or a structured model error. Refresh and cache operations mutate local state. Jobs and diagnostics are scoped to one backend process.

## Risk

Loss estimates are decimal fractions unless explicitly monetary. Risk horizons are measured in the selected return frequency. The backtest uses chronological, nonoverlapping forecasts.

| Route | Request schema | Required | Optional | Example request | Response schema and shape |
| --- | --- | --- | --- | --- | --- |
| `POST /api/risk` | PortfolioRequest | weights | confidence, as_of, horizon, return_frequency, covariance, tail_half_life, calibration_assets, estimation_window, rolling_window, covariance_span, risk_free_rate, notional, benchmark | `{"weights":{"SPY":0.6,"IEF":0.4}}` | 200 SummaryResponse · metadata, source, confidence, horizon_observations, losses_positive, metrics, risk_contributions, decomposition, covariance, tail, benchmark, drawdown, return_frequency, annualization_factor, estimation_observations, conventions |
| `POST /api/risk/var` | PortfolioRequest | weights | confidence, as_of, horizon, return_frequency, covariance, tail_half_life, calibration_assets, estimation_window, rolling_window, covariance_span, risk_free_rate, notional, benchmark | `{"weights":{"SPY":0.6,"IEF":0.4}}` | 200 TailResponse · metadata, source, confidence, horizon_observations, losses_positive, notional, estimates |
| `POST /api/risk/expected-shortfall` | PortfolioRequest | weights | confidence, as_of, horizon, return_frequency, covariance, tail_half_life, calibration_assets, estimation_window, rolling_window, covariance_span, risk_free_rate, notional, benchmark | `{"weights":{"SPY":0.6,"IEF":0.4}}` | 200 TailResponse · metadata, source, confidence, horizon_observations, losses_positive, notional, estimates |
| `POST /api/risk/contributions` | PortfolioRequest | weights | confidence, as_of, horizon, return_frequency, covariance, tail_half_life, calibration_assets, estimation_window, rolling_window, covariance_span, risk_free_rate, notional, benchmark | `{"weights":{"SPY":0.6,"IEF":0.4}}` | 200 ContributionResponse · metadata, source, confidence, horizon_observations, losses_positive, decomposition, covariance |
| `POST /api/risk/rolling` | PortfolioRequest | weights | confidence, as_of, horizon, return_frequency, covariance, tail_half_life, calibration_assets, estimation_window, rolling_window, covariance_span, risk_free_rate, notional, benchmark | `{"weights":{"SPY":0.6,"IEF":0.4}}` | 200 RollingResponse · metadata, source, confidence, horizon_observations, losses_positive, rolling |
| `POST /api/risk/drawdown` | PortfolioRequest | weights | confidence, as_of, horizon, return_frequency, covariance, tail_half_life, calibration_assets, estimation_window, rolling_window, covariance_span, risk_free_rate, notional, benchmark | `{"weights":{"SPY":0.6,"IEF":0.4}}` | 200 DrawdownResponse · metadata, source, confidence, horizon_observations, losses_positive, drawdown |
| `POST /api/risk/benchmark` | PortfolioRequest | weights | confidence, as_of, horizon, return_frequency, covariance, tail_half_life, calibration_assets, estimation_window, rolling_window, covariance_span, risk_free_rate, notional, benchmark | `{"weights":{"SPY":0.6,"IEF":0.4}}` | 200 BenchmarkResponse · metadata, source, confidence, horizon_observations, losses_positive, benchmark |
| `POST /api/risk/covariance-comparison` | PortfolioRequest | weights | confidence, as_of, horizon, return_frequency, covariance, tail_half_life, calibration_assets, estimation_window, rolling_window, covariance_span, risk_free_rate, notional, benchmark | `{"weights":{"SPY":0.6,"IEF":0.4}}` | 200 CovarianceComparison · metadata, source, confidence, horizon_observations, losses_positive, models |
| `POST /api/risk/sensitivity` | SensitivityRequest | weights, scenario | confidence, as_of, horizon, return_frequency, covariance, tail_half_life, calibration_assets, estimation_window, rolling_window, covariance_span, risk_free_rate, notional, benchmark | `{"weights":{"SPY":0.6,"IEF":0.4},"scenario":{"confidence":0.99}}` | 200 SensitivityResponse · metadata, source, confidence, horizon_observations, losses_positive, baseline, modified, difference, baseline_metadata, baseline_covariance, modified_covariance, modified_weights |
| `POST /api/risk/backtest` | VaRBacktestRequest | — | confidence, as_of, horizon, return_frequency, covariance, tail_half_life, weights, calibration_assets, forecast_from, weight_history, estimation_window, method | `{"weights":{"SPY":0.6,"IEF":0.4}}` | 200 BacktestResponse · metadata, source, confidence, horizon_observations, losses_positive, result, method, estimation_window |

## Portfolio

Long-only weights and constraints use decimal fractions. Expected returns and model volatility are annualized. Infeasible allocations return 422 and diagnostics accompany successful outputs.

| Route | Request schema | Required | Optional | Example request | Response schema and shape |
| --- | --- | --- | --- | --- | --- |
| `POST /api/portfolio/optimize` | OptimizationRequest | assets | as_of, method, estimation_window, return_frequency, covariance, rolling_window, covariance_span, risk_aversion, confidence, frontier_points, expected_returns, constraints, benchmark | `{"assets":["SPY","IEF"],"method":"minimum_variance"}` | 200 OptimizationResponse · weights, expected_return, annualized_volatility, frontier, metadata, method, diagnostics, asset_class_exposure, turnover, historical_var, historical_es, confidence, benchmark |
| `POST /api/portfolio/efficient-frontier` | OptimizationRequest | assets | as_of, method, estimation_window, return_frequency, covariance, rolling_window, covariance_span, risk_aversion, confidence, frontier_points, expected_returns, constraints, benchmark | `{"assets":["SPY","IEF"],"method":"minimum_variance"}` | 200 FrontierResponse · frontier, metadata |

## Simulation

Seeded daily compounding with configured portfolio rebalancing. Requires daily data and enough complete observations. Parameters and sampling limitations accompany the result.

| Route | Request schema | Required | Optional | Example request | Response schema and shape |
| --- | --- | --- | --- | --- | --- |
| `POST /api/simulation/run` | app__simulation__schemas__SimulationRequest | — | weights, calibration_assets, optimizer, simulations, horizon, seed, notional, estimation_window, as_of, confidence, model, covariance, rolling_window, covariance_span, expected_returns, degrees_of_freedom, bootstrap_method, block_length, strategy, rebalance_interval, loss_threshold | `{"weights":{"SPY":0.6,"IEF":0.4},"simulations":1000,"seed":42}` | 200 SimulationResponse · metadata, metrics, distributions, paths, sensitivity, convergence |
| `POST /api/simulation/compare` | app__simulation__schemas__SimulationRequest | — | weights, calibration_assets, optimizer, simulations, horizon, seed, notional, estimation_window, as_of, confidence, model, covariance, rolling_window, covariance_span, expected_returns, degrees_of_freedom, bootstrap_method, block_length, strategy, rebalance_interval, loss_threshold | `{"weights":{"SPY":0.6,"IEF":0.4},"simulations":1000,"seed":42}` | 200 app__simulation__schemas__ComparisonResponse · models |
| `POST /api/simulation/distributions` | app__simulation__schemas__SimulationRequest | — | weights, calibration_assets, optimizer, simulations, horizon, seed, notional, estimation_window, as_of, confidence, model, covariance, rolling_window, covariance_span, expected_returns, degrees_of_freedom, bootstrap_method, block_length, strategy, rebalance_interval, loss_threshold | `{"weights":{"SPY":0.6,"IEF":0.4},"simulations":1000,"seed":42}` | 200 DistributionResponse · metadata, metrics, distributions |
| `POST /api/simulation/paths` | app__simulation__schemas__SimulationRequest | — | weights, calibration_assets, optimizer, simulations, horizon, seed, notional, estimation_window, as_of, confidence, model, covariance, rolling_window, covariance_span, expected_returns, degrees_of_freedom, bootstrap_method, block_length, strategy, rebalance_interval, loss_threshold | `{"weights":{"SPY":0.6,"IEF":0.4},"simulations":1000,"seed":42}` | 200 PathResponse · metadata, paths |
| `POST /api/simulation/convergence` | app__simulation__schemas__SimulationRequest | — | weights, calibration_assets, optimizer, simulations, horizon, seed, notional, estimation_window, as_of, confidence, model, covariance, rolling_window, covariance_span, expected_returns, degrees_of_freedom, bootstrap_method, block_length, strategy, rebalance_interval, loss_threshold | `{"weights":{"SPY":0.6,"IEF":0.4},"simulations":1000,"seed":42}` | 200 ConvergenceResponse · metadata, convergence |

## Stress

Historical attribution uses observed paths. Hypothetical P&L, rate shocks in basis points, distribution stress and reverse roots have distinct assumptions. Scenario errors may be isolated in a comparison row.

| Route | Request schema | Required | Optional | Example request | Response schema and shape |
| --- | --- | --- | --- | --- | --- |
| `POST /api/stress/historical/coverage` | CoverageRequest | assets | benchmark, custom | `{"assets":["SPY","IEF"]}` | 200 CoverageResponse · metadata, scenarios, presets |
| `POST /api/stress/historical` | HistoricalRequest | portfolio, window | calibration | `{"portfolio":{"weights":{"SPY":0.6,"IEF":0.4}},"window":{"scenario":"covid_2020"}}` | 200 HistoricalResponse · metadata, coverage, return_fraction, monetary_pnl, maximum_drawdown, annualized_volatility, worst_daily_loss, recovery_duration, benchmark_return, relative_return, starting_regime, assets, path |
| `POST /api/stress/hypothetical` | HypotheticalRequest | portfolio, shock | calibration | `{"portfolio":{"weights":{"SPY":0.6,"IEF":0.4}},"shock":{"asset_shocks":{"SPY":-0.2}}}` | 200 ShockResponse · metadata, return_fraction, monetary_pnl, assets, direct_returns, factor_contributions, fit |
| `POST /api/stress/factors` | FactorRequest | portfolio, factors | calibration | `{"portfolio":{"weights":{"SPY":0.6,"IEF":0.4}},"factors":["equity"]}` | 200 FactorResponse · metadata, fit |
| `POST /api/stress/covariance` | CovarianceRequest | portfolio, dependence | calibration, mean_shocks | `{"portfolio":{"weights":{"SPY":0.6,"IEF":0.4}},"dependence":{"mode":"cross_asset_crowding","strength":0.3}}` | 200 app__stress__schemas__CovarianceResponse · metadata, baseline, stressed, annualized_volatility_change, var_change, es_change, estimation_start, estimation_end, observations |
| `POST /api/stress/reverse` | ReverseRequest | portfolio, target_loss, kind, exposure | calibration, lower, upper, durations | `{"portfolio":{"weights":{"SPY":0.6,"IEF":0.4}},"kind":"asset","exposure":"SPY","target_loss":0.1}` | 200 ReverseResponse · metadata, status, shock, loss, target, iterations, sensitivity, unit |
| `POST /api/stress/compare` | ComparisonRequest | portfolios, scenarios | calibration | `{"portfolios":[{"weights":{"SPY":0.6,"IEF":0.4}}],"scenarios":[{"name":"COVID-19","historical":{"scenario":"covid_2020"}}]}` | 200 app__stress__schemas__ComparisonResponse · metadata, rows |
| `POST /api/stress/monte-carlo` | StressedSimulationRequest | portfolio, dependence | calibration, mean_shocks, model, degrees_of_freedom, simulations, horizon, seed | `{"portfolio":{"weights":{"SPY":0.6,"IEF":0.4}},"dependence":{"mode":"cross_asset_crowding","strength":0.3},"simulations":1000}` | 200 StressedSimulationResponse · metadata, baseline, stressed |
| `GET /api/stress/saved` | — | — | — | `/api/stress/saved` | 200 array of SavedResponse · name, configuration, id, dataset_id, saved_at, resolved |
| `POST /api/stress/saved` | SavedRequest | name, configuration | — | `{"name":"COVID-19","configuration":{"portfolios":[{"weights":{"SPY":0.6,"IEF":0.4}}],"scenarios":[{"name":"COVID-19","historical":{"scenario":"covid_2020"}}]}}` | 201 SavedResponse · name, configuration, id, dataset_id, saved_at, resolved |
| `GET /api/stress/saved/{ident}` | — | ident | — | `/api/stress/saved/<id>` | 200 SavedResponse · name, configuration, id, dataset_id, saved_at, resolved |

## Regime Risk

Chronological HMM fit, calibrated conditional or predictive statistics, and optional persistent regime stress. Missing states are reported explicitly. Smoothed probabilities are diagnostic only.

| Route | Request schema | Required | Optional | Example request | Response schema and shape |
| --- | --- | --- | --- | --- | --- |
| `POST /api/regime-risk/transitions` | app__regime_risk__schemas__Calibration | assets | as_of, states, training_window, estimation_window, minimum_observations, seed, assignment, covariance, shrinkage, forecast_horizon, selected_state | `{"assets":["SPY","IEF"]}` | 200 TransitionResponse · metadata, states, current_state, filtered, predicted, transition_matrix, forecast, timeline, entropy, normalized_entropy, selected_state |
| `POST /api/regime-risk/covariance` | app__regime_risk__schemas__Calibration | assets | as_of, states, training_window, estimation_window, minimum_observations, seed, assignment, covariance, shrinkage, forecast_horizon, selected_state | `{"assets":["SPY","IEF"]}` | 200 app__regime_risk__schemas__CovarianceResponse · metadata, states, unconditional, mixture, predictive_probabilities |
| `POST /api/regime-risk/statistics` | app__regime_risk__schemas__Calibration | assets | as_of, states, training_window, estimation_window, minimum_observations, seed, assignment, covariance, shrinkage, forecast_horizon, selected_state | `{"assets":["SPY","IEF"]}` | 200 app__regime_risk__schemas__CovarianceResponse · metadata, states, unconditional, mixture, predictive_probabilities |
| `POST /api/regime-risk/risk` | RiskRequest | assets, weights | as_of, states, training_window, estimation_window, minimum_observations, seed, assignment, covariance, shrinkage, forecast_horizon, selected_state, confidence, benchmark | `{"assets":["SPY","IEF"],"weights":{"SPY":0.6,"IEF":0.4}}` | 200 RiskResponse · metadata, confidence, states, unconditional, current, mixture, predictive_probabilities |
| `POST /api/regime-risk/optimize` | AllocationRequest | assets | as_of, states, training_window, estimation_window, minimum_observations, seed, assignment, covariance, shrinkage, forecast_horizon, selected_state, method, confidence, risk_aversion, constraints, rolling_window, minimum_confidence, smoothing, turnover_penalty, transaction_cost_bps, minimum_rebalance_days, last_rebalanced, persistence | `{"assets":["SPY","IEF"]}` | 200 AllocationResponse · metadata, method, forecast_probabilities, confidence, filtered_probabilities, allocations |
| `POST /api/regime-risk/simulate` | app__regime_risk__schemas__SimulationRequest | assets, weights | as_of, states, training_window, estimation_window, minimum_observations, seed, assignment, covariance, shrinkage, forecast_horizon, selected_state, confidence, benchmark, model, degrees_of_freedom, simulations, horizon, simulation_seed, notional, strategy, rebalance_interval, initial_type, initial_probabilities, transition_matrix, dependence | `{"assets":["SPY","IEF"],"weights":{"SPY":0.6,"IEF":0.4}}` | 200 SimulationPair · metadata, baseline, switching, initial_probabilities, transition_matrix, occupancy, occupancy_histograms, transition_counts, transition_frequencies, states |
| `POST /api/regime-risk/stress` | StressRequest | assets, weights, dependence | as_of, states, training_window, estimation_window, minimum_observations, seed, assignment, covariance, shrinkage, forecast_horizon, selected_state, confidence, benchmark, persistent_days | `{"assets":["SPY","IEF"],"weights":{"SPY":0.6,"IEF":0.4},"dependence":{"mode":"cross_asset_crowding","strength":0.3}}` | 200 StressResponse · metadata, baseline, scenarios, calm_to_stress_endpoint_probability |
| `POST /api/regime-risk/uncertainty` | app__regime_risk__schemas__Calibration | assets | as_of, states, training_window, estimation_window, minimum_observations, seed, assignment, covariance, shrinkage, forecast_horizon, selected_state | `{"assets":["SPY","IEF"]}` | 200 UncertaintyResponse · metadata, converged, iterations, likelihood_delta, normalized_entropy, transition_early, transition_late, transition_max_absolute_change, half_window_effective_observations, window_volatility_change, state_volatility_gaps |

## Risk Dashboard

The history endpoint returns close-dated descriptive risk. The dependency endpoint uses the selected calibration universe. Dataset versions and estimation dates are present in both responses.

| Route | Request schema | Required | Optional | Example request | Response schema and shape |
| --- | --- | --- | --- | --- | --- |
| `POST /api/risk/dashboard/history` | HistoryRequest | weights | confidence, as_of, horizon, return_frequency, covariance, tail_half_life, calibration_assets, estimation_window, rolling_window, covariance_span, risk_free_rate, notional, benchmark, displayed_from, displayed_through | `{"weights":{"SPY":0.6,"IEF":0.4}}` | 200 HistoryResponse · metadata, rows, return_distribution, loss_distribution, horizon_observations, sensitivities, assets, display_start, display_end |
| `POST /api/risk/dashboard/dependencies` | DependencyRequest | assets | confidence, as_of, horizon, return_frequency, covariance, tail_half_life, estimation_window, rolling_window, covariance_span, displayed_from, displayed_through, pair | `{"assets":["SPY","IEF"]}` | 200 DependencyResponse · metadata, correlation, covariance, mean_pairwise_correlation, previous_mean_correlation, pair, rolling_correlation, network |

## Market Data

Source metadata identifies the schema-aware dataset hash, coverage and numerical runtime. Adjusted-close prices and descriptive dashboard statistics are separate from decision models. The bundled dataset supports monthly demonstrations.

| Route | Request schema | Required | Optional | Example request | Response schema and shape |
| --- | --- | --- | --- | --- | --- |
| `GET /api/health` | — | — | — | `/api/health` | 200 JSON · status |
| `GET /api/assets` | — | — | — | `/api/assets` | 200 array of Asset · ticker, name, asset_class |
| `GET /api/dashboard` | — | — | window, method | `/api/dashboard` | 200 Dashboard · dataset_id, source, source_kind, updated_at, date_start, date_end, metrics, normalized_prices, regime, correlation, observations, limitations |
| `POST /api/data/refresh` | — | — | — | `/api/data/refresh` | 200 JSON · dataset_id, rows, status |
| `POST /api/data/macro/refresh` | — | — | — | `/api/data/macro/refresh` | 200 JSON · dataset_id, series, observations, retrieved_at |
| `GET /api/datasets/current` | — | — | — | `/api/datasets/current` | 200 DatasetMetadata · dataset_id, dataset_sha256, hash_scheme, software, source, updated_at, coverage, model_universe, common_start, common_end, common_observations, adjustment, missing_policy |

## Regimes

Gaussian HMM selection uses conditional validation likelihood. Vintage-limited macro inputs can appear in descriptive HMM diagnostics. The expanding walk-forward endpoint uses ETF proxy features and returns dated training cutoffs.

| Route | Request schema | Required | Optional | Example request | Response schema and shape |
| --- | --- | --- | --- | --- | --- |
| `GET /api/regimes/hmm` | — | — | seed, train_fraction | `/api/regimes/hmm` | 200 JSON · selected_states, candidates, transition_matrix, timeline, train_end, validation_end, dataset_id |
| `GET /api/regimes/walk-forward` | — | — | states, minimum_train, refit_interval, seed | `/api/regimes/walk-forward` | 200 JSON · timeline, refit_interval, method, dataset_id |

## Dependencies

Complete-case covariance and standardized PCA use periodic returns. The rolling covariance and correlation network operate on available pairs. Correlations are descriptive.

| Route | Request schema | Required | Optional | Example request | Response schema and shape |
| --- | --- | --- | --- | --- | --- |
| `GET /api/dependencies/covariance` | — | — | method, window | `/api/dependencies/covariance` | 200 JSON · method, assets, matrix, dataset_id |
| `GET /api/dependencies/covariance/rolling` | — | — | asset_a, asset_b, window | `/api/dependencies/covariance/rolling` | 200 JSON · asset_a, asset_b, series, dataset_id |
| `GET /api/dependencies/pca` | — | — | window | `/api/dependencies/pca` | 200 JSON · assets, explained_variance_ratio, eigenvalues, loadings, dataset_id |
| `GET /api/dependencies/network` | — | — | window, threshold, method, as_of | `/api/dependencies/network?window=60&threshold=0.4` | 200 JSON · nodes, edges, statistics, as_of, dataset_id, warning |

## Execution

Validated numerical tools run on a bounded worker pool. Request and job IDs link events. Unknown or expired jobs return 404, pending results 409, invalid configurations 422, and saturated admissions 503. Cancellation is asynchronous for running work.

| Route | Request schema | Required | Optional | Example request | Response schema and shape |
| --- | --- | --- | --- | --- | --- |
| `GET /api/tools` | — | — | — | `/api/tools` | 200 JSON · items with id, input_schema, output_schema, errors and provenance |
| `POST /api/jobs` | JobInput | operation, configuration | context | `{"operation":"risk.summary","configuration":{"weights":{"SPY":0.6,"IEF":0.4}}}` | 202 JobStatus · id, operation, configuration, context, status, submitted_at, queued_at, started_at, completed_at, execution_ms, queue_ms, cache_status, parent_request_id, error, result_reference, dataset_id, model_version, cancel_requested, deadline_exceeded |
| `GET /api/jobs` | — | — | limit | `/api/jobs` | 200 array of JobStatus · id, operation, configuration, context, status, submitted_at, queued_at, started_at, completed_at, execution_ms, queue_ms, cache_status, parent_request_id, error, result_reference, dataset_id, model_version, cancel_requested, deadline_exceeded |
| `GET /api/jobs/{ident}` | — | ident | — | `/api/jobs/<id>` | 200 JobStatus · id, operation, configuration, context, status, submitted_at, queued_at, started_at, completed_at, execution_ms, queue_ms, cache_status, parent_request_id, error, result_reference, dataset_id, model_version, cancel_requested, deadline_exceeded |
| `GET /api/jobs/{ident}/result` | — | ident | — | `/api/jobs/<id>/result` | 200 JSON · original typed numerical response from the selected tool |
| `POST /api/jobs/{ident}/cancel` | — | ident | — | `/api/jobs/<id>/cancel` | 200 JobStatus · id, operation, configuration, context, status, submitted_at, queued_at, started_at, completed_at, execution_ms, queue_ms, cache_status, parent_request_id, error, result_reference, dataset_id, model_version, cancel_requested, deadline_exceeded |
| `GET /api/execution/diagnostics` | — | — | — | `/api/execution/diagnostics` | 200 JSON · storage, cache, prices, hmm, matrices, events |
| `DELETE /api/execution/cache` | — | — | — | `/api/execution/cache` | 200 JSON · status=cleared |
