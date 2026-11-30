"use client";

import {useEffect,useRef,useState} from "react";
import {readWeights} from "../lib/allocation";
import {optimizationMethods,type OptimizationMethod} from "../lib/api";
import type {PortfolioSnapshot} from "../lib/simulation";
import {regimeRequest,type AllocationResult,type CovarianceResult,type RiskResult,type StressResult,type SwitchingResult,
  type TransitionResult,type UncertaintyResult} from "../lib/regime-risk";
import {AllocationResults,ConditionalResults,StressResults,SwitchingResults,TransitionResults,UncertaintyResults} from "./regime-risk-results";

const workspaces = ["Current Regime","Conditional Risk","Dynamic Allocation","Regime Simulation","Transition Explorer","Regime Stress"] as const;
type Workspace = typeof workspaces[number];

function Numeric({label,value,change,min,max,step=1}: {
  label:string;value:number;change:(value:number)=>void;min:number;max:number;step?:number | "any";
}) {
  return <label>{label}<input type="number" value={Number.isNaN(value)?"":value} min={min} max={max} step={step}
    required onChange={event=>change(event.target.valueAsNumber)}/></label>;
}
function WeightsInput({label,value,change,placeholder}: {label:string;value:string;change:(value:string)=>void;placeholder?:string}) {
  return <label>{label}<textarea rows={3} value={value} placeholder={placeholder} spellCheck={false} onChange={e=>change(e.target.value)}/>
    <small>One ticker and weight per line. Total 100%.</small></label>;
}

