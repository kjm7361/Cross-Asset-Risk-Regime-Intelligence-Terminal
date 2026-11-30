import type {SimulationResult} from "./simulation";

export interface RegimeMetadata {
  dataset_id: string; model_version: string; decision_timestamp: string; training_start: string; training_end: string;
  estimation_start: string; estimation_end: string; elapsed_ms: number; probability_type: string;
  assumptions: string[]; warnings: string[]; filtered_probabilities: number[]; predicted_probabilities: number[];
}
export interface State {
  id: number; label: string; market_return: number; trailing_volatility: number; expected_duration: number | null;
}
export interface TransitionResult {
  metadata: RegimeMetadata; states: State[]; current_state: number; filtered: number[]; predicted: number[];
  transition_matrix: number[][]; selected_state: number; entropy: number; normalized_entropy: number;
  forecast: {horizon: number; probabilities: number[]; first_passage: number; entry_probability: number; remain_given_state: number; continuous_from_current: number}[];
  timeline: {date: string; state: number; filtered: number[]; predicted: number[]; smoothed: number[]}[];
}
export interface CovarianceModel {
  state: number | null; label: string; observations: number; effective_observations: number;
  mean: Record<string,number> | null; annualized_asset_volatility: Record<string,number> | null;
  covariance: Record<string,Record<string,number>> | null; correlation: Record<string,Record<string,number | null>> | null;
  diagnostics: {condition_number:number | null; adjustment:string | null; warnings:string[]} | null; warning: string | null;
}
export interface CovarianceResult {
  metadata: RegimeMetadata; states: CovarianceModel[]; unconditional: CovarianceModel; mixture: CovarianceModel;
  predictive_probabilities: number[];
}
export interface RegimeRisk {
  label: string; annualized_volatility: number; downside_deviation: number | null; benchmark_beta: number | null;
  mean_conditioned_drawdown: number | null; drawdown_95: number | null; historical_var: number | null; historical_es: number | null;
  gaussian_var: number; gaussian_es: number; effective_observations: number;
  effective_tail_observations: number | null; asset_class_weights: Record<string,number>;
  asset_class_risk: Record<string,number | null>; warnings: string[];
}
export interface RiskResult {metadata: RegimeMetadata; confidence: number; states: (RegimeRisk | null)[];
  unconditional: RegimeRisk; current: RegimeRisk | null; mixture: RegimeRisk | null}
export interface Allocation {
  weights: Record<string,number>; asset_class_weights: Record<string,number>; proposed_weights: Record<string,number>; weight_changes: Record<string,number> | null;
  turnover: number | null; transaction_cost_fraction: number | null; annualized_volatility: number;
  volatility_change: number | null; max_constraint_violation: number; solver: string; status: string;
  diagnostics: string; iterations: number; rules: string[];
}
export interface AllocationResult {metadata: RegimeMetadata; allocations: Record<string,Allocation | string>;
  filtered_probabilities: number[]; forecast_probabilities: number[]}
export interface SwitchingResult {
  metadata: RegimeMetadata; baseline: SimulationResult; switching: SimulationResult;
  initial_probabilities: number[]; transition_matrix: number[][]; states: State[];
  occupancy: number[][]; occupancy_histograms: number[][]; transition_counts: number[][]; transition_frequencies: (number | null)[][];
}
export interface StressResult {metadata: RegimeMetadata; baseline: RegimeRisk; scenarios: Record<string,RegimeRisk | string>; calm_to_stress_endpoint_probability:number | null}
export interface UncertaintyResult {
  metadata: RegimeMetadata; converged: boolean; iterations: number; likelihood_delta: number | null; normalized_entropy: number;
  transition_early: (number | null)[][]; transition_late: (number | null)[][]; transition_max_absolute_change: number | null;
  state_volatility_gaps: number[]; half_window_effective_observations: number[]; window_volatility_change: Record<string,number> | null;
}

const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
export async function regimeRequest<T>(path: string, body: unknown, signal: AbortSignal): Promise<T> {
  const response = await fetch(`${API}/api/regime-risk/${path}`, {
    signal, method: "POST", headers: {"Content-Type":"application/json"}, body: JSON.stringify(body),
  });
  if (!response.ok) {
    const error = await response.json().catch(()=>({}));
    throw new Error(error.detail?.message ?? error.detail?.[0]?.msg ?? `Regime risk request failed (${response.status})`);
  }
  return response.json();
}
