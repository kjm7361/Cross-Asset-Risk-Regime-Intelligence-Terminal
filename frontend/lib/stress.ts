import type {CovarianceEstimator, OptimizationMethod} from "./api";
import type {DistributionResult} from "./simulation";

export type Weights = Record<string, number>;
export type Portfolio = {name: string; weights?: Weights; calibration_assets?: string[]; optimizer?: {assets: string[]; method: OptimizationMethod};
  notional: number; strategy: "buy_and_hold" | "periodic"; rebalance_interval?: number};
export type Calibration = {as_of?: string; estimation_window: number; covariance: CovarianceEstimator;
  confidence: number; regression: "ols" | "ridge"; ridge_alpha?: number};
export type Historical = {scenario?: string; start?: string; end?: string; benchmark: string | null};
export type Shock = {presets: string[]; asset_shocks: Weights; factor_shocks: Weights;
  treasury_yield_bp: number; durations: Weights; allow_overlap: boolean};
export type Dependence = {mode: "none" | "equity_crowding" | "cross_asset_crowding" | "equity_bond_reversal";
  strength: number; volatility_multiplier: number; asset_multipliers?: Weights};
export type Scenario = {name: string; historical?: Historical; shock?: Shock; dependence?: Dependence; mean_shocks?: Weights};
export type ComparisonConfig = {portfolios: Portfolio[]; scenarios: Scenario[]; calibration: Calibration};

export interface Metadata {
  dataset_id: string; source: string; model: string; calculated_at: string; elapsed_ms: number;
  weights: Weights | null; notional: number | null; as_of: string | null;
  assumptions: string[]; warnings: string[]; configuration: object;
}
export interface Coverage {
  scenario: string; label: string; start: string; end: string; available: boolean; observations: number; reason: string | null;
}
export interface CoverageResponse {metadata: Metadata; scenarios: Coverage[]; presets: Record<string, string>}
export type Attribution = Record<string, {asset_return: number; contribution: number; monetary_pnl: number}>;
export interface HistoricalResult {
  metadata: Metadata; coverage: Coverage; return_fraction: number; monetary_pnl: number; maximum_drawdown: number;
  annualized_volatility: number; worst_daily_loss: number; recovery_duration: number | null; benchmark_return: number | null;
  relative_return: number | null; starting_regime: string | null; assets: Attribution;
  path: {date: string; value: number; drawdown: number; benchmark_value: number | null}[];
}
export interface FactorFit {
  start: string; end: string; observations: number; condition_number: number | null; design_rank: number;
  units: Record<string, string>; sources: Record<string, string>; factor_dataset_id: string; warnings: string[];
  assets: Record<string, {coefficients: Weights; intercept: number; r_squared: number | null; annualized_residual_volatility: number}>;
}
export interface ShockResult {
  metadata: Metadata; return_fraction: number; monetary_pnl: number; assets: Attribution;
  direct_returns: Weights; factor_contributions: Weights; fit: FactorFit | null;
}
interface DistributionRisk {
  annualized_volatility: number; gaussian_var: number; gaussian_es: number; diversification_ratio: number | null;
  assets: Record<string, {weight: number; marginal: number | null; component: number; percent: number | null}>;
}
export interface CovarianceResult {
  metadata: Metadata; baseline: DistributionRisk; stressed: DistributionRisk;
  annualized_volatility_change: number; var_change: number; es_change: number;
  estimation_start: string; estimation_end: string; observations: number;
}
export interface ReverseResult {
  metadata: Metadata; status: "converged" | "unreachable" | "non_unique"; shock: number | null; loss: number | null;
  target: number; iterations: number; unit: string; sensitivity: {shock: number; loss: number}[];
}
export interface SimulationPair {metadata: Metadata; baseline: DistributionResult; stressed: DistributionResult}
export interface ComparisonRow {
  portfolio: string; scenario: string; result: HistoricalResult | ShockResult | CovarianceResult | null; error: string | null;
}
export interface ComparisonResult {metadata: Metadata; rows: ComparisonRow[]}
export interface Saved {name: string; id: string; saved_at: string; dataset_id: string; configuration: ComparisonConfig;
  resolved: {portfolio: string; scenario: string; weights: Weights | null; dataset_id: string | null; error: string | null}[]}

const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
export async function stressRequest<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`${API}/api/stress/${path}`, body === undefined ? {signal, cache: "no-store"} :
    {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body), signal});
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw new Error(data.detail?.message ?? data.detail?.[0]?.msg ?? `Stress request failed (${response.status})`);
  }
  return response.json();
}

export function download(name: string, text: string, type: string) {
  const url = URL.createObjectURL(new Blob([text], {type}));
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function comparisonCsv(data: ComparisonResult) {
  // Neutralize formula prefixes in user-provided labels for spreadsheet imports.
  const field = (value: string | number | null) => {
    if (value === null) return "";
    if (typeof value === "number") return String(value);
    const safe = /^[\t\r\n ]*[=+@-]/.test(value) ? "'" + value : value;
    return '"' + safe.replaceAll('"', '""') + '"';
  };
  const rows = data.rows.map(({portfolio, scenario, result, error}) => [
    portfolio, scenario, result?.metadata.model ?? null, result?.metadata.dataset_id ?? null,
    result && "return_fraction" in result ? result.return_fraction : null,
    result && "monetary_pnl" in result ? result.monetary_pnl : null,
    result && "maximum_drawdown" in result ? result.maximum_drawdown : null,
    result && "annualized_volatility" in result ? result.annualized_volatility : result && "stressed" in result ? result.stressed.annualized_volatility : null,
    result && "stressed" in result ? result.stressed.gaussian_var : null,
    result && "stressed" in result ? result.stressed.gaussian_es : null, error,
  ]);
  return [["Portfolio","Scenario","Model","Dataset","Return","PnL","Drawdown","Volatility","VaR","ES","Error"], ...rows]
    .map(row => row.map(field).join(",")).join("\n");
}
