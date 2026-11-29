"use client";

import {useEffect, useState} from "react";
import ReactECharts from "echarts-for-react";

import {
  getOptimization, getPortfolioAssets, optimizationMethods,
  type OptimizationInput, type OptimizationMethod, type OptimizationResult, type PortfolioAsset,
  type PortfolioBounds, type PortfolioRiskInput,
} from "../lib/api";

const pct = (value: number) => `${(100 * value).toFixed(2)}%`;
const axisColor = "#8f9db3";
const chartGrid = {left: 72, right: 20, top: 20, bottom: 54};
const percentAxis = {type: "value" as const, axisLabel: {color: axisColor, formatter: "{value}%"},
  splitLine: {lineStyle: {color: "#253147"}}};
const percentNumber = (value: number) => Number((value * 100).toFixed(5));

type BoundInputs = {minimum: string; maximum: string};
const blankBounds: BoundInputs = {minimum: "", maximum: ""};

function parseBounds(inputs: BoundInputs): PortfolioBounds {
  return {minimum: inputs.minimum === "" ? undefined : Number(inputs.minimum) / 100,
    maximum: inputs.maximum === "" ? undefined : Number(inputs.maximum) / 100};
}

function BoundFields({label, value, onChange}: {label: string; value: BoundInputs; onChange: (value: BoundInputs) => void}) {
  return <tr>
    <th scope="row">{label}</th>
    <td><input aria-label={`${label} minimum (%)`} type="number" min={0} max={100} step="any"
      placeholder="—" value={value.minimum} onChange={event => onChange({...value, minimum: event.target.value})}/></td>
    <td><input aria-label={`${label} maximum (%)`} type="number" min={0} max={100} step="any"
      placeholder="—" value={value.maximum} onChange={event => onChange({...value, maximum: event.target.value})}/></td>
  </tr>;
}

function BoundsTable({title, values, rows, onChange}: {
  title: string; values: Record<string, BoundInputs>; rows: string[];
  onChange: (key: string, value: BoundInputs) => void;
}) {
  return <div>
    <h3>{title}</h3>
    <table className="portfolio-bounds">
      <thead><tr><th scope="col">Exposure</th><th scope="col">Min %</th><th scope="col">Max %</th></tr></thead>
      <tbody>{rows.map(key => <BoundFields key={key} label={key} value={values[key] ?? blankBounds}
        onChange={value => onChange(key, value)}/>)}</tbody>
    </table>
  </div>;
}

function resultCharts(result: OptimizationResult) {
  const frontier = result.frontier.map(point => [percentNumber(point.annualized_volatility), percentNumber(point.expected_return)]);
  return <div className="portfolio-chart-grid">
    <section aria-label="Efficient frontier">
      <h3>Efficient frontier</h3>
      <ReactECharts style={{height: 265}} option={{
        grid: chartGrid, color: ["#8b7cf6", "#34d4c5"], tooltip: {trigger: "item"},
        xAxis: {...percentAxis, name: "Annualized volatility", nameLocation: "middle", nameGap: 30, scale: true, nameTextStyle: {color: axisColor}},
        yAxis: {...percentAxis, name: "Expected annual return", nameLocation: "middle", nameGap: 48, scale: true, nameTextStyle: {color: axisColor}},
        series: [
          {name: "Efficient frontier", type: "line", data: frontier},
          {name: "Selected allocation", type: "scatter", symbolSize: 12,
            data: [[percentNumber(result.annualized_volatility), percentNumber(result.expected_return)]]},
        ],
      }}/>
    </section>
    <section aria-label="Optimized allocation">
      <h3>Optimized allocation</h3>
      <ReactECharts style={{height: 265}} option={{
        grid: chartGrid, color: ["#34d4c5"], tooltip: {trigger: "item"},
        xAxis: {type: "category", data: Object.keys(result.weights), axisLabel: {rotate: 35, color: axisColor}},
        yAxis: percentAxis,
        series: [{name: "Weight", type: "bar", data: Object.values(result.weights).map(percentNumber)}],
      }}/>
      <dl className="portfolio-contributions">{Object.entries(result.weights).map(([ticker, weight]) =>
        <div key={ticker}><dt>{ticker}</dt><dd>{pct(weight)}</dd></div>)}</dl>
    </section>
  </div>;
}

