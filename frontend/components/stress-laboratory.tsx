"use client";

import {useEffect, useRef, useState} from "react";

import {optimizationMethods, type CovarianceEstimator, type OptimizationMethod} from "../lib/api";
import {readWeights} from "../lib/allocation";
import type {PortfolioSnapshot} from "../lib/simulation";
import {
  comparisonCsv, download, stressRequest, type Calibration, type ComparisonResult, type CovarianceResult,
  type CoverageResponse, type Dependence, type FactorFit, type Historical, type HistoricalResult, type Portfolio,
  type ReverseResult, type Saved, type Scenario, type Shock, type ShockResult, type SimulationPair, type Weights,
} from "../lib/stress";
import {ComparisonResults, CovarianceResults, Factors, HistoryResults, MonteCarloResults, ReverseResults, ShockResults} from "./stress-results";

const tabs = ["Historical Scenarios","Scenario Builder","Scenario Comparison","Reverse Stress Testing"] as const;
const factorNames: Record<string,string> = {equity:"Equity market", dollar:"US dollar", commodity:"Commodities",
  volatility:"Equity volatility proxy", yield_curve_bp:"Treasury curve slope", credit_spread_bp:"High-yield credit spread"};
const defaultCalibration: Calibration = {covariance:"sample", estimation_window:252, confidence:.95, regression:"ols", ridge_alpha:1};

function pairs(text: string, scale: number) {
  const output = Object.create(null) as Weights;
  for (const line of text.split("\n").filter(line=>line.trim())) {
    const [key,value,extra] = line.trim().split(/\s+/);
    const ticker = key.toUpperCase();
    if (!value || extra || !Number.isFinite(Number(value)) || Object.hasOwn(output,ticker)) {
      throw new Error("Enter one unique ticker and numeric value per line.");
    }
    output[ticker] = Number(value)*scale;
  }
  return output;
}

function Numeric({label, value, onChange, min, max, step = "any"}: {
  label: string; value: number; onChange: (value: number)=>void; min?: number; max?: number; step?: number | "any";
}) {
  return <label>{label}<input type="number" value={Number.isNaN(value)?"":value} min={min} max={max}
    step={step} required onChange={event=>onChange(event.target.valueAsNumber)}/></label>;
}

function TickerPairs({label,value,onChange}: {label:string;value:string;onChange:(value:string)=>void}) {
  return <label>{label}<textarea rows={3} value={value} spellCheck={false} onChange={e=>onChange(e.target.value)}/>
    <small>One ticker and value per line.</small></label>;
}

