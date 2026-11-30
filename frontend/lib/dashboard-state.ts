import type {CovarianceEstimator, OptimizationMethod} from "./api";

export type Weights = Record<string, number>;
export interface DashboardConfig {
  source: "manual" | "optimized" | "laboratory" | "adaptive";
  assets: string[];
  weights: Weights;
  method: OptimizationMethod;
  notional: number;
  benchmark: string | null;
  from: string;
  through: string;
  asOf: string;
  window: number;
  correlationWindow: number;
  covariance: CovarianceEstimator;
  confidence: number;
  horizon: number;
  states: number;
  state: number;
  training: number;
  minimum: number;
  regimeEstimator: "sample" | "shrinkage";
  assignment: "weighted" | "hard";
  hmmSeed: number;
  simulationSeed: number;
  paths: number;
}

export const initialConfig: DashboardConfig = {
  source:"manual",assets:["SPY","IEF","GLD"],weights:{SPY:.6,IEF:.4},method:"minimum_variance",
  notional:1_000_000,benchmark:"SPY",from:"",through:"",asOf:"",window:252,correlationWindow:60,
  covariance:"sample",confidence:.95,horizon:5,states:2,state:1,training:1000,minimum:20,
  regimeEstimator:"sample",assignment:"weighted",hmmSeed:42,simulationSeed:42,paths:10000,
};

export function validateConfig(config: DashboardConfig): string | null {
  if (!config.assets.length || new Set(config.assets).size !== config.assets.length || config.assets.length > 16) {
    return "Select between one and sixteen unique assets.";
  }
  if (config.source !== "optimized") {
    const entries = Object.entries(config.weights);
    if (!entries.length || entries.some(([asset,weight])=>!config.assets.includes(asset) || !Number.isFinite(weight) || weight<0)
      || Math.abs(entries.reduce((sum,[,weight])=>sum+weight,0)-1)>1e-6) {
      return "Enter nonnegative portfolio weights totaling 100% within the selected assets.";
    }
  }
  if (!Number.isFinite(config.notional) || config.notional < .01 || config.notional>1e15) return "Enter a positive portfolio notional.";
  for(const [value,min,max,label] of [
    [config.window,30,1500,"Estimation window"],[config.correlationWindow,10,252,"Correlation window"],
    [config.horizon,1,252,"Risk horizon"],[config.states,2,5,"Regime count"],[config.state,0,config.states-1,"Selected state"],
    [config.training,120,5000,"Training window"],[config.minimum,5,200,"Minimum regime sample"],
    [config.hmmSeed,0,2147483647,"HMM seed"],[config.simulationSeed,0,4294967295,"Simulation seed"],
    [config.paths,1000,100000,"Simulation count"],
  ] as const) {
    if(!Number.isInteger(value)||value<min||value>max)return `${label} must be between ${min} and ${max}.`;
  }
  if (config.from && ((config.through && config.from>=config.through) || (config.asOf && config.from>=config.asOf))) {
    return "History start must precede the display end and valuation cutoff.";
  }
  if (config.through && config.asOf && config.through>config.asOf) return "History end cannot follow the valuation cutoff.";
  return null;
}

export function optimizationInput(config: DashboardConfig) {
  return {
    assets: config.assets, method:config.method, covariance:config.covariance, estimation_window:config.window,
    as_of:config.asOf || undefined, return_frequency:"daily", benchmark:config.benchmark || undefined,
    confidence:config.method==="minimum_cvar"?config.confidence:.95,
    risk_aversion:4, expected_returns:{method:"historical"}, constraints:{},
  };
}

