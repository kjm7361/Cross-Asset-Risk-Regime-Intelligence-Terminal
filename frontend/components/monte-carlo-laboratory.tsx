"use client";

import {useEffect, useRef, useState} from "react";
import {Dices} from "lucide-react";
import {ComparisonCharts, SimulationCharts} from "./monte-carlo-charts";
import {readWeights} from "../lib/allocation";
import {optimizationMethods, type CovarianceEstimator, type OptimizationMethod} from "../lib/api";
import {compareSimulations, models, runSimulation, type Comparison, type Estimate, type Expectations,
  type Model, type PortfolioSnapshot, type SimulationInput, type SimulationResult} from "../lib/simulation";

const pct = (value: number) => `${(100*value).toFixed(2)}%`;
const amount = (value: number) => new Intl.NumberFormat("en-US", {maximumFractionDigits: 2}).format(value);
const interval = (value: Estimate) => value.interval_95?.map(pct).join(" to ") ?? "Unavailable";
const stats = (value: number | null) => value === null ? "Unavailable" : value.toFixed(3);

function expectedMap(text: string, assets: string[]) {
  const values = Object.create(null) as Record<string, number>;
  for (const line of text.split("\n").filter(line => line.trim())) {
    const [ticker, value, extra] = line.trim().split(/\s+/);
    const key = ticker.toUpperCase();
    if (!assets.includes(key) || !Number.isFinite(Number(value)) || extra || Object.hasOwn(values, key)) return null;
    values[key] = Number(value)/100;
  }
  return Object.keys(values).length === assets.length ? values : null;
}

function NumberField({label, value, onChange, min, max, step = 1}: {
  label: string; value: string; onChange: (value: string) => void; min: number; max: number; step?: number | "any";
}) {
  return <label>{label}<input type="number" value={value} min={min} max={max} step={step} required
    onChange={event => onChange(event.target.value)}/></label>;
}

function Metrics({result}: {result: SimulationResult}) {
  const {metadata, metrics} = result;
  const rows = [
    [`Monte Carlo VaR (${100*metadata.confidence}%)`, pct(metrics.var.estimate), amount(metrics.monetary_var), metrics.var],
    ["Expected Shortfall", pct(metrics.expected_shortfall.estimate), amount(metrics.monetary_expected_shortfall), metrics.expected_shortfall],
    ["Mean simulated return", pct(metrics.mean_return.estimate), "", metrics.mean_return],
    ["Probability of loss", pct(metrics.loss_probability.estimate), "", metrics.loss_probability],
    ["Median terminal value", amount(metrics.median_terminal_value), "", null],
  ] as const;
  return <>
    <section className="panel simulation-metrics" aria-label="Monte Carlo results">
      <div className="panelhead"><h2>{models[metadata.model]} simulation</h2></div>
      <p>{amount(metadata.simulations)} paths · {metadata.horizon} trading days · seed {metadata.seed} · {metadata.elapsed_ms.toFixed(0)} ms</p>
      <dl className="simulation-metric-grid">{rows.map(([label, value, monetary, uncertainty]) => <div className="metric" key={label}>
        <dt>{label}</dt><dd>{value}</dd>{monetary && <p>{monetary} in notional units</p>}
        {uncertainty && <p title="Simulation sampling interval conditional on fitted parameters">95% MC interval {interval(uncertainty)}</p>}
      </div>)}</dl>
      <dl className="simulation-extra">
        <div><dt>Median return</dt><dd>{pct(metrics.median_return.estimate)}</dd></div>
        <div><dt>Return standard deviation</dt><dd>{pct(metrics.standard_deviation)}</dd></div>
        <div><dt>Loss above {pct(metrics.loss_threshold)}</dt><dd>{pct(metrics.threshold_probability.estimate)}</dd></div>
        <div><dt>Skewness</dt><dd>{stats(metrics.skewness)}</dd></div>
        <div><dt>Excess kurtosis</dt><dd>{stats(metrics.excess_kurtosis)}</dd></div>
      </dl>
      <p className="caption">{metadata.source} · {metadata.dataset_id} · {metadata.estimation_start} to {metadata.estimation_end}
        {" · "}{metadata.observations} complete daily returns</p>
      <p>Weights · {Object.entries(metadata.weights).map(([ticker, value]) => `${ticker} ${pct(value)}`).join(" · ")}</p>
      <details><summary>Assumptions and sampling uncertainty</summary>
        <ul>{metadata.assumptions.map(item => <li key={item}>{item}</li>)}</ul>
      </details>
      {metadata.warnings.length > 0 && <ul className="warning">{metadata.warnings.map(item => <li key={item}>{item}</li>)}</ul>}
    </section>
    <SimulationCharts result={result}/>
  </>;
}