function OptimizationResults({result}: {result: OptimizationResult}) {
  const benchmark = result.benchmark;
  const {diagnostics, metadata} = result;
  return <div className="portfolio-results">
    <h3>{optimizationMethods[result.method]} result</h3>
    <p>Expected annual return {pct(result.expected_return)} · Optimizer volatility {pct(result.annualized_volatility)}
      {result.turnover !== null && ` · Turnover ${pct(result.turnover)}`}</p>
    {Object.values(result.weights).some(weight => weight === 0) && <p className="caption">
      The selected asset universe is used for optimization, risk, and simulation, including zero-weight positions.
    </p>}
    {resultCharts(result)}
    <p>Asset classes · {Object.entries(result.asset_class_exposure).map(([group, weight]) => `${group} ${pct(weight)}`).join(" · ")}</p>
    {benchmark && <section aria-label="Benchmark comparison">
      <h3>Benchmark comparison · {benchmark.ticker}</h3>
      <table className="portfolio-bounds">
        <thead><tr><th scope="col">{benchmark.observations} aligned periods</th><th scope="col">Portfolio</th><th scope="col">{benchmark.ticker}</th></tr></thead>
        <tbody>
          <tr><th scope="row">Realized annualized return</th><td>{pct(benchmark.portfolio_annualized_return)}</td><td>{pct(benchmark.benchmark_annualized_return)}</td></tr>
          <tr><th scope="row">Realized annualized volatility</th><td>{pct(benchmark.portfolio_annualized_volatility)}</td><td>{pct(benchmark.benchmark_annualized_volatility)}</td></tr>
        </tbody>
      </table>
      <p>Tracking error {pct(benchmark.tracking_error)} · Beta {benchmark.beta?.toFixed(2) ?? "Unavailable"}</p>
    </section>}
    <h3>Optimization diagnostics</h3>
    <p>{diagnostics.solver} · {diagnostics.status} · {diagnostics.iterations} iterations · Maximum constraint violation {diagnostics.max_constraint_violation.toExponential(2)}</p>
    <p className="caption">{diagnostics.message} · {metadata.observations} observations · {metadata.estimation_start} to {metadata.estimation_end} · {metadata.dataset_id}</p>
    {diagnostics.max_risk_budget_error !== null && <p>Largest risk budget deviation {pct(diagnostics.max_risk_budget_error)}</p>}
    {[...diagnostics.warnings, ...metadata.warnings].length > 0 && <ul className="warning">
      {[...new Set([...diagnostics.warnings, ...metadata.warnings])].map(warning => <li key={warning}>{warning}</li>)}
    </ul>}
  </div>;
}

function activeBounds(values: Record<string, BoundInputs>, keys: string[]) {
  return Object.fromEntries(keys.filter(key => values[key] && (values[key].minimum !== "" || values[key].maximum !== ""))
    .map(key => [key, parseBounds(values[key])]));
}