export function RegimeRiskLaboratory({portfolio}: {portfolio?:PortfolioSnapshot}) {
  const [tab,setTab] = useState<Workspace>(workspaces[0]);
  const [adaptiveWeights,setAdaptiveWeights] = useState<Record<string,number>>();
  const [source,setSource] = useState(portfolio?"snapshot":"manual");
  const [weightText,setWeightText] = useState("SPY 60\nIEF 40");
  const [assetsText,setAssets] = useState(portfolio?Object.keys(portfolio.weights).join(", "):"SPY, IEF, GLD");
  const [states,setStates] = useState(2);
  const [selected,setSelected] = useState(1);
  const [cutoff,setCutoff] = useState("");
  const [training,setTraining] = useState(1000);
  const [estimation,setEstimation] = useState(504);
  const [minimum,setMinimum] = useState(20);
  const [fitSeed,setFitSeed] = useState(42);
  const [forecast,setForecast] = useState(21);
  const [assignment,setAssignment] = useState("weighted");
  const [covariance,setCovariance] = useState("sample");
  const [shrinkage,setShrinkage] = useState(15);
  const [confidence,setConfidence] = useState(portfolio?.confidence??.95);
  const [benchmark,setBenchmark] = useState("SPY");

  const [method,setMethod] = useState<OptimizationMethod>("minimum_variance");
  const [previous,setPrevious] = useState("");
  const [boundsMin,setBoundsMin] = useState(0);
  const [boundsMax,setBoundsMax] = useState(100);
  const [classCap,setClassCap] = useState(100);
  const [cap,setCap] = useState(100);
  const [roll,setRoll] = useState(60);
  const [aversion,setAversion] = useState(4);
  const [cost,setCost] = useState(0);
  const [penalty,setPenalty] = useState(0);
  const [smoothing,setSmoothing] = useState(0);
  const [confidenceFloor,setConfidenceFloor] = useState(0);
  const [persist,setPersist] = useState(1);
  const [spacing,setSpacing] = useState(0);
  const [lastRebalance,setLastRebalance] = useState("");

  const [pathCount,setPathCount] = useState(5000);
  const [days,setDays] = useState(21);
  const [simSeed,setSimSeed] = useState(42);
  const [notional,setNotional] = useState(1_000_000);
  const [distribution,setDistribution] = useState("gaussian");
  const [degrees,setDegrees] = useState(8);
  const [strategy,setStrategy] = useState("buy_and_hold");
  const [rebalance,setRebalance] = useState(5);
  const [initial,setInitial] = useState("predicted");
  const [overrideP,setOverrideP] = useState("");
  const [overrideMatrix,setOverrideMatrix] = useState("");
  const [applyStress,setApplyStress] = useState(false);
  const [dependence,setDependence] = useState("cross_asset_crowding");
  const [strength,setStrength] = useState(35);
  const [volMultiplier,setVolMultiplier] = useState(1.5);

  const [overview,setOverview] = useState<TransitionResult>();
  const [diagnostics,setDiagnostics] = useState<UncertaintyResult>();
  const [conditional,setConditional] = useState<{risk:RiskResult;covariance:CovarianceResult}>();
  const [allocation,setAllocation] = useState<AllocationResult>();
  const [paths,setPaths] = useState<SwitchingResult>();
  const [stress,setStress] = useState<StressResult>();
  const [busy,setBusy] = useState(false);
  const [error,setError] = useState("");
  const request = useRef<AbortController>(null);
  useEffect(()=>()=>request.current?.abort(),[]);

  const weights = source==="snapshot"?portfolio?.weights:source==="adaptive"?adaptiveWeights:readWeights(weightText);
  const assets = assetsText.toUpperCase().split(/[\s,]+/).filter(Boolean);
  const common = {assets, states, selected_state:selected, as_of:cutoff||undefined,training_window:training,
    estimation_window:estimation,minimum_observations:minimum,seed:fitSeed,forecast_horizon:forecast,
    assignment,covariance,shrinkage:shrinkage/100};
  const shock = {mode:dependence,strength:dependence==="none"?0:strength/100,volatility_multiplier:volMultiplier};
  function riskSettings() {
    if (!weights) throw new Error("Enter valid portfolio weights.");
    return {...common,weights,confidence,benchmark:benchmark.trim().toUpperCase()||null};
  }
  async function run(work:(signal:AbortSignal)=>Promise<void>) {
    setError("");setBusy(true);
    request.current?.abort();
    const controller=new AbortController();
    request.current=controller;
    try {
      if (!assets.length||new Set(assets).size!==assets.length) throw new Error("Enter unique calibration assets.");
      await work(controller.signal);
    } catch (err) {
      if(!controller.signal.aborted)setError(err instanceof Error?err.message:"Regime analysis failed.");
    } finally {if(!controller.signal.aborted)setBusy(false);}
  }
  const button = (label:string,action:(signal:AbortSignal)=>Promise<void>) =>
    <button type="button" className="portfolio-optimize" disabled={busy} onClick={()=>void run(action)}>{label}</button>;
  function dependenceControls() {
    return <div className="portfolio-controls">
      <label>Correlation target<select value={dependence} onChange={e=>setDependence(e.target.value)}>
        <option value="none">Unchanged</option><option value="equity_crowding">Equity crowding</option>
        <option value="cross_asset_crowding">Cross-asset crowding</option><option value="equity_bond_reversal">Bond correlation reversal</option>
      </select></label>
      {dependence!=="none" && <Numeric label="Correlation blend (%)" value={strength} change={setStrength} min={0} max={100} step="any"/>}
      <Numeric label="Volatility multiplier" value={volMultiplier} change={setVolMultiplier} min={.01} max={10} step="any"/>
    </div>;
  }
  return <main className="content stress-laboratory regime-risk-laboratory">
    <header className="pagehead"><h1>Regime-Aware Risk</h1></header>
    <div className="stress-tabs" role="group" aria-label="Regime workspace">{workspaces.map(item=>
      <button type="button" key={item} aria-pressed={tab===item} onClick={()=>{setTab(item);setError("");}}>{item}</button>)}</div>
    <section className="panel" aria-label="Regime calibration controls">
      <h2>Portfolio and regime calibration</h2>
      <div className="portfolio-controls">
        <label>Portfolio source<select value={source} onChange={e=>setSource(e.target.value)}>
          <option value="manual">Manual weights</option>{portfolio&&<option value="snapshot">Portfolio Laboratory snapshot</option>}
          {adaptiveWeights&&<option value="adaptive">Selected regime allocation</option>}
        </select></label>
        {source==="manual" && <WeightsInput label="Portfolio weights (%)" value={weightText} change={setWeightText}/>}
        {source!=="manual" && <p>{Object.entries(weights??{}).map(([asset,value])=>`${asset} ${(100*value).toFixed(2)}%`).join(" · ")}</p>}
        <label>Calibration assets<input value={assetsText} onChange={e=>setAssets(e.target.value)}/></label>
        <label>Decision cutoff<input type="date" value={cutoff} onChange={e=>setCutoff(e.target.value)}/></label>
        <label>Latent states<select value={states} onChange={e=>{const k=Number(e.target.value);setStates(k);setSelected(Math.min(selected,k-1));}}>
          {[2,3,4,5].map(k=><option key={k} value={k}>{k}</option>)}</select></label>
        <label>Selected state<select value={selected} onChange={e=>setSelected(Number(e.target.value))}>
          {Array.from({length:states},(_,i)=><option value={i} key={i}>{overview?.states[i] ? `${i} · ${overview.states[i].label}`:i}</option>)}
        </select></label>
        <Numeric label="Forecast steps" value={forecast} change={setForecast} min={1} max={252}/>
        <label>Conditional assignment<select value={assignment} onChange={e=>setAssignment(e.target.value)}>
          <option value="weighted">Filtered probability weights</option><option value="hard">Filtered hard states</option></select></label>
        <label>Conditional covariance<select value={covariance} onChange={e=>setCovariance(e.target.value)}>
          <option value="sample">Sample</option><option value="shrinkage">Diagonal shrinkage</option></select></label>
        {covariance==="shrinkage"&&<Numeric label="Shrinkage (%)" value={shrinkage} change={setShrinkage} min={0} max={100} step="any"/>}
        <label>Tail confidence<select value={confidence} onChange={e=>setConfidence(Number(e.target.value))}>
          {[.90,.95,.975,.99].map(v=><option value={v} key={v}>{v*100}%</option>)}</select></label>
        <label>Benchmark<input value={benchmark} onChange={e=>setBenchmark(e.target.value)}/></label>
      </div>
      <details className="stress-monte"><summary>Calibration windows and seed</summary>
        <div className="portfolio-controls">
          <Numeric label="Training features" value={training} change={setTraining} min={120} max={5000}/>
          <Numeric label="Conditional estimation rows" value={estimation} change={setEstimation} min={30} max={1500}/>
          <Numeric label="Minimum effective observations" value={minimum} change={setMinimum} min={5} max={200}/>
          <Numeric label="HMM seed" value={fitSeed} change={setFitSeed} min={0} max={2147483647}/>
        </div>
      </details>
    </section>
    <div className="stress-status" aria-live="polite">{busy&&<p role="status">Calculating regime calibration…</p>}
      {error&&<p role="alert">{error}</p>}</div>
    {(tab===workspaces[0]||tab===workspaces[4])&&<>
      <section className="panel simulation-actions">
        {button("Fit regime and forecast",async signal=>{setOverview(undefined);setOverview(await regimeRequest("transitions",common,signal));})}
        {button("Measure model uncertainty",async signal=>{setDiagnostics(undefined);setDiagnostics(await regimeRequest("uncertainty",common,signal));})}
      </section>
      {overview&&<TransitionResults data={overview} explore={tab===workspaces[4]}/>}
      {diagnostics&&<UncertaintyResults data={diagnostics}/>}
    </>}
    {tab===workspaces[1]&&<>
      <section className="panel simulation-actions">{button("Calculate conditional risk",async signal=>{
        setConditional(undefined);
        const [risk,covarianceResult]=await Promise.all([regimeRequest<RiskResult>("risk",riskSettings(),signal),
          regimeRequest<CovarianceResult>("covariance",common,signal)]);
        setConditional({risk,covariance:covarianceResult});
      })}</section>
      {conditional&&<ConditionalResults {...conditional}/>}
    </>}
    {tab===workspaces[2]&&<>
      <section className="panel" aria-label="Allocation controls"><h2>Allocation decision rules</h2>
        <div className="portfolio-controls">
          <label>Optimization method<select value={method} onChange={e=>setMethod(e.target.value as OptimizationMethod)}>
            {Object.entries(optimizationMethods).map(([key,label])=><option value={key} key={key}>{label}</option>)}</select></label>
          <WeightsInput label="Prior weights (%)" value={previous} change={setPrevious} placeholder="Optional: SPY 60, IEF 40 on separate lines"/>
          <Numeric label="Minimum asset weight (%)" value={boundsMin} change={setBoundsMin} min={0} max={100} step="any"/>
          <Numeric label="Maximum asset weight (%)" value={boundsMax} change={setBoundsMax} min={0} max={100} step="any"/>
          <Numeric label="Maximum equity exposure (%)" value={classCap} change={setClassCap} min={0} max={100} step="any"/>
          <Numeric label="Maximum turnover (%)" value={cap} change={setCap} min={0} max={100} step="any"/>
          <Numeric label="Rolling window" value={roll} change={setRoll} min={20} max={252}/>
          {method==="mean_variance"&&<Numeric label="Risk aversion" value={aversion} change={setAversion} min={.01} max={10000} step="any"/>}
        </div>
        <details className="stress-monte"><summary>Stability and trading costs</summary>
          <div className="portfolio-controls">
            <Numeric label="Transaction cost (bp per turnover)" value={cost} change={setCost} min={0} max={1000} step="any"/>
            <Numeric label="Turnover penalty" value={penalty} change={setPenalty} min={0} max={10} step="any"/>
            <Numeric label="Prior weight in smoothing (%)" value={smoothing} change={setSmoothing} min={0} max={100} step="any"/>
            <Numeric label="Minimum filtered confidence (%)" value={confidenceFloor} change={setConfidenceFloor} min={0} max={100} step="any"/>
            <Numeric label="State persistence (observations)" value={persist} change={setPersist} min={1} max={40}/>
            <Numeric label="Minimum rebalance spacing (calendar days)" value={spacing} change={setSpacing} min={0} max={252}/>
            <label>Previous rebalance date<input type="date" value={lastRebalance} onChange={e=>setLastRebalance(e.target.value)}/></label>
          </div>
        </details>
        {button("Compare allocations",async signal=>{
          setAllocation(undefined);
          const prior=previous.trim()?readWeights(previous):undefined;
          if(prior===null)throw new Error("Enter valid prior weights.");
          if(cap<100&&!prior)throw new Error("A turnover cap requires prior weights.");
          setAllocation(await regimeRequest("optimize",{...common,method,confidence,risk_aversion:aversion,rolling_window:roll,
            constraints:{default_weight:{minimum:boundsMin/100,maximum:boundsMax/100},asset_classes:{Equities:{maximum:classCap/100}},
              previous_weights:prior,max_turnover:prior?cap/100:undefined},minimum_confidence:confidenceFloor/100,smoothing:smoothing/100,
            turnover_penalty:penalty,transaction_cost_bps:cost,minimum_rebalance_days:spacing,last_rebalanced:lastRebalance||undefined,
            persistence:persist},signal));
        })}
      </section>
      {allocation&&<AllocationResults data={allocation} onUse={next=>{
        setAdaptiveWeights(next);setSource("adaptive");setAssets(Object.keys(next).join(", "));setTab("Conditional Risk");
      }}/>}
    </>}
    {tab===workspaces[3]&&<>
      <section className="panel" aria-label="Markov simulation controls"><h2>Markov-switching simulation</h2>
        <div className="portfolio-controls">
          <Numeric label="Simulation count" value={pathCount} change={setPathCount} min={1000} max={100000}/>
          <Numeric label="Simulation horizon" value={days} change={setDays} min={1} max={252}/>
          <Numeric label="Simulation seed" value={simSeed} change={setSimSeed} min={0} max={4294967295}/>
          <Numeric label="Portfolio notional" value={notional} change={setNotional} min={.01} max={1e15} step="any"/>
          <label>Conditional distribution<select value={distribution} onChange={e=>setDistribution(e.target.value)}>
            <option value="gaussian">Gaussian</option><option value="student_t">Student-t</option></select></label>
          {distribution==="student_t"&&<Numeric label="Student-t degrees of freedom" value={degrees} change={setDegrees} min={2.01} max={1000} step="any"/>}
          <label>Initial regime distribution<select value={initial} onChange={e=>setInitial(e.target.value)}>
            <option value="predicted">One step ahead</option><option value="filtered">Filtered now</option><option value="persistent">Persist in selected state</option>
            <option value="custom">Custom probabilities</option></select></label>
          <label>Portfolio strategy<select value={strategy} onChange={e=>setStrategy(e.target.value)}>
            <option value="buy_and_hold">Buy and hold</option><option value="periodic">Periodic rebalancing</option></select></label>
          {strategy==="periodic"&&<Numeric label="Rebalance interval" value={rebalance} change={setRebalance} min={1} max={252}/>}
        </div>
        <details className="stress-monte"><summary>Transition overrides and covariance stress</summary>
          <div className="portfolio-controls">
            {initial==="custom"&&<label>Initial probabilities (JSON)<input placeholder="[0.6, 0.4]" value={overrideP}
              onChange={e=>setOverrideP(e.target.value)}/></label>}
            <label>Transition matrix (JSON)<textarea rows={3} value={overrideMatrix} placeholder="Leave blank for fitted probabilities"
              onChange={e=>setOverrideMatrix(e.target.value)}/></label>
            <label className="stress-inline"><input type="checkbox" checked={applyStress} onChange={e=>setApplyStress(e.target.checked)}/>Apply covariance shock</label>
          </div>
          {applyStress&&dependenceControls()}
        </details>
        {button("Run switching simulation",async signal=>{
          setPaths(undefined);
          const p=initial==="persistent"?Array.from({length:states},(_,i)=>i===selected?1:0):
            initial==="custom"?JSON.parse(overrideP):undefined;
          const matrix=initial==="persistent"?Array.from({length:states},(_,i)=>Array.from({length:states},(_,j)=>i===j?1:0)):
            overrideMatrix.trim()?JSON.parse(overrideMatrix):undefined;
          setPaths(await regimeRequest("simulate",{...riskSettings(),model:distribution,degrees_of_freedom:degrees,simulations:pathCount,
            horizon:days,simulation_seed:simSeed,notional,strategy,rebalance_interval:strategy==="periodic"?rebalance:undefined,
            initial_type:initial==="filtered"?"filtered":"predicted",initial_probabilities:p,transition_matrix:matrix,
            dependence:applyStress?shock:undefined},signal));
        })}
      </section>
      {paths&&<SwitchingResults data={paths}/>}
    </>}
    {tab===workspaces[5]&&<>
      <section className="panel" aria-label="Regime stress controls"><h2>Conditional stress comparisons</h2>
        <p>Compare one-day distributional risk. The forecast steps control the Calm-to-high-volatility bridge.</p>
        {dependenceControls()}
        {button("Compare regime stress",async signal=>{
          setStress(undefined);setStress(await regimeRequest("stress",{...riskSettings(),dependence:shock,persistent_days:forecast},signal));
        })}
      </section>
      {stress&&<StressResults data={stress}/>}
    </>}
  </main>;
}
