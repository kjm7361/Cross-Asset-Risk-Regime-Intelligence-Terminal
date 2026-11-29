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
  covariance: CovarianceEstimator;
  estimation_window: number;
  benchmark?: string;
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
