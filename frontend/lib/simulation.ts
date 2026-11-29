import type {CovarianceEstimator, OptimizationInput, OptimizationMethod} from "./api";

export const models = {gaussian: "Gaussian", student_t: "Student-t", bootstrap: "Historical bootstrap"} as const;
export type Model = keyof typeof models;
export type Expectations = OptimizationInput["expected_returns"];

export interface PortfolioSnapshot {
  weights: Record<string, number>;
  covariance: CovarianceEstimator;
  estimation_window: number;
  confidence?: number;
  expected_returns?: Expectations;
  method?: OptimizationMethod;
}

export interface SimulationInput {
  weights?: Record<string, number>;
  calibration_assets?: string[];
  optimizer?: {assets: string[]; method: OptimizationMethod; risk_aversion: number};
  model: Model;
  simulations: number;
  horizon: number;
  seed: number;
  notional: number;
  confidence: number;
  estimation_window: number;
  as_of?: string;
  covariance: CovarianceEstimator;
  expected_returns: Expectations;
  degrees_of_freedom: number;
  bootstrap_method: "independent" | "moving_block";
  block_length: number;
  strategy: "buy_and_hold" | "periodic";
  rebalance_interval?: number;
  loss_threshold: number;
}

export interface Estimate {
  estimate: number;
  standard_error: number | null;
  interval_95: [number, number] | null;
}

export interface Histogram { edges: number[]; counts: number[]; }
export type DistributionKey = "returns" | "losses" | "terminal_values" | "maximum_drawdown";

interface Metadata {
  dataset_id: string;
  source: string;
  estimation_start: string;
  estimation_end: string;
  observations: number;
  model: Model;
  seed: number;
  simulations: number;
  horizon: number;
  notional: number;
  confidence: number;
  weights: Record<string, number>;
  covariance_estimator: CovarianceEstimator | null;
  elapsed_ms: number;
  assumptions: string[];
  warnings: string[];
}

interface Metrics {
  mean_return: Estimate;
  median_return: Estimate;
  standard_deviation: number;
  var: Estimate;
  expected_shortfall: Estimate;
  monetary_var: number;
  monetary_expected_shortfall: number;
  loss_probability: Estimate;
  threshold_probability: Estimate;
  loss_threshold: number;
  median_terminal_value: number;
  skewness: number | null;
  excess_kurtosis: number | null;
  return_percentiles: Record<string, number>;
  terminal_value_percentiles: Record<string, number>;
  drawdown_percentiles: Record<string, number>;
}

export interface DistributionResult {
  metadata: Metadata;
  metrics: Metrics;
  distributions: Record<DistributionKey, Histogram>;
}

interface Tail {var: number; expected_shortfall: number}
export interface SimulationResult extends DistributionResult {
  sensitivity: Record<string, Tail>;
  convergence: Array<Tail & {simulations: number; var_interval_95: [number, number]; es_standard_error: number | null}>;
  paths: {
    days: number[];
    initial_value: number;
    fan_observations: number;
    percentiles: Record<"5" | "25" | "50" | "75" | "95", number[]>;
    sample_paths: number[][];
  };
}

export type Comparison = {models: Record<Model, DistributionResult>};

const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

async function post<T>(route: string, input: SimulationInput, signal: AbortSignal): Promise<T> {
  const response = await fetch(`${API}/api/simulation/${route}`, {
    method: "POST", signal, headers: {"Content-Type": "application/json"}, body: JSON.stringify(input),
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(error.detail?.message ?? error.detail?.[0]?.msg ?? `Simulation failed (${response.status})`);
  }
  return response.json();
}

export const runSimulation = (input: SimulationInput, signal: AbortSignal) => post<SimulationResult>("run", input, signal);
export const compareSimulations = (input: SimulationInput, signal: AbortSignal) => post<Comparison>("compare", input, signal);