export function PortfolioOptimizer({assumptions, previousWeights, active, onActivate, onWeights}: {
  assumptions: Omit<PortfolioRiskInput, "weights"> | null;
  previousWeights: Record<string, number> | null;
  active: boolean;
  onActivate: () => void;
  onWeights: (allocation: (Pick<OptimizationResult, "weights" | "confidence" | "method"> & {expected_returns: OptimizationInput["expected_returns"]}) | null) => void;
}) {
  const [universe, setUniverse] = useState<PortfolioAsset[]>([]);
  const [assetError, setAssetError] = useState("");
  const [assets, setAssets] = useState(["SPY", "IEF"]);
  const [method, setMethod] = useState<OptimizationMethod>("minimum_variance");
  const [expected, setExpected] = useState<OptimizationInput["expected_returns"]["method"]>("historical");
  const [custom, setCustom] = useState<Record<string, string>>({});
  const [aversion, setAversion] = useState("4");
  const [confidence, setConfidence] = useState(".95");
  const [defaultWeight, setDefaultWeight] = useState(blankBounds);
  const [assetBounds, setAssetBounds] = useState<Record<string, BoundInputs>>({});
  const [classBounds, setClassBounds] = useState<Record<string, BoundInputs>>({});
  const [turnover, setTurnover] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [state, setState] = useState<{key: string; attempt: number; result?: OptimizationResult; error?: string}>();

  useEffect(() => {
    let stale = false;
    getPortfolioAssets().then(data => { if (!stale) setUniverse(data); })
      .catch((error: Error) => { if (!stale) setAssetError(error.message); });
    return () => { stale = true; };
  }, []);

  const classes = [...new Set(universe.filter(asset => assets.includes(asset.ticker)).map(asset => asset.asset_class))];
  const customComplete = expected !== "custom" || assets.every(asset => custom[asset]?.trim());
  const turnoverComplete = turnover === "" || previousWeights !== null;
  const ready = assumptions && assets.length > 0 && customComplete && turnoverComplete &&
    (method !== "mean_variance" || Number(aversion) > 0);
  const input: OptimizationInput | null = ready ? {
    ...assumptions, assets, method, risk_aversion: method === "mean_variance" ? Number(aversion) : 4,
    confidence: Number(confidence),
    expected_returns: {method: expected, annual_returns: expected === "custom" ?
      Object.fromEntries(assets.map(asset => [asset, Number(custom[asset]) / 100])) : undefined},
    constraints: {default_weight: parseBounds(defaultWeight), asset_weights: activeBounds(assetBounds, assets),
      asset_classes: activeBounds(classBounds, Object.keys(classBounds)),
      previous_weights: turnover === "" ? undefined : previousWeights ?? undefined,
      max_turnover: turnover === "" ? undefined : Number(turnover) / 100},
  } : null;
  const key = input ? JSON.stringify(input) : "";
  const completed = state?.key === key && state.attempt === attempt ? state : undefined;

  useEffect(() => {
    if (!active) return;
    onWeights(null);
    if (!key) return;
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      const configuration = JSON.parse(key) as OptimizationInput;
      getOptimization(configuration, controller.signal).then(result => {
        if (controller.signal.aborted) return;
        setState({key, attempt, result});
        onWeights({...result, expected_returns: configuration.expected_returns});
      }).catch((error: Error) => {
        if (!controller.signal.aborted) setState({key, attempt, error: error.message});
      });
    }, 250);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [active, key, attempt, onWeights]);

  return <section className="panel" aria-label="Portfolio optimization">
    <div className="panelhead"><h2>Portfolio optimization</h2></div>
    <form className="portfolio-optimizer-form" onSubmit={event => {
      event.preventDefault();
      onActivate();
      setAttempt(value => value + 1);
    }}>
      <fieldset className="portfolio-assets">
        <legend>Asset selection</legend>
        {assetError && <p role="alert">{assetError}</p>}
        {universe.map(asset => <label key={asset.ticker} title={asset.name}>
          <input type="checkbox" checked={assets.includes(asset.ticker)} onChange={event => {
            const selected = event.target.checked;
            setAssets(current => selected ? [...current, asset.ticker] : current.filter(ticker => ticker !== asset.ticker));
          }}/>{asset.ticker}
        </label>)}
      </fieldset>
      <div className="portfolio-controls">
        <label>Optimization method<select value={method} onChange={event => setMethod(event.target.value as OptimizationMethod)}>
          {Object.entries(optimizationMethods).map(([id, label]) => <option key={id} value={id}>{label}</option>)}
        </select></label>
        <label>Expected returns<select value={expected} onChange={event => setExpected(event.target.value as typeof expected)}>
          <option value="historical">Historical arithmetic mean</option><option value="zero">Zero</option><option value="custom">Custom annual assumptions</option>
        </select></label>
        {method === "mean_variance" && <label>Risk aversion<input type="number" min=".001" max={10000} step="any"
          value={aversion} onChange={event => setAversion(event.target.value)}/></label>}
        {method === "minimum_cvar" && <label>CVaR confidence<select value={confidence} onChange={event => setConfidence(event.target.value)}>
          <option value=".90">90%</option><option value=".95">95%</option><option value=".975">97.5%</option><option value=".99">99%</option>
        </select></label>}
        <label>Maximum turnover (%)<input type="number" min={0} max={100} step="any" placeholder="Unconstrained"
          value={turnover} onChange={event => setTurnover(event.target.value)}/>
          <small>Uses the manual allocations above as previous holdings.</small>
        </label>
      </div>
      {expected === "custom" && <div className="portfolio-controls">{assets.map(ticker =>
        <label key={ticker}>{ticker} expected annual return (%)<input type="number" step="any" value={custom[ticker] ?? ""}
          onChange={event => setCustom({...custom, [ticker]: event.target.value})}/></label>)}</div>}
      <details className="portfolio-constraint-panel">
        <summary>Portfolio constraints</summary>
        <div className="portfolio-chart-grid">
          <BoundsTable title="Asset weights" rows={["Default", ...assets]} values={{...assetBounds, Default: defaultWeight}}
            onChange={(key, value) => key === "Default" ? setDefaultWeight(value) : setAssetBounds({...assetBounds, [key]: value})}/>
          <BoundsTable title="Asset-class exposure" rows={[...new Set([...classes, ...Object.keys(classBounds)])]} values={classBounds}
            onChange={(key, value) => setClassBounds({...classBounds, [key]: value})}/>
        </div>
      </details>
      <button type="submit" className="portfolio-optimize" disabled={!ready}>Optimize</button>
      {!assets.length && <p role="status">Select at least one asset.</p>}
      {!customComplete && <p role="status">Enter an expected return for every selected asset.</p>}
      {!turnoverComplete && <p role="status">Enter valid manual allocations to use a turnover limit.</p>}
    </form>
    {active && key && !completed && <p className="portfolio-results" role="status">Optimizing portfolio…</p>}
    {active && completed?.error && <p className="portfolio-results" role="alert">{completed.error}</p>}
    {active && completed?.result && <OptimizationResults result={completed.result}/>}
  </section>;
}
