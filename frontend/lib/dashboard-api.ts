import type {Histogram, SimulationResult, PortfolioSnapshot} from "./simulation";
import type {OptimizationResult} from "./api";
import type {ComparisonResult, CovarianceResult as StressCovariance, FactorFit, ReverseResult} from "./stress";
import type {Weights} from "./dashboard-state";

export type {OptimizationResult, SimulationResult, PortfolioSnapshot};

export interface RiskMetadata {
  dataset_id:string; source:string; calculated_at:string; estimation_start:string | null; estimation_end:string | null;
  observations:number; return_frequency:string; horizon_observations:number; confidence:number;
  covariance_estimator:string | null; assumptions:Record<string,unknown>; warnings:string[];
}
export interface Summary {
  metadata:RiskMetadata;
  metrics:{annualized_volatility:number; max_drawdown:number; sharpe_ratio:number | null; beta:number | null;
    historical_var:number | null; gaussian_var:number | null; historical_es:number | null; gaussian_es:number | null};
  decomposition:{diversification_ratio:number | null;hhi:number;effective_holdings:number;asset_classes:Weights;
    asset_class_percent:Record<string,number | null>};
  benchmark:{beta:number | null;tracking_error:number;alpha:number | null;benchmark_correlation:number | null;
    information_ratio:number | null;asset_beta:Record<string,number | null>} | null;
  risk_contributions:Record<string,{weight:number;marginal:number | null;component:number;percent:number | null}>;
  tail:Record<string,{var:number | null;expected_shortfall:number | null;monetary_var:number | null;monetary_expected_shortfall:number | null}>;
}
export interface HistoryData {
  metadata:RiskMetadata; rows:{date:string;portfolio_index:number | null;benchmark_index:number | null;
    volatility:number | null;sharpe:number | null;drawdown:number | null;var:number | null;es:number | null}[];
  return_distribution:Histogram | null;loss_distribution:Histogram | null;horizon_observations:number;
  sensitivities:{confidence:number;historical_var:number;historical_es:number}[];
  assets:Record<string,{mean_daily_return:number;annualized_volatility:number}>;display_start:string;display_end:string;
}
export interface Backtest {
  metadata:RiskMetadata; result:{available:boolean;reason:string | null;observations:number;exceptions:number;
    exception_rate:number | null;expected_exception_rate:number;expected_exceptions:number;warnings:string[];
    series:{date:string;forecast_start:string;estimation_end:string;var:number;actual_loss:number | null;exception:boolean | null}[];
    kupiec:TestResult | null;christoffersen:TestResult | null;conditional_coverage:TestResult | null};
}
interface TestResult {statistic:number;p_value:number}
export interface DependencyData {
  metadata:RiskMetadata;
  correlation:Record<string,Record<string,number | null>>;covariance:Record<string,Weights>;
  mean_pairwise_correlation:number | null;previous_mean_correlation:number | null;
  pair:[string,string] | null;rolling_correlation:{date:string;value:number}[];
  network: {nodes:{id:string;name:string;asset_class:string;volatility:number;return:number}[];
    edges:{source:string;target:string;correlation:number;weight:number}[];window:number;warning:string} | null;
}
export interface DatasetInfo {
  dataset_sha256?:string;hash_scheme?:string;software?:Record<string,string>;
  dataset_id:string;source:string;updated_at:string;common_start:string|null;common_end:string|null;
  coverage:Record<string,{start:string;end:string;observations:number;missing:number}>;
}
export interface CoverageCatalog {
  scenarios:{scenario:string;label:string;start:string;end:string;available:boolean;observations:number;reason:string | null}[];
  presets:Record<string,string>;
}
export interface FactorAnalysis {metadata:{calculated_at:string;dataset_id:string;warnings:string[]};fit:FactorFit}
export type {ComparisonResult, StressCovariance, ReverseResult};

const API=process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
export function endpoint<T>(path:string, get=false) {
  return async (input:unknown,signal:AbortSignal):Promise<T> => {
    const response=await fetch(`${API}${path}`,get?{signal,cache:"no-store"}:
      {method:"POST",signal,headers:{"Content-Type":"application/json"},body:JSON.stringify(input)});
    if(!response.ok) {
      const body=await response.json().catch(()=>null);
      const detail=body?.detail ?? body?.error;
      throw new Error(detail?.message ?? detail?.[0]?.msg ?? (typeof detail==="string"?detail:`API request failed (${response.status})`));
    }
    return response.json();
  };
}

export function buildRevision() {
  const revision=process.env.NEXT_PUBLIC_GIT_COMMIT;
  return typeof revision==="string"&&/^[a-f0-9]{7,40}$/i.test(revision)?revision:null;
}