export function StressLaboratory({snapshot}: {snapshot?: PortfolioSnapshot}) {
  const [tab, setTab] = useState<typeof tabs[number]>(tabs[0]);
  const [portfolioMode,setPortfolioMode] = useState(snapshot ? "laboratory" : "manual");
  const [name,setName] = useState("Portfolio");
  const [weightsText,setWeightsText] = useState("SPY 60\nIEF 40");
  const [tickers,setTickers] = useState("SPY, IEF, GLD");
  const [notional,setNotional] = useState(1_000_000);
  const [strategy,setStrategy] = useState<Portfolio["strategy"]>("buy_and_hold");
  const [rebalance,setRebalance] = useState(5);
  const [calibration,setCalibration] = useState<Calibration>(snapshot ?
    {...defaultCalibration,covariance:snapshot.covariance,confidence:snapshot.confidence ?? .95,estimation_window:snapshot.estimation_window} :
    defaultCalibration);

  const [coverage,setCoverage] = useState<CoverageResponse>();
  const [coverageError,setCoverageError] = useState("");
  const [crisis,setCrisis] = useState("covid_2020");
  const [start,setStart] = useState("2020-02-28");
  const [end,setEnd] = useState("2020-03-31");
  const [benchmark,setBenchmark] = useState("SPY");
  const [historical,setHistorical] = useState<HistoricalResult>();

  const [presets,setPresets] = useState(["equity_decline"]);
  const [direct,setDirect] = useState("");
  const [factors,setFactors] = useState<Weights>({});
  const [yieldBp,setYieldBp] = useState(0);
  const [durations,setDurations] = useState("");
  const [overlap,setOverlap] = useState(false);
  const [dependence,setDependence] = useState<Dependence>({mode:"cross_asset_crowding",strength:.35,volatility_multiplier:1.5});
  const [assetMultipliers,setAssetMultipliers] = useState("");
  const [meanShocks,setMeanShocks] = useState("");
  const [simulations,setSimulations] = useState(10000);
  const [horizon,setHorizon] = useState(21);
  const [seed,setSeed] = useState(42);
  const [mcModel,setMcModel] = useState("gaussian");
  const [df,setDf] = useState(7);
  const [shockResult,setShockResult] = useState<ShockResult>();
  const [factorResult,setFactorResult] = useState<FactorFit>();
  const [riskResult,setRiskResult] = useState<CovarianceResult>();
  const [mcResult,setMcResult] = useState<SimulationPair>();

  const [reverseKind,setReverseKind] = useState("asset");
  const [exposure,setExposure] = useState("SPY");
  const [target,setTarget] = useState(10);
  const [lower,setLower] = useState(-80);
  const [upper,setUpper] = useState(0);
  const [reverseResult,setReverseResult] = useState<ReverseResult>();

  const [portfolios,setPortfolios] = useState<Portfolio[]>([]);
  const [scenarios,setScenarios] = useState<Scenario[]>([]);
  const [scenarioName,setScenarioName] = useState("Scenario");
  const [scenarioType,setScenarioType] = useState("historical");
  const [comparison,setComparison] = useState<ComparisonResult>();
  const [saved,setSaved] = useState<Saved[]>([]);
  const [savedId,setSavedId] = useState("");
  const [saveName,setSaveName] = useState("Research scenario");
  const [notice,setNotice] = useState("");
  const [error,setError] = useState("");
  const [busy,setBusy] = useState(false);
  const request = useRef<AbortController>(null);
  useEffect(()=>()=>request.current?.abort(),[]);

  const weights = portfolioMode==="laboratory" ? snapshot?.weights : readWeights(weightsText);
  const assets = portfolioMode==="manual" || portfolioMode==="laboratory" ? Object.keys(weights ?? {}) :
    tickers.toUpperCase().split(/[\s,]+/).filter(Boolean);
  const historicalWindow: Historical = {...(crisis==="custom" ? {start,end} : {scenario:crisis}), benchmark:benchmark.trim().toUpperCase() || null};
  const coverageKey = JSON.stringify({assets, benchmark:historicalWindow.benchmark,
    custom: crisis==="custom" && start && end && start<end ? historicalWindow : undefined});
  const selectedCoverage = coverage?.scenarios.find(row=>row.scenario===crisis);

  useEffect(()=>{
    const input = JSON.parse(coverageKey);
    setCoverage(undefined);
    if (!input.assets.length) return;
    const controller = new AbortController();
    const timer = window.setTimeout(()=>{
      setCoverageError("");
      stressRequest<CoverageResponse>("historical/coverage",input,controller.signal).then(data=>{
        if (!controller.signal.aborted) setCoverage(data);
      }).catch((failure:Error)=>{if(!controller.signal.aborted)setCoverageError(failure.message);});
    },250);
    return ()=>{window.clearTimeout(timer);controller.abort();};
  },[coverageKey]);

  function selectedPortfolio(): Portfolio {
    if (!name.trim() || !assets.length || new Set(assets).size!==assets.length || !Number.isFinite(notional) || notional<=0) {
      throw new Error("Supply a portfolio name, valid weights or unique assets, and a positive notional.");
    }
    return {name:name.trim(),notional,strategy, rebalance_interval:strategy==="periodic"?rebalance:undefined,
      ...(portfolioMode==="manual" || portfolioMode==="laboratory" ? {weights:weights ?? undefined, calibration_assets:portfolioMode==="laboratory"?assets:undefined} :
        {optimizer:{assets,method:portfolioMode as OptimizationMethod}})};
  }

  function activeShock(): Shock {
    return {presets,asset_shocks:pairs(direct,.01),factor_shocks:Object.fromEntries(Object.entries(factors)
      .map(([key,value])=>[key,value*(key.endsWith("_bp")?1:.01)])),treasury_yield_bp:yieldBp,
      durations:pairs(durations,1),allow_overlap:overlap};
  }
  const activeDependence = () => ({...dependence,asset_multipliers:pairs(assetMultipliers,1)});
  const configuration = () => ({portfolios,scenarios,calibration});

  async function perform(work: (signal:AbortSignal)=>Promise<void>) {
    setError("");setNotice("");setBusy(true);
    request.current?.abort();
    const controller = new AbortController();
    request.current = controller;
    try { await work(controller.signal); }
    catch (err) { if(!controller.signal.aborted)setError(err instanceof Error?err.message:"Stress calculation failed."); }
    finally { if(!controller.signal.aborted)setBusy(false); }
  }
  const run = <T,>(path:string,body:()=>unknown,receive:(value:T)=>void) => void perform(async signal=>{
    const data = await stressRequest<T>(path,body(),signal);
    if (!signal.aborted) receive(data);
  });
  const settings = () => ({portfolio:selectedPortfolio(),calibration});
  const distribution = () => ({...settings(),dependence:activeDependence(),mean_shocks:pairs(meanShocks,.01)});
  const isBp = reverseKind==="yield" || (reverseKind==="factor" && exposure.endsWith("_bp"));
  const button = (label:string, action:()=>void, disabled=false) =>
    <button type="button" className="portfolio-optimize" onClick={action} disabled={busy || disabled}>{label}</button>;
  const addPortfolio = () => {
    void perform(async ()=>{
      const next = selectedPortfolio();
      setPortfolios(current=>[...current.filter(p=>p.name!==next.name),next]);
      setNotice("Portfolio added to the temporary comparison.");
    });
  };
  const addScenario = () => {
    void perform(async ()=>{
      if (!scenarioName.trim()) throw new Error("Enter a scenario name.");
      const scenario: Scenario = {name:scenarioName.trim(),
        ...(scenarioType==="historical"?{historical:historicalWindow}:scenarioType==="shock"?{shock:activeShock()}:{dependence:activeDependence(),mean_shocks:pairs(meanShocks,.01)})};
      setScenarios(current=>[...current.filter(item=>item.name!==scenario.name),scenario]);
      setNotice("Scenario added to the temporary comparison.");
    });
  };
  const ready = portfolios.length>0 && scenarios.length>0;
  return <main className="content stress-laboratory">
    <header className="pagehead"><h1>Stress Testing Laboratory</h1></header>
    <div className="stress-tabs" role="group" aria-label="Stress workspace">{tabs.map(item=><button type="button" key={item}
      aria-pressed={tab===item} onClick={()=>setTab(item)}>{item}</button>)}</div>
    <section className="panel" aria-label="Portfolio and calibration">
      <h2>Portfolio and calibration</h2>
      <div className="portfolio-controls">
        <label>Portfolio source<select value={portfolioMode} onChange={e=>setPortfolioMode(e.target.value)}>
          <option value="manual">Manual weights</option>
          {snapshot && <option value="laboratory">Portfolio Laboratory snapshot</option>}
          {Object.entries(optimizationMethods).map(([key,label])=><option key={key} value={key}>{label}</option>)}
        </select></label>
        <label>Portfolio name<input value={name} onChange={e=>setName(e.target.value)}/></label>
        {portfolioMode==="manual" && <TickerPairs label="Allocations (%)" value={weightsText} onChange={setWeightsText}/>}
        {portfolioMode==="laboratory" && <p>{Object.entries(snapshot?.weights??{}).map(([ticker,weight])=>`${ticker} ${(100*weight).toFixed(2)}%`).join(" · ")}</p>}
        {portfolioMode!=="manual" && portfolioMode!=="laboratory" && <label>Optimization assets<input value={tickers} onChange={e=>setTickers(e.target.value)}/></label>}
        <Numeric label="Portfolio notional" value={notional} min={.01} onChange={setNotional}/>
        <label>Portfolio strategy<select value={strategy} onChange={e=>setStrategy(e.target.value as Portfolio["strategy"])}>
          <option value="buy_and_hold">Buy and hold</option><option value="periodic">Periodic rebalancing</option>
        </select></label>
        {strategy==="periodic" && <Numeric label="Rebalance interval" value={rebalance} min={1} max={252} step={1} onChange={setRebalance}/>}
        <label>Calibration through<input type="date" value={calibration.as_of??""} onChange={e=>setCalibration({...calibration,as_of:e.target.value||undefined})}/></label>
        <Numeric label="Estimation window" value={calibration.estimation_window} min={20} max={5000} step={1} onChange={v=>setCalibration({...calibration,estimation_window:v})}/>
        <label>Covariance estimator<select value={calibration.covariance} onChange={e=>setCalibration({...calibration,covariance:e.target.value as CovarianceEstimator})}>
          <option value="sample">Sample</option><option value="rolling">Rolling</option><option value="ewma">EWMA</option><option value="ledoit_wolf">Ledoit–Wolf</option>
        </select></label>
        <label>Confidence<select value={calibration.confidence} onChange={e=>setCalibration({...calibration,confidence:Number(e.target.value)})}>
          {[.90,.95,.975,.99].map(v=><option value={v} key={v}>{v*100}%</option>)}
        </select></label>
        <label>Factor regression<select value={calibration.regression} onChange={e=>setCalibration({...calibration,regression:e.target.value as Calibration["regression"]})}>
          <option value="ols">OLS</option><option value="ridge">Ridge</option>
        </select></label>
        {calibration.regression==="ridge" && <Numeric label="Ridge penalty" value={calibration.ridge_alpha??1}
          min={.001} onChange={v=>setCalibration({...calibration,ridge_alpha:v})}/>}
      </div>
    </section>
    <div className="stress-status" aria-live="polite">
      {busy && <p role="status">Calculating…</p>}{error && <p role="alert">{error}</p>}{notice && <p>{notice}</p>}
    </div>
    {tab===tabs[0] && <>
      <section className="panel" aria-label="Historical scenario controls"><h2>Historical replay</h2>
        <div className="portfolio-controls">
          <label>Historical scenario<select value={crisis} onChange={e=>setCrisis(e.target.value)}>
            {!coverage?.scenarios.some(row=>row.scenario===crisis) && crisis!=="custom" && <option value={crisis}>Selected historical period</option>}
            {coverage?.scenarios.filter(row=>row.scenario!=="custom").map(row=><option key={row.scenario}
              value={row.scenario} disabled={!row.available}>{row.label}{!row.available?" · unavailable":""}</option>)}
            <option value="custom">Custom date range</option>
          </select></label>
          {crisis==="custom" && <><label>Start date<input type="date" value={start} onChange={e=>setStart(e.target.value)}/></label>
            <label>End date<input type="date" value={end} onChange={e=>setEnd(e.target.value)}/></label></>}
          <label>Benchmark ticker<input value={benchmark} onChange={e=>setBenchmark(e.target.value)}/></label>
        </div>
        {coverageError && <p role="alert">{coverageError}</p>}
        {selectedCoverage && <p className={selectedCoverage.available?"":"warning"}>{selectedCoverage.start} to {selectedCoverage.end} ·
          {" "}{selectedCoverage.available?`${selectedCoverage.observations} complete return rows`:selectedCoverage.reason}</p>}
        {!selectedCoverage && !coverageError && <p>Enter a valid portfolio and scenario dates to check coverage.</p>}
        {button("Run historical replay",()=>run<HistoricalResult>("historical",()=>({...settings(),window:historicalWindow}),setHistorical),
          !selectedCoverage?.available)}
      </section>
      {historical && <HistoryResults data={historical}/>}
    </>}
    {tab===tabs[1] && <>
      <section className="panel" aria-label="Asset and factor shocks"><h2>Asset and factor shocks</h2>
        <div className="portfolio-controls">
          <label>Scenario presets<select multiple size={6} value={presets} onChange={e=>setPresets(Array.from(e.target.selectedOptions,v=>v.value))}>
            {Object.entries(coverage?.presets??{}).map(([key,label])=><option key={key} value={key}>{label}</option>)}
          </select></label>
          <TickerPairs label="Direct asset overrides (%)" value={direct} onChange={setDirect}/>
          <Numeric label="Treasury yield change (bp)" value={yieldBp} min={-2000} max={2000} onChange={setYieldBp}/>
          <TickerPairs label="Modified durations (years)" value={durations} onChange={setDurations}/>
        </div>
        <fieldset className="stress-factors"><legend>Factor shock sliders</legend>
          {Object.entries(factorNames).map(([key,label])=>{
            const bp=key.endsWith("_bp");
            return <div key={key}><label><input type="checkbox" checked={key in factors} onChange={e=>{
              const next={...factors};
              if(e.target.checked)next[key]=0;else delete next[key];
              setFactors(next);
            }}/>{label}</label>
            {key in factors && <label><input aria-label={`${label} magnitude`} type="range" min={bp?-300:-80} max={bp?300:100}
              value={factors[key]} onChange={e=>setFactors({...factors,[key]:e.target.valueAsNumber})}/>
              {factors[key]} {bp?"bp":"%"}</label>}</div>;
          })}
        </fieldset>
        <label className="stress-inline"><input type="checkbox" checked={overlap} onChange={e=>setOverlap(e.target.checked)}/>Combine overlapping direct and modeled impacts additively</label>
        <div className="simulation-actions">
          {button("Run stress test",()=>run<ShockResult>("hypothetical",()=>({...settings(),shock:activeShock()}),setShockResult))}
          {button("Estimate factor exposures",()=>run<{fit:FactorFit}>("factors",()=>({...settings(),factors:Object.keys(factors)}),data=>setFactorResult(data.fit)),
            Object.keys(factors).length===0)}
        </div>
      </section>
      {shockResult && <ShockResults data={shockResult}/>}
      {factorResult && <Factors fit={factorResult}/>}
      <section className="panel" aria-label="Distributional stress controls"><h2>Distributional stress</h2>
        <div className="portfolio-controls">
          <label>Correlation target<select value={dependence.mode} onChange={e=>{
            const mode=e.target.value as Dependence["mode"];
            setDependence({...dependence,mode,strength:mode==="none"?0:.35});
          }}>
            <option value="none">Unchanged</option><option value="equity_crowding">Equity crowding</option>
            <option value="cross_asset_crowding">Cross-asset crowding</option><option value="equity_bond_reversal">Bond correlation reversal</option>
          </select></label>
          {dependence.mode!=="none" && <Numeric label="Correlation blend (%)" value={100*dependence.strength}
            min={0} max={100} onChange={v=>setDependence({...dependence,strength:v/100})}/>}
          <Numeric label="Volatility multiplier" value={dependence.volatility_multiplier} min={.001} max={10}
            onChange={v=>setDependence({...dependence,volatility_multiplier:v})}/>
          <TickerPairs label="Asset volatility multipliers" value={assetMultipliers} onChange={setAssetMultipliers}/>
          <TickerPairs label="Daily drift shocks (%)" value={meanShocks} onChange={setMeanShocks}/>
        </div>
        {button("Calculate stressed risk",()=>run<CovarianceResult>("covariance",distribution,setRiskResult))}
        <details className="stress-monte"><summary>Conditional Monte Carlo settings</summary>
          <div className="portfolio-controls">
            <label>Simulation model<select value={mcModel} onChange={e=>setMcModel(e.target.value)}>
              <option value="gaussian">Gaussian</option><option value="student_t">Student-t</option></select></label>
            <Numeric label="Simulation count" value={simulations} onChange={setSimulations} min={1000} max={100000} step={1}/>
            <Numeric label="Trading days" value={horizon} onChange={setHorizon} min={1} max={252} step={1}/>
            <Numeric label="Simulation seed" value={seed} onChange={setSeed} min={0} max={4294967295} step={1}/>
            {mcModel==="student_t" && <Numeric label="Degrees of freedom" value={df} onChange={setDf} min={2.01} max={1000}/>}
          </div>
          {button("Run stressed Monte Carlo",()=>run<SimulationPair>("monte-carlo",
            ()=>({...distribution(),model:mcModel,simulations,horizon,seed,degrees_of_freedom:df}),setMcResult))}
        </details>
      </section>
      {riskResult && <CovarianceResults data={riskResult}/>}
      {mcResult && <MonteCarloResults data={mcResult}/>}
    </>}
    {tab===tabs[2] && <>
      <section className="panel" aria-label="Scenario comparison controls"><h2>Scenario comparison</h2>
        <div className="portfolio-controls">
          <label>Scenario name<input value={scenarioName} onChange={e=>setScenarioName(e.target.value)}/></label>
          <label>Use current settings from<select value={scenarioType} onChange={e=>setScenarioType(e.target.value)}>
            <option value="historical">Historical replay</option><option value="shock">Asset and factor shocks</option>
            <option value="covariance">Distributional stress</option>
          </select></label>
        </div>
        <div className="simulation-actions">{button("Add current portfolio",addPortfolio,portfolios.length>=6&&!portfolios.some(p=>p.name===name))}
          {button("Add current scenario",addScenario,scenarios.length>=8&&!scenarios.some(item=>item.name===scenarioName))}
          {button("Run comparison",()=>run<ComparisonResult>("compare",configuration,setComparison),!ready)}</div>
        <div className="stress-list"><div><h3>Portfolios</h3><ul>{portfolios.map(item=><li key={item.name}>{item.name}
          <button type="button" onClick={()=>setPortfolios(portfolios.filter(p=>p.name!==item.name))} aria-label={`Remove portfolio ${item.name}`}>Remove</button></li>)}</ul></div>
          <div><h3>Scenarios</h3><ul>{scenarios.map(item=><li key={item.name}>{item.name}
            <button type="button" onClick={()=>setScenarios(scenarios.filter(p=>p.name!==item.name))} aria-label={`Remove scenario ${item.name}`}>Remove</button></li>)}</ul></div></div>
        <details className="stress-monte"><summary>Server-saved configurations</summary>
          <div className="portfolio-controls"><label>Save as<input value={saveName} onChange={e=>setSaveName(e.target.value)}/></label>
            <label>Saved scenarios<select value={savedId} onChange={e=>setSavedId(e.target.value)}>
              <option value="">Select a saved scenario</option>{saved.map(item=><option value={item.id} key={item.id}>{item.name} · {item.saved_at.slice(0,10)}</option>)}
            </select></label></div>
          <div className="simulation-actions">
            {button("Save configuration",()=>void perform(async signal=>{
              const item=await stressRequest<Saved>("saved",{name:saveName,configuration:configuration()},signal);
              setSaved(current=>[item,...current.filter(existing=>existing.id!==item.id)]);
              setSavedId(item.id);setNotice(`Saved on this server with dataset ${item.dataset_id}.`);
            }),!ready)}
            {button("Refresh saved list",()=>run<Saved[]>("saved",()=>undefined,setSaved))}
            {button("Load configuration",()=>run<Saved>(`saved/${savedId}`,()=>undefined,item=>{
              setPortfolios(item.configuration.portfolios);setScenarios(item.configuration.scenarios);
              setCalibration(item.configuration.calibration);setComparison(undefined);
              setNotice(`Loaded ${item.name} from dataset ${item.dataset_id}. Re-running uses the available market cache.`);
            }),!savedId)}
          </div>
        </details>
        {comparison && <div className="simulation-actions">
          {button("Download CSV",()=>download("stress-comparison.csv",comparisonCsv(comparison),"text/csv;charset=utf-8"))}
          {button("Download JSON",()=>download("stress-comparison.json",JSON.stringify(comparison,null,2),"application/json"))}
        </div>}
      </section>
      {comparison && <ComparisonResults data={comparison}/>}
    </>}
    {tab===tabs[3] && <>
      <section className="panel" aria-label="Reverse stress controls"><h2>Reverse stress testing</h2>
        <div className="portfolio-controls">
          <label>Shock type<select value={reverseKind} onChange={e=>{
            const mode=e.target.value;
            setReverseKind(mode);setExposure(mode==="factor"?"equity":"SPY");setLower(mode==="yield"?0:-80);setUpper(mode==="yield"?400:0);
          }}><option value="asset">Asset return</option><option value="factor">Factor</option><option value="yield">Treasury yield</option></select></label>
          {reverseKind==="asset" && <label>Asset ticker<input value={exposure} onChange={e=>setExposure(e.target.value.toUpperCase())}/></label>}
          {reverseKind==="factor" && <label>Shock factor<select value={exposure} onChange={e=>{
            const factor=e.target.value;setExposure(factor);setLower(factor.endsWith("_bp")?0:-80);setUpper(factor.endsWith("_bp")?300:0);
          }}>{Object.entries(factorNames).map(([key,label])=><option value={key} key={key}>{label}</option>)}</select></label>}
          {reverseKind==="yield" && <TickerPairs label="Reverse modified durations (years)" value={durations} onChange={setDurations}/>}
          <Numeric label="Target portfolio loss (%)" value={target} min={.01} max={99.99} onChange={setTarget}/>
          <Numeric label={`Lower shock bound (${isBp?"bp":"%"})`} value={lower} onChange={setLower}/>
          <Numeric label={`Upper shock bound (${isBp?"bp":"%"})`} value={upper} onChange={setUpper}/>
        </div>
        {button("Solve reverse stress",()=>run<ReverseResult>("reverse",()=>({...settings(),target_loss:target/100,
          kind:reverseKind==="yield"?"treasury_yield_bp":reverseKind,exposure,
          lower:lower*(isBp?1:.01),upper:upper*(isBp?1:.01),durations:reverseKind==="yield"?pairs(durations,1):{}}),setReverseResult))}
      </section>
      {reverseResult && <ReverseResults data={reverseResult}/>}
    </>}
  </main>;
}