export function dashboardInputs(config: DashboardConfig, weights: Weights) {
  const valuation = {as_of:config.asOf||undefined, estimation_window:config.window};
  const holding = {...valuation,weights,calibration_assets:config.assets,return_frequency:"daily"};
  const risk = {...holding,confidence:config.confidence,horizon:config.horizon,benchmark:config.benchmark,
    covariance:config.covariance, notional:config.notional};
  const regime = {...valuation,assets:config.assets,states:config.states,selected_state:config.state,assignment:config.assignment,
    covariance:config.regimeEstimator, training_window:config.training,minimum_observations:config.minimum,seed:config.hmmSeed,
    forecast_horizon:config.horizon};
  const historyDates = {displayed_from:config.from||undefined,displayed_through:config.through||undefined};
  const specialPortfolio = {weights,calibration_assets:config.assets,notional:config.notional,strategy:"periodic",rebalance_interval:1};
  const factorCalibration = {...valuation,covariance:config.covariance};
  const factorPortfolio = {weights,calibration_assets:config.assets,strategy:"periodic",rebalance_interval:1};
  const stressCalibration = {...valuation,covariance:config.covariance,confidence:config.confidence};
  const simulation = {weights,calibration_assets:config.assets,as_of:valuation.as_of,
    estimation_window:config.window,confidence:config.confidence, horizon:config.horizon,notional:config.notional,
    strategy:"periodic",rebalance_interval:1,simulations:config.paths,seed:config.simulationSeed,model:"gaussian",
    covariance:config.covariance};
  // Each key only contains assumptions used by its endpoint.
  return {
    risk,
    history:{...holding,...historyDates,benchmark:config.benchmark,horizon:config.horizon,confidence:config.confidence},
    backtest:{...holding,forecast_from:config.from||undefined,as_of:config.through||valuation.as_of,
      horizon:config.horizon,confidence:config.confidence,method:"historical"},
    dependencies:{...valuation,assets:config.assets,return_frequency:"daily",...historyDates,
      covariance:config.covariance,rolling_window:config.correlationWindow},
    transitions:{...valuation,assets:config.assets,states:config.states,selected_state:config.state,
      training_window:config.training,seed:config.hmmSeed,forecast_horizon:config.horizon},
    regimeRisk:{...regime,weights,benchmark:config.benchmark,confidence:config.confidence},
    regimeCovariance:regime,
    regimeAllocation:{...regime,method:config.method,confidence:config.method==="minimum_cvar"?config.confidence:.95},
    simulation,
    switching:{...regime,weights,benchmark:config.benchmark,confidence:config.confidence,model:"gaussian",
      horizon:config.horizon,notional:config.notional,simulations:config.paths,simulation_seed:config.simulationSeed,
      strategy:"periodic",rebalance_interval:1},
    factor:{portfolio:factorPortfolio,calibration:factorCalibration,factors:["equity","dollar","commodity","yield_curve_bp","credit_spread_bp"]},
    stress:{portfolio:specialPortfolio,calibration:stressCalibration},
  };
}

export function inputKey(input: unknown): string | null {
  return input == null ? null : JSON.stringify(input);
}

export function currentResult<T>(record: {key:string;data:T} | undefined, key:string | null): T | undefined {
  return key !== null && record?.key === key ? record.data : undefined;
}

export function matchingTailInputs(risk:{horizon:number;confidence:number;dataset:string;weights:Weights},
  simulation:{horizon:number;confidence:number;dataset:string;weights:Weights}) {
  return risk.horizon===simulation.horizon && risk.confidence===simulation.confidence && risk.dataset===simulation.dataset &&
    [...new Set([...Object.keys(risk.weights),...Object.keys(simulation.weights)])].every(asset=>
      Math.abs((risk.weights[asset]??0)-(simulation.weights[asset]??0))<1e-12);
}

export function researchCsv(value: object): string {
  const rows: Array<[string,string | number | boolean]> = [];
  function visit(path:string,item:unknown) {
    if (item===null) rows.push([path,""]);
    else if (typeof item==="object") Object.entries(item).forEach(([key,value])=>visit(path?`${path}.${key}`:key,value));
    else if (typeof item==="string" || typeof item==="number" || typeof item==="boolean") rows.push([path,item]);
  }
  const cell = (value:string|number|boolean) => {
    if (typeof value !== "string")return String(value);
    const neutral=/^[\s]*[=+@-]/.test(value)?"'"+value:value;
    return '"'+neutral.replaceAll('"','""')+'"';
  };
  visit("",value);
  return ["field,value",...rows.map(row=>row.map(cell).join(","))].join("\n");
}
