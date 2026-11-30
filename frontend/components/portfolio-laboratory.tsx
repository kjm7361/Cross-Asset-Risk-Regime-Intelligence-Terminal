"use client";

import {useEffect, useMemo, useState} from "react";
import {readWeights} from "../lib/allocation";
import type {PortfolioSnapshot} from "../lib/simulation";
import {PortfolioOptimizer} from "./portfolio-optimizer";
import {getPortfolioRisk, type CovarianceEstimator, type PortfolioRiskInput, type PortfolioRiskSummary, type OptimizationInput, type OptimizationMethod} from "../lib/api";

const percent = (value: number | null) => value === null ? "Unavailable" : `${(100 * value).toFixed(2)}%`;
const ratio = (value: number | null) => value === null ? "Unavailable" : value.toFixed(2);

export function PortfolioLaboratory({onSimulate, onStress, onRegimeRisk, onDashboard}: {
  onSimulate?: (portfolio: PortfolioSnapshot) => void;
  onStress?: (portfolio: PortfolioSnapshot) => void;
  onRegimeRisk?: (portfolio: PortfolioSnapshot) => void;
  onDashboard?: (portfolio: PortfolioSnapshot) => void;
}) {
  const [allocations, setAllocations] = useState("SPY 60\nIEF 40");
  const [window, setWindow] = useState("60");
  const [covariance, setCovariance] = useState<CovarianceEstimator>("sample");
  const [benchmark, setBenchmark] = useState("SPY");
  const [state, setState] = useState<{input: PortfolioRiskInput; result?: PortfolioRiskSummary; error?: string}>();
  const [optimize, setOptimize] = useState(false);
  const [optimizedAllocation, setOptimizedAllocation] = useState<(Pick<PortfolioRiskInput, "weights" | "confidence"> & {expected_returns: OptimizationInput["expected_returns"]; method: OptimizationMethod}) | null>(null);
  const manualWeights = useMemo(() => readWeights(allocations), [allocations]);
  const weights = optimize ? optimizedAllocation?.weights : manualWeights;
  const riskConfidence = optimize ? optimizedAllocation?.confidence : undefined;
  const validWindow = Number.isInteger(Number(window)) && Number(window) >= 20 && Number(window) <= 5000;
  const assumptions = useMemo<Omit<PortfolioRiskInput, "weights"> | null>(() => validWindow ? {
    covariance, estimation_window: Number(window), benchmark: benchmark.trim().toUpperCase() || undefined,
  } : null, [validWindow, covariance, window, benchmark]);
  const input = useMemo<PortfolioRiskInput | null>(() => weights && assumptions ? {
    ...assumptions, weights, confidence: riskConfidence, calibration_assets: optimize ? Object.keys(weights) : undefined,
  } : null, [weights, assumptions, riskConfidence, optimize]);

  useEffect(() => {
    if (!input) return;
    const controller = new AbortController();
    const timeout = globalThis.setTimeout(() => {
      getPortfolioRisk(input, controller.signal).then(result => {
        if (!controller.signal.aborted) setState({input, result});
      }).catch((error: Error) => {
        if (!controller.signal.aborted) setState({input, error: error.message});
      });
    }, 300);
    return () => {
      clearTimeout(timeout);
      controller.abort();
    };
  }, [input]);

  const active = state?.input === input ? state : undefined;
  const result = active?.result;
  const metrics = result?.metrics;
  const confidence = result ? `${result.confidence * 100}%` : "";
  const values = metrics ? [
    ["Annualized volatility", percent(metrics.annualized_volatility)],
    ["Annualized return", percent(metrics.annualized_return)],
    ["Maximum drawdown", percent(metrics.max_drawdown)],
    [`Historical VaR (${confidence})`, percent(metrics.historical_var)],
    [`Historical ES (${confidence})`, percent(metrics.historical_es)],
    ["Sharpe ratio", ratio(metrics.sharpe_ratio)],
    ["Benchmark beta", ratio(metrics.beta)],
  ] : [];

  return <main className="content">
    <header className="pagehead"><h1>Portfolio Laboratory</h1></header>
    <section className="panel">
      <div className="panelhead"><h2>Portfolio assumptions</h2></div>
      <div className="portfolio-controls">
        <label>Allocations (%)<textarea value={allocations} rows={4} spellCheck={false}
          onChange={event => { setAllocations(event.target.value); setOptimize(false); }} aria-describedby="allocation-help"/>
          <small id="allocation-help">One ticker and percentage per line. Total must equal 100%.</small>
        </label>
        <label>Covariance estimator<select value={covariance}
          onChange={event => setCovariance(event.target.value as CovarianceEstimator)}>
          <option value="sample">Sample</option><option value="rolling">Rolling</option>
          <option value="ewma">Exponentially weighted</option><option value="ledoit_wolf">Ledoit–Wolf</option>
        </select></label>
        <label>Estimation window (periods)<input type="number" min={20} max={5000} value={window}
          onChange={event => setWindow(event.target.value)}/></label>
        <label>Benchmark ticker<input value={benchmark} onChange={event => setBenchmark(event.target.value)}/></label>
      </div>
    </section>
    <PortfolioOptimizer assumptions={assumptions} previousWeights={manualWeights} active={optimize}
      onActivate={() => setOptimize(true)} onWeights={setOptimizedAllocation}/>
    {input && <div className="simulation-actions">
      {[[onSimulate, "Simulate allocation"], [onStress, "Stress test allocation"], [onRegimeRisk, "Regime risk allocation"], [onDashboard, "Open risk dashboard"]].map(([callback, label]) =>
        typeof callback === "function" && <button key={String(label)} type="button" className="portfolio-optimize" onClick={() =>
          callback({weights: input.weights, confidence: input.confidence, covariance, estimation_window: input.estimation_window,
            expected_returns: optimize ? optimizedAllocation?.expected_returns : undefined,
            method: optimize ? optimizedAllocation?.method : undefined})}>{String(label)}</button>)}
    </div>}
    {optimize && <button type="button" className="portfolio-optimize" onClick={() => setOptimize(false)}>Use manual allocations</button>}
    {!optimize && !manualWeights && <p role="status">Enter unique tickers with nonnegative allocations totaling 100%.</p>}
    {!validWindow && <p role="status">Enter an estimation window from 20 to 5,000 periods.</p>}
    {input && !active && <p role="status">Calculating portfolio risk…</p>}
    {active?.error && <p role="alert">{active.error}</p>}
    {result && <section className="panel" aria-label="Portfolio risk results">
      <div className="panelhead"><h2>Portfolio risk · {optimize ? "Optimized allocation" : "Manual allocation"}</h2></div>
      <div className="portfolio-results">
        <p>{result.metadata.observations} {result.metadata.return_frequency} observations · {result.metadata.estimation_start} to {result.metadata.estimation_end}</p>
        <dl className="metricgrid">{values.map(([label, value]) => <div className="metric" key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
        <h3>Share of modeled volatility</h3>
        <dl className="portfolio-contributions">{Object.entries(result.risk_contributions).map(([ticker, contribution]) =>
          <div key={ticker}><dt>{ticker}</dt><dd>{percent(contribution.percent)}</dd></div>)}</dl>
        <p className="caption">{result.metadata.source} · {result.metadata.dataset_id}</p>
        {result.metadata.warnings.length > 0 && <ul className="warning">{result.metadata.warnings.map(warning => <li key={warning}>{warning}</li>)}</ul>}
      </div>
    </section>}
  </main>;
}
