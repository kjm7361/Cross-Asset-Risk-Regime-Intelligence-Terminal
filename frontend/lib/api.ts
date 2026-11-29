import type {CovarianceResult,Dashboard,HMMResult,NetworkResult,PCAResult} from "./types";
const API=process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
export async function getDashboard():Promise<Dashboard>{
 const r=await fetch(`${API}/api/dashboard`,{cache:"no-store"});
 if(!r.ok) throw new Error(`Analytics API unavailable (${r.status})`);
 return r.json();
}
async function request<T>(path:string):Promise<T>{const r=await fetch(`${API}${path}`,{cache:"no-store"});if(!r.ok){const x=await r.json().catch(()=>({}));throw new Error(x.detail?.message??`Request failed (${r.status})`)}return r.json()}
export const getRegimes=(seed=42)=>request<HMMResult>(`/api/regimes/hmm?seed=${seed}`);
export const getNetwork=(window=60,threshold=.4,method="pearson",asOf="")=>request<NetworkResult>(`/api/dependencies/network?window=${window}&threshold=${threshold}&method=${method}${asOf?`&as_of=${asOf}`:""}`);
export const getPCA=(window=252)=>request<PCAResult>(`/api/dependencies/pca?window=${window}`);
export const getCovariance=(method="sample",window=252)=>request<CovarianceResult>(`/api/dependencies/covariance?method=${method}&window=${window}`);

export type CovarianceEstimator = "sample" | "rolling" | "ewma" | "ledoit_wolf";

export interface PortfolioRiskInput {
  weights: Record<string, number>;
  calibration_assets?: string[];
  covariance: CovarianceEstimator;
  estimation_window: number;
  benchmark?: string;
  confidence?: number;
}

export interface PortfolioRiskSummary {
  metadata: {
    dataset_id: string;
    source: string;
    estimation_start: string;
    estimation_end: string;
    observations: number;
    return_frequency: string;
    warnings: string[];
  };
  metrics: {
    annualized_volatility: number;
    annualized_return: number;
    max_drawdown: number;
    historical_var: number | null;
    historical_es: number | null;
    sharpe_ratio: number | null;
    beta: number | null;
  };
  confidence: number;
  risk_contributions: Record<string, {weight: number; percent: number | null}>;
}

export async function getPortfolioRisk(input: PortfolioRiskInput, signal?: AbortSignal): Promise<PortfolioRiskSummary> {
  const response = await fetch(`${API}/api/risk`, {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(input),
    signal,
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(error.detail?.message ?? error.detail?.[0]?.msg ?? `Risk calculation failed (${response.status})`);
  }
  return response.json();
}

export const getPortfolioAssets = () => request<PortfolioAsset[]>("/api/assets");

export interface PortfolioAsset {
  ticker: string;
  name: string;
  asset_class: string;
}

export const optimizationMethods = {
  equal_weight: "Equal weight",
  minimum_variance: "Minimum variance",
  mean_variance: "Mean–variance",
  risk_parity: "Risk parity",
  maximum_diversification: "Maximum diversification",
  minimum_cvar: "Minimum CVaR",
} as const;

export type OptimizationMethod = keyof typeof optimizationMethods;
export interface PortfolioBounds { minimum?: number; maximum?: number; }

export interface OptimizationInput extends Omit<PortfolioRiskInput, "weights"> {
  assets: string[];
  method: OptimizationMethod;
  risk_aversion: number;
  confidence: number;
  expected_returns: {
    method: "historical" | "zero" | "custom";
    annual_returns?: Record<string, number>;
  };
  constraints: {
    default_weight: PortfolioBounds;
    asset_weights: Record<string, PortfolioBounds>;
    asset_classes: Record<string, PortfolioBounds>;
    previous_weights?: Record<string, number>;
    max_turnover?: number;
  };
}

interface Allocation {
  weights: Record<string, number>;
  expected_return: number;
  annualized_volatility: number;
}

export interface OptimizationResult extends Allocation {
  method: OptimizationMethod;
  frontier: Allocation[];
  asset_class_exposure: Record<string, number>;
  turnover: number | null;
  historical_var: number;
  historical_es: number;
  confidence: number;
  diagnostics: {
    solver: string;
    status: string;
    message: string;
    iterations: number;
    max_constraint_violation: number;
    max_risk_budget_error: number | null;
    warnings: string[];
  };
  metadata: {
    dataset_id: string;
    observations: number;
    estimation_start: string;
    estimation_end: string;
    warnings: string[];
  };
  benchmark: {
    ticker: string;
    observations: number;
    benchmark_annualized_return: number;
    benchmark_annualized_volatility: number;
    portfolio_annualized_return: number;
    portfolio_annualized_volatility: number;
    tracking_error: number;
    beta: number | null;
  } | null;
}

export async function getOptimization(input: OptimizationInput, signal: AbortSignal): Promise<OptimizationResult> {
  const response = await fetch(`${API}/api/portfolio/optimize`, {
    method: "POST", headers: {"Content-Type": "application/json"}, signal,
    body: JSON.stringify(input),
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(error.detail?.message ?? error.detail?.[0]?.msg ?? `Optimization failed (${response.status})`);
  }
  return response.json();
}
