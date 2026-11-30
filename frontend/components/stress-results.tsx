"use client";

import {useState} from "react";
import {AttributionPlots, comparable, ComparisonHeatmap, HistoricalPlots, num, pct, ReversePlot, SimulationPlots, type HeatMetric} from "./stress-charts";
import type {ComparisonResult, CovarianceResult, FactorFit, HistoricalResult, Metadata, ReverseResult, ShockResult, SimulationPair} from "../lib/stress";

export function Notes({metadata}: {metadata: Metadata}) {
  return <div className="stress-notes">
    <p className="caption">{metadata.source} · {metadata.dataset_id} · {metadata.elapsed_ms.toFixed(0)} ms
      {metadata.as_of && ` · calibration through ${metadata.as_of}`}</p>
    <details><summary>Scenario assumptions and warnings</summary>
      <ul>{[...metadata.assumptions,...metadata.warnings].map(item=><li key={item}>{item}</li>)}</ul>
    </details>
  </div>;
}
function Summary({title, rows, metadata}: {title: string; rows: [string, string][]; metadata: Metadata}) {
  return <section className="panel" aria-label={title}>
    <h2>{title}</h2>
    <dl className="simulation-metric-grid">{rows.map(([label,value])=><div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
    <Notes metadata={metadata}/>
  </section>;
}
export function HistoryResults({data}: {data: HistoricalResult}) {
  return <>
    <Summary title="Historical replay results" metadata={data.metadata} rows={[
      ["Return", pct(data.return_fraction)], ["P&L", num(data.monetary_pnl)], ["Drawdown", pct(data.maximum_drawdown)],
      ["Realized annualized volatility", pct(data.annualized_volatility)], ["Worst daily loss", pct(data.worst_daily_loss)],
      ["Recovery (trading periods)", num(data.recovery_duration)], ["Benchmark return", pct(data.benchmark_return)],
      ["Active return", pct(data.relative_return)], ["Starting market regime", data.starting_regime ?? "Unavailable"],
    ]}/>
    <HistoricalPlots data={data}/>
    <AttributionPlots assets={data.assets}/>
  </>;
}
export function Factors({fit}: {fit: FactorFit}) {
  const names = Object.keys(fit.units);
  return <section className="panel simulation-table" aria-label="Factor regression diagnostics">
    <h3>Factor regression diagnostics</h3>
    <p>{fit.observations} observations · {fit.start} to {fit.end} · rank {fit.design_rank} · condition {num(fit.condition_number)}</p>
    <table className="portfolio-bounds"><thead><tr><th>Asset</th>{names.map(name=><th key={name}>{name}</th>)}<th>R²</th><th>Residual vol.</th></tr></thead>
      <tbody>{Object.entries(fit.assets).map(([ticker,value])=><tr key={ticker}><th scope="row">{ticker}</th>
        {names.map(name=><td key={name}>{value.coefficients[name].toPrecision(4)}</td>)}<td>{num(value.r_squared)}</td>
        <td>{pct(value.annualized_residual_volatility)}</td></tr>)}</tbody>
    </table>
    <p className="caption">Coefficients are decimal asset return per unit of factor shock.</p>
    <ul>{names.map(name=><li key={name}>{name} · {fit.units[name]} · {fit.sources[name]}</li>)}</ul>
    {fit.warnings.map(warning=><p key={warning} className="warning">{warning}</p>)}
  </section>;
}
export function ShockResults({data}: {data: ShockResult}) {
  return <>
    <Summary title="Hypothetical shock results" metadata={data.metadata} rows={[
      ["Portfolio return", pct(data.return_fraction)], ["Monetary P&L", num(data.monetary_pnl)],
      ...Object.entries(data.factor_contributions).map(([factor,value]): [string,string]=>[`${factor} contribution`,pct(value)]),
    ]}/>
    <AttributionPlots assets={data.assets}/>
    {data.fit && <Factors fit={data.fit}/>}
  </>;
}

export function CovarianceResults({data}: {data: CovarianceResult}) {
  return <section className="panel simulation-table" aria-label="Baseline versus stressed covariance">
    <h3>Baseline versus stressed covariance</h3>
    <p>{data.observations} observations · {data.estimation_start} to {data.estimation_end}</p>
    <table className="portfolio-bounds"><thead><tr><th>Metric</th><th>Baseline</th><th>Stressed</th></tr></thead>
      <tbody>
        <tr><th>Annualized volatility</th><td>{pct(data.baseline.annualized_volatility)}</td><td>{pct(data.stressed.annualized_volatility)}</td></tr>
        <tr><th>One-day Gaussian VaR</th><td>{pct(data.baseline.gaussian_var)}</td><td>{pct(data.stressed.gaussian_var)}</td></tr>
        <tr><th>One-day Gaussian ES</th><td>{pct(data.baseline.gaussian_es)}</td><td>{pct(data.stressed.gaussian_es)}</td></tr>
        <tr><th>Diversification ratio</th><td>{num(data.baseline.diversification_ratio)}</td><td>{num(data.stressed.diversification_ratio)}</td></tr>
        {Object.entries(data.stressed.assets).map(([name,asset])=><tr key={name}><th>{name} volatility share</th>
          <td>{pct(data.baseline.assets[name].percent)}</td><td>{pct(asset.percent)}</td></tr>)}
      </tbody></table>
    <Notes metadata={data.metadata}/>
  </section>;
}
export function MonteCarloResults({data}: {data: SimulationPair}) {
  return <>
    <section className="panel simulation-table" aria-label="Stressed Monte Carlo results">
      <h3>Conditional Monte Carlo</h3><p>{num(data.baseline.metadata.simulations)} paths per model · seed {data.baseline.metadata.seed} · {data.baseline.metadata.horizon} days</p>
      <table className="portfolio-bounds"><thead><tr><th>Metric</th><th>Baseline</th><th>Stressed</th></tr></thead>
        <tbody>
          <tr><th>VaR</th><td>{pct(data.baseline.metrics.var.estimate)}</td><td>{pct(data.stressed.metrics.var.estimate)}</td></tr>
          <tr><th>Expected Shortfall</th><td>{pct(data.baseline.metrics.expected_shortfall.estimate)}</td><td>{pct(data.stressed.metrics.expected_shortfall.estimate)}</td></tr>
          <tr><th>Probability of loss</th><td>{pct(data.baseline.metrics.loss_probability.estimate)}</td><td>{pct(data.stressed.metrics.loss_probability.estimate)}</td></tr>
          <tr><th>Median terminal value</th><td>{num(data.baseline.metrics.median_terminal_value)}</td><td>{num(data.stressed.metrics.median_terminal_value)}</td></tr>
        </tbody></table><Notes metadata={data.metadata}/>
    </section>
    <SimulationPlots result={data}/>
  </>;
}
export function ReverseResults({data}: {data: ReverseResult}) {
  return <>
    <Summary title="Reverse stress results" metadata={data.metadata} rows={[
      ["Solver status", data.status === "unreachable" ? "Unreachable" : data.status.replace("_"," ")],
      ["Required shock", data.shock === null ? "—" : data.unit === "basis points" ? `${num(data.shock)} bp` : pct(data.shock)],
      ["Target loss", pct(data.target)], ["Modeled loss", pct(data.loss)], ["Solver iterations", num(data.iterations)],
    ]}/>
    <ReversePlot result={data}/>
  </>;
}
export function ComparisonResults({data}: {data: ComparisonResult}) {
  const [measure, setMeasure] = useState<HeatMetric>("loss");
  const [active, setActive] = useState("");
  const selected = data.rows[Number(active) || 0]?.result;
  return <>
    <section className="panel simulation-table" aria-label="Multiple portfolio comparison">
      <h3>Multiple portfolio comparison</h3>
      <label className="stress-inline">Heatmap metric <select value={measure} onChange={e=>setMeasure(e.target.value as HeatMetric)}>
        <option value="loss">Loss</option><option value="drawdown">Drawdown</option><option value="volatility">Volatility</option>
        <option value="var">VaR</option><option value="es">Expected Shortfall</option>
      </select></label>
      <table className="portfolio-bounds"><thead><tr><th>Portfolio</th><th>Scenario</th><th>P&L</th><th>Loss</th>
        <th>Drawdown</th><th>Volatility</th><th>VaR</th><th>ES</th><th>Status</th></tr></thead>
        <tbody>{data.rows.map(row=><tr key={JSON.stringify([row.portfolio,row.scenario])}><th>{row.portfolio}</th><td>{row.scenario}</td>
          <td>{num(row.result && "monetary_pnl" in row.result ? row.result.monetary_pnl : null)}</td>
          {(["loss","drawdown","volatility","var","es"] as const).map(key=><td key={key}>{pct(comparable(row,key))}</td>)}
          <td>{row.error ?? row.result?.metadata.model.replaceAll("_"," ")}</td></tr>)}</tbody></table>
      <Notes metadata={data.metadata}/>
    </section>
    <ComparisonHeatmap result={data} measure={measure}/>
    <label className="stress-inline">Result detail <select value={active || "0"} onChange={e=>setActive(e.target.value)}>
      {data.rows.map((row,index)=><option key={index} value={index}>{row.portfolio} · {row.scenario}</option>)}
    </select></label>
    {selected && ("stressed" in selected ? <CovarianceResults data={selected}/> : <AttributionPlots assets={selected.assets}/>)}
  </>;
}
