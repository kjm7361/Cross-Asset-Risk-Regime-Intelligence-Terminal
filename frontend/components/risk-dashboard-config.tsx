"use client";

import {useState} from "react";
import {optimizationMethods,type CovarianceEstimator,type OptimizationMethod,type PortfolioAsset} from "../lib/api";
import {readWeights} from "../lib/allocation";
import {type DashboardConfig,type Weights} from "../lib/dashboard-state";
import type {OptimizationResult,PortfolioSnapshot} from "../lib/dashboard-api";
import type {DashboardPanel} from "../lib/use-dashboard-panel";
import {decimal,pct} from "./risk-dashboard-ui";

export function RiskNumber({label,value,onChange,min,max,step=1}: {
  label:string;value:number;onChange:(value:number)=>void;min:number;max:number;step?:number|"any";
}) {
  return <label>{label}<input type="number" value={Number.isNaN(value)?"":value} min={min} max={max} step={step}
    onChange={event=>onChange(event.target.valueAsNumber)}/></label>;
}

export function PortfolioConfiguration({config,onUpdate,assets,weights,laboratory,error,optimization}: {
  config:DashboardConfig;onUpdate:(update:Partial<DashboardConfig>)=>void;assets:PortfolioAsset[];weights?:Weights;
  laboratory?:PortfolioSnapshot;error:string | null;optimization:DashboardPanel<OptimizationResult>;
}) {
  const [text,setText]=useState(()=>Object.entries(config.weights).map(([asset,weight])=>`${asset} ${100*weight}`).join("\n"));
  const tickerChoices = [...new Set([...assets.map(a=>a.ticker),...config.assets])];
  const selectAsset=(ticker:string,enabled:boolean)=>onUpdate({assets:enabled?
    [...config.assets,ticker]:config.assets.filter(asset=>asset!==ticker)});
  const changeSource=(source:DashboardConfig["source"])=>{
    if(source==="laboratory"&&laboratory)onUpdate({source,assets:Object.keys(laboratory.weights),weights:laboratory.weights,
      method:laboratory.method??config.method,covariance:laboratory.covariance,
      window:Math.max(30,Math.min(1500,laboratory.estimation_window)),confidence:laboratory.confidence??config.confidence});
    else if(source==="manual")onUpdate({source,weights:readWeights(text)??{}});
    else onUpdate({source});
  };
  return <section className="panel risk-config" aria-label="Global portfolio configuration">
    <div className="risk-panel-head"><div><h2>Portfolio configuration</h2>
      <p>Daily data · target weights rebalanced each observation for portfolio comparisons</p></div>
      <span className="risk-tag">{config.asOf?`As of ${config.asOf}`:"Latest available close"}</span></div>
    <div className="portfolio-controls">
      <label>Portfolio source<select value={config.source} onChange={e=>changeSource(e.target.value as DashboardConfig["source"])}>
        <option value="manual">Manual portfolio</option><option value="optimized">Optimize selected assets</option>
        {config.source==="adaptive"&&<option value="adaptive">Selected regime allocation</option>}
        {laboratory&&<option value="laboratory">Portfolio Laboratory snapshot</option>}</select></label>
      <RiskNumber label="Portfolio notional" value={config.notional} onChange={notional=>onUpdate({notional})} min={.01} max={1e15} step="any"/>
      <label>Benchmark<select value={config.benchmark??""} onChange={e=>onUpdate({benchmark:e.target.value||null})}>
        <option value="">No benchmark</option>{tickerChoices.map(a=><option key={a}>{a}</option>)}</select></label>
      <RiskNumber label="Estimation window" value={config.window} onChange={window=>onUpdate({window})} min={30} max={1500}/>
      <label>Covariance estimator<select value={config.covariance} onChange={e=>onUpdate({covariance:e.target.value as CovarianceEstimator})}>
        <option value="sample">Sample</option><option value="rolling">Rolling (20 sessions)</option>
        <option value="ewma">EWMA</option><option value="ledoit_wolf">Ledoit–Wolf</option></select></label>
      <label>Confidence<select value={config.confidence} onChange={e=>onUpdate({confidence:Number(e.target.value)})}>
        {[.9,.95,.975,.99].map(c=><option key={c} value={c}>{100*c}%</option>)}</select></label>
      <RiskNumber label="Risk horizon (trading days)" value={config.horizon} onChange={horizon=>onUpdate({horizon})} min={1} max={252}/>
      <label>As-of date<input type="date" value={config.asOf} onChange={e=>onUpdate({asOf:e.target.value})}/></label>
      <label>History start<input type="date" value={config.from} max={config.through||config.asOf||undefined} onChange={e=>onUpdate({from:e.target.value})}/></label>
      <label>History end<input type="date" value={config.through} max={config.asOf||undefined} onChange={e=>onUpdate({through:e.target.value})}/></label>
      {config.source==="optimized"&&<label>Optimization method<select value={config.method} onChange={e=>onUpdate({method:e.target.value as OptimizationMethod})}>
        {Object.entries(optimizationMethods).map(([key,label])=><option key={key} value={key}>{label}</option>)}</select></label>}
    </div>
    <details className="risk-config-details" open={config.source==="optimized"?undefined:true}>
      <summary>Selected assets and portfolio weights</summary>
      <fieldset className="portfolio-assets"><legend>Calibration universe</legend>{tickerChoices.map(ticker=><label key={ticker}>
        <input type="checkbox" checked={config.assets.includes(ticker)} onChange={e=>selectAsset(ticker,e.target.checked)}/>{ticker}</label>)}</fieldset>
      {config.source==="manual"&&<label className="risk-field">Manual weights (%)<textarea rows={3} value={text} spellCheck={false}
        onChange={e=>{setText(e.target.value);onUpdate({weights:readWeights(e.target.value)??{}});}}/>
        <small>One ticker and percentage per line. Total 100%.</small></label>}
      {weights&&<ul className="risk-weight-list" aria-label="Applied portfolio weights">{config.assets.map(ticker=>
        <li key={ticker}><b>{ticker}</b><span title={String(weights[ticker]??0)}>{pct(weights[ticker]??0)}</span></li>)}</ul>}
      {optimization.data&&<p>{optimization.data.diagnostics.solver} · {optimization.data.diagnostics.status}
        {" · "}constraint violation {decimal(optimization.data.diagnostics.max_constraint_violation)}</p>}
    </details>
    <details className="risk-config-details"><summary>Regime model and reproducibility settings</summary>
      <div className="portfolio-controls">
        <label>Latent states<select value={config.states} onChange={e=>{const states=Number(e.target.value);
          onUpdate({states,state:Math.min(config.state,states-1)});}}>
          {[2,3,4,5].map(state=><option key={state}>{state}</option>)}</select></label>
        <label>Selected regime ID<select value={config.state} onChange={e=>onUpdate({state:Number(e.target.value)})}>
          {Array.from({length:config.states},(_,i)=><option key={i}>{i}</option>)}</select></label>
        <label>Conditional covariance<select value={config.regimeEstimator} onChange={e=>onUpdate({regimeEstimator:e.target.value as DashboardConfig["regimeEstimator"]})}>
          <option value="sample">Sample</option><option value="shrinkage">Diagonal shrinkage</option></select></label>
        <label>Regime assignment<select value={config.assignment} onChange={e=>onUpdate({assignment:e.target.value as DashboardConfig["assignment"]})}>
          <option value="weighted">Filtered probability weights</option><option value="hard">Hard filtered states</option></select></label>
        <RiskNumber label="HMM training observations" value={config.training} onChange={training=>onUpdate({training})} min={120} max={5000}/>
        <RiskNumber label="Minimum regime sample" value={config.minimum} onChange={minimum=>onUpdate({minimum})} min={5} max={200}/>
        <RiskNumber label="HMM seed" value={config.hmmSeed} onChange={hmmSeed=>onUpdate({hmmSeed})} min={0} max={2147483647}/>
        <RiskNumber label="Simulation seed" value={config.simulationSeed} onChange={simulationSeed=>onUpdate({simulationSeed})} min={0} max={4294967295}/>
      </div>
    </details>
    {error&&<p role="alert" className="risk-limit">{error}</p>}
    {optimization.status==="loading"&&<p role="status">Optimizing the selected universe…</p>}
    {optimization.status==="error"&&<div role="alert"><p>{optimization.error}</p>
      <button className="portfolio-optimize" onClick={optimization.run}>Retry optimization</button></div>}
  </section>;
}