export function MonteCarloLaboratory({portfolio}: {portfolio?: PortfolioSnapshot}) {
  const [allocation, setAllocation] = useState<string>(portfolio ? "laboratory" : "manual");
  const [weightText, setWeightText] = useState("SPY 60\nIEF 40");
  const [assetsText, setAssetsText] = useState("SPY, IEF, GLD");
  const [model, setModel] = useState<Model>("gaussian");
  const [count, setCount] = useState("10000");
  const [horizon, setHorizon] = useState("21");
  const [notional, setNotional] = useState("1000000");
  const [confidence, setConfidence] = useState(String(portfolio?.confidence ?? .95));
  const [covariance, setCovariance] = useState<CovarianceEstimator>(portfolio?.covariance ?? "sample");
  const [seed, setSeed] = useState("42");
  const [window, setWindow] = useState(String(portfolio?.estimation_window ?? 252));
  const [asOf, setAsOf] = useState("");
  const [expected, setExpected] = useState<Expectations["method"]>(portfolio?.expected_returns?.method ?? "historical");
  const [expectedText, setExpectedText] = useState(Object.entries(portfolio?.expected_returns?.annual_returns ?? {})
    .map(([ticker, value]) => `${ticker} ${100*value}`).join("\n"));
  const [degrees, setDegrees] = useState("7");
  const [bootstrap, setBootstrap] = useState<SimulationInput["bootstrap_method"]>("independent");
  const [length, setLength] = useState("5");
  const [strategy, setStrategy] = useState<SimulationInput["strategy"]>("buy_and_hold");
  const [rebalance, setRebalance] = useState("5");
  const [loss, setLoss] = useState("10");
  const [aversion, setAversion] = useState("4");
  const [busy, setBusy] = useState<"run" | "compare" | null>(null);
  const [error, setError] = useState("");
  const [result, setResult] = useState<SimulationResult>();
  const [comparison, setComparison] = useState<Comparison>();
  const request = useRef<AbortController>(null);

  useEffect(() => () => request.current?.abort(), []);

  const isOptimizer = allocation !== "manual" && allocation !== "laboratory";
  const weights = allocation === "laboratory" ? portfolio?.weights : readWeights(weightText);
  const assets = isOptimizer ? assetsText.toUpperCase().split(/[\s,]+/).filter(Boolean) : Object.keys(weights ?? {});
  const custom = expected === "custom" ? expectedMap(expectedText, assets) : undefined;
  const portfolioValid = isOptimizer ? assets.length > 0 && new Set(assets).size === assets.length : !!weights;

  async function execute(mode: "run" | "compare") {
    setError("");
    if (!portfolioValid) { setError("Enter unique assets or allocations that total 100%."); return; }
    if (custom === null) { setError("Enter a custom annual return for each calibration asset."); return; }
    if ((mode === "compare" || model === "bootstrap") && expected !== "historical") {
      setError("Historical bootstrap requires the historical expected-return setting."); return;
    }
    const input: SimulationInput = {
      ...(isOptimizer ? {optimizer: {assets, method: allocation as OptimizationMethod, risk_aversion: Number(aversion)}} :
        {weights: weights ?? undefined, calibration_assets: allocation === "laboratory" ? assets : undefined}),
      model, simulations: Number(count), horizon: Number(horizon), seed: Number(seed), notional: Number(notional),
      confidence: Number(confidence), estimation_window: Number(window), as_of: asOf || undefined, covariance,
      expected_returns: {method: expected, annual_returns: custom}, degrees_of_freedom: Number(degrees),
      bootstrap_method: bootstrap, block_length: Number(length), strategy,
      rebalance_interval: strategy === "periodic" ? Number(rebalance) : undefined, loss_threshold: Number(loss)/100,
    };
    request.current?.abort();
    const controller = new AbortController();
    request.current = controller;
    if (mode === "run") {
      setResult(undefined);
    }
    setComparison(undefined);
    setBusy(mode);
    try {
      if (mode === "run") {
        const response = await runSimulation(input, controller.signal);
        if (!controller.signal.aborted) setResult(response);
      } else {
        const response = await compareSimulations(input, controller.signal);
        if (!controller.signal.aborted) setComparison(response);
      }
    } catch (failure) {
      if (!controller.signal.aborted) setError(failure instanceof Error ? failure.message : "Simulation failed.");
    } finally {
      if (!controller.signal.aborted) setBusy(null);
    }
  }

  return <main className="content simulation-laboratory">
    <header className="pagehead"><h1><Dices size={19}/> Monte Carlo Simulation</h1></header>
    <form className="panel" onSubmit={event => {
      event.preventDefault();
      const button = (event.nativeEvent as SubmitEvent).submitter as HTMLButtonElement | null;
      void execute(button?.value === "compare" ? "compare" : "run");
    }}>
      <div className="panelhead"><h2>Simulation controls</h2></div>
      <div className="portfolio-controls">
        <label>Portfolio<select value={allocation} onChange={event => setAllocation(event.target.value)}>
          <option value="manual">Manual weights</option>
          {portfolio && <option value="laboratory">Portfolio Laboratory{portfolio.method ? ` · ${optimizationMethods[portfolio.method]}` : ""}</option>}
          {Object.entries(optimizationMethods).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
        </select></label>
        {allocation === "manual" && <label>Allocations (%)<textarea rows={2} spellCheck={false} value={weightText}
          onChange={event => setWeightText(event.target.value)}/><small>One ticker and weight per line. Total 100%.</small></label>}
        {allocation === "laboratory" && <p className="simulation-allocation">{Object.entries(portfolio?.weights ?? {})
          .map(([ticker, weight]) => `${ticker} ${pct(weight)}`).join(" · ")}</p>}
        {isOptimizer && <label>Optimization assets<input value={assetsText} required
          onChange={event => setAssetsText(event.target.value)}/></label>}
        <label>Distribution<select value={model} onChange={event => setModel(event.target.value as Model)}>
          {Object.entries(models).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
        </select></label>
        <NumberField label="Simulation count" value={count} onChange={setCount} min={1000} max={100000}/>
        <NumberField label="Horizon (trading days)" value={horizon} onChange={setHorizon} min={1} max={252}/>
        <NumberField label="Portfolio notional" value={notional} onChange={setNotional} min={.000001} max={1e15} step="any"/>
        <label>Confidence<select value={confidence} onChange={event => setConfidence(event.target.value)}>
          {[.90, .95, .975, .99].map(v => <option key={v} value={v}>{100*v}%</option>)}
        </select></label>
        <label>Covariance estimator<select value={covariance} onChange={event => setCovariance(event.target.value as CovarianceEstimator)}>
          <option value="sample">Sample</option><option value="rolling">Rolling</option>
          <option value="ewma">Exponentially weighted</option><option value="ledoit_wolf">Ledoit–Wolf</option>
        </select></label>
        <NumberField label="Random seed" value={seed} onChange={setSeed} min={0} max={4294967295}/>
        <NumberField label="Estimation window (daily periods)" value={window} onChange={setWindow} min={20} max={5000}/>
      </div>
      <details className="portfolio-constraint-panel simulation-advanced">
        <summary>Advanced model configuration</summary>
        <div className="portfolio-controls">
          <label>Calibration through<input type="date" value={asOf} onChange={event => setAsOf(event.target.value)}/></label>
          <label>Expected returns<select value={expected} onChange={event => setExpected(event.target.value as Expectations["method"])}>
            <option value="historical">Historical arithmetic mean</option><option value="zero">Zero drift</option><option value="custom">Custom annual returns</option>
          </select></label>
          {expected === "custom" && <label>Annual expected returns (%)<textarea rows={3} value={expectedText} spellCheck={false}
            onChange={event => setExpectedText(event.target.value)}/><small>One ticker and expected return per line.</small></label>}
          <NumberField label="Student-t degrees of freedom" value={degrees} onChange={setDegrees} min={2.000001} max={1000} step="any"/>
          <label>Bootstrap sampling<select value={bootstrap} onChange={event => setBootstrap(event.target.value as typeof bootstrap)}>
            <option value="independent">Independent vectors</option><option value="moving_block">Moving blocks</option>
          </select></label>
          {bootstrap === "moving_block" && <NumberField label="Bootstrap block length" value={length} onChange={setLength} min={2} max={252}/>}
          <label>Portfolio strategy<select value={strategy} onChange={event => setStrategy(event.target.value as typeof strategy)}>
            <option value="buy_and_hold">Buy and hold</option><option value="periodic">Periodic target rebalancing</option>
          </select></label>
          {strategy === "periodic" && <NumberField label="Rebalance interval (days)" value={rebalance} onChange={setRebalance} min={1} max={252}/>}
          <NumberField label="Loss threshold (%)" value={loss} onChange={setLoss} min={0} max={100} step="any"/>
          {allocation === "mean_variance" && <NumberField label="Risk aversion" value={aversion} onChange={setAversion} min={.001} max={10000} step="any"/>}
        </div>
      </details>
      <div className="simulation-actions">
        <button className="portfolio-optimize" type="submit" value="run" disabled={!!busy}>Run simulation</button>
        <button className="portfolio-optimize" type="submit" value="compare" disabled={!!busy || expected !== "historical"}>Compare models</button>
        {expected !== "historical" && <span>Model comparison requires historical expected returns.</span>}
      </div>
      {busy && <p role="status">Running {busy === "compare" ? "model comparison" : "simulation"}…</p>}
      {error && <p role="alert">{error}</p>}
    </form>
    {result && <Metrics result={result}/>}
    {comparison && <ComparisonCharts comparison={comparison}/>}
  </main>;
}
