"use client";

import {jobEndpoint} from "../lib/analytics-jobs";
import {useState} from "react";
import {Activity,ArrowUpRight,Download} from "lucide-react";
import type {PortfolioAsset} from "../lib/api";
import {
  buildRevision,endpoint,type Backtest,type ComparisonResult,type CoverageCatalog,type DatasetInfo,type DependencyData,
  type FactorAnalysis,type HistoryData,type OptimizationResult,type PortfolioSnapshot,type ReverseResult,type SimulationResult,type StressCovariance,type Summary,
} from "../lib/dashboard-api";
import {dashboardInputs,initialConfig,matchingTailInputs,optimizationInput,researchCsv,validateConfig,type DashboardConfig} from "../lib/dashboard-state";
import type {AllocationResult,CovarianceResult,RiskResult,SwitchingResult,TransitionResult} from "../lib/regime-risk";
import {useDashboardPanel,type DashboardPanel} from "../lib/use-dashboard-panel";
import {download,type CovarianceResult as CovStress,type Scenario} from "../lib/stress";
import {AllocationResults,RiskTable} from "./regime-risk-results";
import {Factors,ReverseResults} from "./stress-results";
import {AttributionPlots} from "./stress-charts";
import {PortfolioConfiguration,RiskNumber} from "./risk-dashboard-config";
import {DependenciesCharts,ExposureCharts,HistoricalCharts,MatrixChart,RegimeRibbon,RegimeTimeline} from "./risk-dashboard-charts";
import {BacktestResults,HistoricalTails,MonteCarloResults,RegimeSimulationComparison,TailMethods} from "./risk-dashboard-tail";
import {MetricGrid,num,Panel,pct,Warnings} from "./risk-dashboard-ui";

const loaders = {
  assets:endpoint<PortfolioAsset[]>("/api/assets",true),
  dataset:endpoint<DatasetInfo>("/api/datasets/current",true),
  optimization:endpoint<OptimizationResult>("/api/portfolio/optimize"),
  risk:endpoint<Summary>("/api/risk"),
  history:endpoint<HistoryData>("/api/risk/dashboard/history"),
  backtest:endpoint<Backtest>("/api/risk/backtest"),
  dependencies:endpoint<DependencyData>("/api/risk/dashboard/dependencies"),
  transitions:endpoint<TransitionResult>("/api/regime-risk/transitions"),
  regimeRisk:endpoint<RiskResult>("/api/regime-risk/risk"),
  regimeCovariance:endpoint<CovarianceResult>("/api/regime-risk/covariance"),
  regimeAllocation:endpoint<AllocationResult>("/api/regime-risk/optimize"),
  simulation:jobEndpoint<SimulationResult>("simulation.run"),
  switching:jobEndpoint<SwitchingResult>("regime.simulate"),
  factor:endpoint<FactorAnalysis>("/api/stress/factors"),
  coverage:endpoint<CoverageCatalog>("/api/stress/historical/coverage"),
  stress:jobEndpoint<ComparisonResult>("stress.compare"),
  stressedCovariance:endpoint<StressCovariance>("/api/stress/covariance"),
  reverse:endpoint<ReverseResult>("/api/stress/reverse"),
};
const groups=["Summary","Exposures","History & tails","Monte Carlo","Stress scenarios","Regime comparison","Cross-asset","Reproducibility"] as const;
type Group=typeof groups[number];

function startFrom(snapshot?:PortfolioSnapshot):DashboardConfig {
  return snapshot?{...initialConfig,source:"laboratory",assets:Object.keys(snapshot.weights),weights:snapshot.weights,
    method:snapshot.method??initialConfig.method,covariance:snapshot.covariance,
    window:Math.max(30,Math.min(1500,snapshot.estimation_window)),confidence:snapshot.confidence??initialConfig.confidence}:initialConfig;
}
function runButton<T>(panel:DashboardPanel<T>,label:string) {
  return <button type="button" className="portfolio-optimize" disabled={panel.input===null||panel.status==="loading"} onClick={panel.run}>{label}</button>;
}

function StressTable({data}: {data:ComparisonResult}) {
  const [choice,setChoice]=useState("");
  const results=data.rows.filter(row=>row.result);
  const row=results.find(row=>row.scenario===choice)??results[0];
  const loss=results.flatMap(({result})=>result&&"return_fraction" in result?[-result.return_fraction]:[]);
  return <>
    <MetricGrid items={[{label:"Worst modeled loss",value:loss.length?pct(Math.max(0,...loss)):"Unavailable",
      note:"Across selected historical replays and deterministic price shocks."}]}/>
    <div className="risk-table-scroll"><table className="portfolio-bounds">
      <thead><tr><th>Scenario</th><th>Result type</th><th>Return</th><th>P&L</th><th>Drawdown</th><th>Coverage / status</th></tr></thead>
      <tbody>{data.rows.map(row=>{const r=row.result;return <tr key={row.scenario}><th>{row.scenario}</th>
        <td>{r?.metadata.model.replaceAll("_"," ")??"Unavailable"}</td>
        <td>{pct(r&&"return_fraction" in r?r.return_fraction:null)}</td><td>{num(r&&"monetary_pnl" in r?r.monetary_pnl:null)}</td>
        <td>{pct(r&&"maximum_drawdown" in r?r.maximum_drawdown:null)}</td>
        <td>{row.error??(r&&"coverage" in r?`${r.coverage.observations} observed rows`:"Modeled shock")}</td></tr>;})}</tbody>
    </table></div>
    {row&&<><label className="risk-field">Inspect scenario<select value={row.scenario} onChange={e=>setChoice(e.target.value)}>
      {results.map(item=><option key={item.scenario}>{item.scenario}</option>)}</select></label>
      <details className="risk-warnings"><summary>Applied scenario assumptions</summary><ul>
        {row.result?.metadata.assumptions.map(item=><li key={item}>{item}</li>)}</ul>
        <pre>{JSON.stringify(row.result?.metadata.configuration,null,2)}</pre></details>
      {row.result&&"return_fraction" in row.result&&<AttributionPlots assets={row.result.assets}/>}
    </>}
  </>;
}

function CovarianceStress({data}: {data:CovStress}) {
  return <div className="risk-table-scroll"><table className="portfolio-bounds"><thead><tr><th>Measure</th><th>Baseline</th><th>Stressed</th></tr></thead>
    <tbody>{([["Annualized volatility","annualized_volatility"],["One-day Gaussian VaR","gaussian_var"],["One-day Gaussian ES","gaussian_es"]] as const)
      .map(([label,key])=><tr key={key}><th>{label}</th><td>{pct(data.baseline[key])}</td><td>{pct(data.stressed[key])}</td></tr>)}</tbody>
  </table><Warnings values={data.metadata.warnings}/></div>;
}

export function RiskIntelligenceDashboard({snapshot,onOpen}: {
  snapshot?:PortfolioSnapshot;onOpen:(page:string,portfolio?:PortfolioSnapshot)=>void;
}) {
  const [config,setConfig]=useState(()=>startFrom(snapshot));
  const update=(change:Partial<DashboardConfig>)=>setConfig(current=>({...current,...change}));
  const [group,setGroup]=useState<Group>("Summary");
  const [visited,setVisited]=useState<Set<Group>>(()=>new Set(["Summary"]));
  const [pair,setPair]=useState<[string,string]>(["SPY","IEF"]);
  const [scenarioKeys,setScenarioKeys]=useState(["covid_2020","inflation_2022"]);
  const [presets,setPresets]=useState(["equity_bond_selloff"]);
  const [stressMultiplier,setMultiplier]=useState(1.5);
  const [stressBlend,setBlend]=useState(35);
  const [targetLoss,setTargetLoss]=useState(10);
  const [reverseAsset,setReverseAsset]=useState("SPY");
  const [factorSet,setFactorSet]=useState("market");
  const [covarianceView,setCovarianceView]=useState("mixture");
  const [exportStatus,setExportStatus]=useState("");
  const has=(name:Group)=>visited.has(name);
  const selectGroup=(name:Group)=>{setGroup(name);setVisited(current=>new Set([...current,name]));};
  const assetCatalog=useDashboardPanel({},loaders.assets,false,0);
  const dataset=useDashboardPanel(has("Reproducibility")?{}:null,loaders.dataset);
  const error=validateConfig(config);
  const feasiblePortfolio=validateConfig({...initialConfig,source:config.source,assets:config.assets,weights:config.weights})===null;
  const optimizer=useDashboardPanel(config.source==="optimized"&&feasiblePortfolio&&Number.isInteger(config.window)
    ?optimizationInput(config):null,loaders.optimization);
  const weights=feasiblePortfolio?(config.source==="optimized"?optimizer.data?.weights:config.weights):undefined;
  const candidate=dashboardInputs(config,weights??{});
  const risk=useDashboardPanel(weights?candidate.risk:null,loaders.risk);
  const history=useDashboardPanel(weights&&(has("History & tails")||has("Exposures"))?candidate.history:null,loaders.history);
  const backtest=useDashboardPanel(weights&&has("History & tails")&&history.data?{...candidate.backtest,forecast_from:history.data.display_start}:null,loaders.backtest);
  const transitions=useDashboardPanel(feasiblePortfolio?candidate.transitions:null,loaders.transitions);
  const regimeRisk=useDashboardPanel(weights&&has("Regime comparison")?candidate.regimeRisk:null,loaders.regimeRisk);
  const regimeCovariance=useDashboardPanel(feasiblePortfolio&&(has("Regime comparison")||has("Cross-asset"))?
    candidate.regimeCovariance:null,loaders.regimeCovariance);
  const regimeAllocation=useDashboardPanel(weights&&has("Regime comparison")?candidate.regimeAllocation:null,loaders.regimeAllocation,true);
  const validPair=pair[0]!==pair[1]&&pair.every(asset=>config.assets.includes(asset))?pair:
    config.assets.length>=2?[config.assets[0],config.assets[1]]:undefined;
  const dependencies=useDashboardPanel(feasiblePortfolio&&has("Cross-asset")?{...candidate.dependencies,pair:validPair}:null,loaders.dependencies);
  const simulation=useDashboardPanel(weights?candidate.simulation:null,loaders.simulation,true);
  const switching=useDashboardPanel(weights?candidate.switching:null,loaders.switching,true);
  const factor=useDashboardPanel(weights&&has("Exposures")?{...candidate.factor,
    factors:factorSet==="macro"?["yield_curve_bp","credit_spread_bp"]:["equity","dollar","commodity"]}:null,loaders.factor,true);
  const coverage=useDashboardPanel(weights&&has("Stress scenarios")?{assets:config.assets,benchmark:config.benchmark}:null,loaders.coverage);
  const catalog=coverage.data?.scenarios??[];
  const eligible=catalog.filter(row=>row.available&&(!config.asOf||row.end<=config.asOf));
  const selected=eligible.filter(row=>scenarioKeys.includes(row.scenario));
  const specs:Scenario[]=[...selected.map((row):Scenario=>({name:row.label,historical:{scenario:row.scenario,benchmark:config.benchmark}})),
    ...presets.map((id):Scenario=>({name:coverage.data?.presets[id]??id,shock:{presets:[id],asset_shocks:{},
      factor_shocks:{},treasury_yield_bp:0,durations:{},allow_overlap:false}}))];
  const stressed=useDashboardPanel(weights&&coverage.data&&specs.length>0?{portfolios:[{...candidate.stress.portfolio,name:"Dashboard portfolio"}],
    scenarios:specs,calibration:candidate.stress.calibration}:null,loaders.stress,true);
  const covarianceStress=useDashboardPanel(weights&&has("Stress scenarios")?{...candidate.stress,
    dependence:{mode:"cross_asset_crowding",strength:stressBlend/100,volatility_multiplier:stressMultiplier}}:null,loaders.stressedCovariance,true);
  const reverseOptions=Object.keys(weights??{}).filter(ticker=>weights![ticker]>0);
  const exposure=reverseOptions.includes(reverseAsset)?reverseAsset:reverseOptions[0];
  const reverse=useDashboardPanel(weights&&has("Stress scenarios")&&exposure?{...candidate.stress,kind:"asset",exposure,
    lower:-.95,upper:0,target_loss:targetLoss/100}:null,loaders.reverse,true);

  const rm=risk.data?.metadata;
  const sm=simulation.data?.metadata;
  const matched=rm&&sm&&weights&&rm.estimation_start===sm.estimation_start&&rm.estimation_end===sm.estimation_end&&rm.observations===sm.observations&&
    sm.notional===config.notional&&rm.covariance_estimator===sm.covariance_estimator&&matchingTailInputs(
      {horizon:rm.horizon_observations,confidence:rm.confidence,dataset:rm.dataset_id,
        weights:(rm.assumptions.portfolio_weights??weights) as typeof weights},
      {horizon:sm.horizon,confidence:sm.confidence,dataset:sm.dataset_id,weights:sm.weights})?simulation.data:undefined;
  const snapshotForLab=weights?{weights,covariance:config.covariance,estimation_window:config.window,
    confidence:config.confidence,method:config.source==="optimized"?config.method:undefined}:undefined;
  const sourceForCharts=history.data&&risk.data?.metadata.dataset_id===history.data.metadata.dataset_id?risk.data:undefined;
  const matchingRegime=history.data&&transitions.data?.metadata.dataset_id===history.data.metadata.dataset_id?transitions.data:undefined;
  const revision=buildRevision();

  const records:Record<string,DashboardPanel<unknown>>={optimization:optimizer,portfolioRisk:risk,history,backtest,transitions,regimeRisk,
    regimeCovariance,regimeAllocation,simulation,switching,stress:stressed,covarianceStress,reverse,dependencies,factor,
    sourceDataset:dataset,stressCoverage:coverage};
  const available=Object.entries(records).filter(([,panel])=>panel.status==="ready");
  function exportResults(format:"json"|"csv") {
    if(!weights)return;
    const exported={schema:"risk-dashboard-v1",exported_at:new Date().toISOString(),git_commit:revision,
      source_provenance:dataset.data??null,
      configuration:{...config,weights},assumptions:{return_frequency:"daily",rebalancing:"daily"},
      panels:Object.fromEntries(available.map(([name,panel])=>[name,{request:panel.input,received_at:panel.completed,result:panel.data}])),
      unavailable:Object.fromEntries(Object.entries(records).filter(([,panel])=>panel.status!=="ready")
        .map(([name,panel])=>[name,{status:panel.status,error:panel.error}]))};
    if(format==="csv")download("risk-dashboard.csv",researchCsv(exported),"text/csv;charset=utf-8");
    else download("risk-dashboard.json",JSON.stringify(exported,null,2),"application/json");
    setExportStatus(`Exported ${available.length} current panel results.`);
  }

  return <main className="content risk-workspace">
    <header className="pagehead"><div><small>CROSS-ASSET INTELLIGENCE</small><h1>Risk Intelligence Dashboard</h1></div>
      <Activity aria-hidden="true" size={21}/></header>
    <PortfolioConfiguration config={config} onUpdate={update} assets={assetCatalog.data??[]} weights={weights} laboratory={snapshot}
      error={error} optimization={optimizer}/>
    {assetCatalog.status==="error"&&<div role="alert" className="risk-message">{assetCatalog.error}
      <button className="portfolio-optimize" onClick={assetCatalog.run}>Retry asset list</button></div>}
    <nav className="risk-tabs" aria-label="Risk dashboard workspaces">{groups.map(name=><button type="button"
      key={name} aria-pressed={group===name} onClick={()=>selectGroup(name)}>{name}</button>)}</nav>
    {group==="Summary"&&<>
      <Panel title="Executive risk summary" topic="PORTFOLIO" panel={risk} method={{
        meta:rm,definition:"Executive metrics on the same weights, valuation date, and daily sampling basis.",
        formula:"σ = √(252 · wᵀΣw); VaR = Qc(horizon loss)",
        assumptions:"Historical and Gaussian fits use compounded trailing horizon losses. Gaussian Monte Carlo compounds independently drawn daily asset vectors.",
        limits:"Drawdown and Sharpe describe the estimation sample. Simulation estimates are conditional on the fitted model.",
      }}>{data=>{
        const m=data.metrics;
        const meta=data.metadata;
        const regime=transitions.data?.states[transitions.data.current_state]?.label;
        return <><MetricGrid items={[
          {label:"Portfolio notional",value:num(config.notional),note:"Notional units"},
          {label:"Annualized volatility",value:pct(m.annualized_volatility),note:config.covariance},
          {label:"Historical VaR",value:pct(m.historical_var),note:`${config.horizon} trading days · ${pct(config.confidence)}`},
          {label:"Gaussian VaR",value:pct(m.gaussian_var),note:"Fitted to horizon losses"},
          {label:"Monte Carlo VaR",value:pct(matched?.metrics.var.estimate),note:matched?"Matched explicit run":"Run a matching simulation"},
          {label:"Historical Expected Shortfall",value:pct(m.historical_es),note:"Mean upper tail loss"},
          {label:"Maximum drawdown",value:pct(m.max_drawdown),note:"Estimation window"},
          {label:"Sharpe ratio",value:num(m.sharpe_ratio),note:"Annualized, zero risk-free rate"},
          {label:"Portfolio beta",value:num(m.beta),note:config.benchmark??"No benchmark selected"},
          {label:"Diversification ratio",value:num(data.decomposition.diversification_ratio)},
          {label:"Current market regime",value:regime??"Unavailable",note:regime?`Filtered through ${transitions.data?.metadata.decision_timestamp}`:undefined},
        ]}/>
        <p className="risk-timestamp" data-testid="summary-calibration">{meta.estimation_start} to {meta.estimation_end} · {meta.observations} complete daily rows ·
          {" "}{meta.horizon_observations}-day loss horizon · {pct(meta.confidence)} confidence</p>
        <TailMethods risk={data} simulation={matched}/>
        <Warnings values={meta.warnings}/></>;
      }}</Panel>
      <Panel title="Market regime overview" topic="HMM" panel={transitions} method={{
        meta:transitions.data?.metadata,definition:"Filtered probabilities represent the current state given observations available through the decision close.",
        formula:"pₜ₊ₕ = pₜPʰ",assumptions:"Time-homogeneous transition probabilities. States ordered by fitted market volatility.",
        limits:"State labels are relative to the fitted model. High confidence does not remove model uncertainty.",
        horizon:`${config.horizon} forecast steps`,sample:`${transitions.data?.timeline.length??0} filtered rows`,
      }}>{data=><><RegimeRibbon data={data}/><p>Classification uncertainty (normalized entropy) {pct(data.normalized_entropy)}.
        Hindsight-smoothed history is available in the Regime-Aware Risk laboratory.</p>
        <RegimeTimeline data={data}/><Warnings values={data.metadata.warnings}/>
        <button className="risk-link" onClick={()=>selectGroup("Regime comparison")}>Compare conditional risk <ArrowUpRight size={14}/></button></>}</Panel>
    </>}
    {group==="Exposures"&&<>
      <Panel title="Portfolio exposures and concentration" panel={risk} method={{meta:rm,
        definition:"Capital weights, component volatility, signed risk shares, and benchmark exposures.",
        formula:"CRCᵢ = wᵢ(Σw)ᵢ/σ; HHI = Σwᵢ²",
        assumptions:"Risk contributions use the selected annualized covariance. Beta uses paired daily portfolio and benchmark returns.",
        limits:"Negative risk contributions describe offsets at the estimated weights and covariance. Betas and correlations are historical."
      }}>{data=><ExposureCharts risk={data} history={history.data} assets={assetCatalog.data??[]}/>}</Panel>
      <Panel title="Factor exposures" panel={factor} waiting="Fit factor sensitivities for the selected holdings." method={{
        definition:"Portfolio and asset exposures use the Phase 5 daily multivariate regression.",
        formula:"rᵢ = αᵢ + βᵢᵀf + εᵢ",assumptions:"ETF proxies for equity, dollar and commodity factors. Macro factors use lagged FRED observations in basis points.",
        limits:"Coefficients are historical and can be unstable. Macro fits require sufficient FRED data.",
        meta:{estimation_start:factor.data?.fit.start,estimation_end:factor.data?.fit.end,observations:factor.data?.fit.observations},
      }} controls={<div className="risk-inline"><label>Factor set <select value={factorSet} onChange={e=>setFactorSet(e.target.value)}>
        <option value="market">Equity, dollar, commodity</option><option value="macro">Treasury slope and credit spread</option></select></label>
        {runButton(factor,"Fit factor exposures")}</div>}>
        {data=><><dl className="risk-stat-list">{Object.keys(data.fit.units).map(key=><div key={key}><dt>{key} loading</dt>
          <dd>{num(Object.entries(data.fit.assets).reduce((sum,[asset,row])=>sum+(weights?.[asset]??0)*row.coefficients[key],0),5)}</dd></div>)}</dl>
          <Factors fit={data.fit}/></>}
      </Panel>
    </>}
    {group==="History & tails"&&<>
      <Panel title="Historical portfolio and rolling risk" panel={history} method={{meta:history.data?.metadata,
        definition:"Indexed market paths, peak-to-trough drawdowns, and sliding-window realized estimates.",
        formula:"Vₜ = Vₜ₋₁ · (1+wᵀrₜ)",assumptions:"Fixed target weights and historical prices. Portfolio and benchmark comparison uses paired dates.",
        limits:"Date range bounds chart display and the backtest. Current as-of estimates use the trailing estimation window. Gaps are retained.",
      }}>{data=><><p>Displayed {data.display_start} to {data.display_end}. Move a date cursor or zoom to coordinate the charts.</p>
        <HistoricalCharts data={data} regime={matchingRegime} backtest={backtest.data}/><Warnings values={data.metadata.warnings}/></>}</Panel>
      <Panel title="Tail distributions and sensitivity" panel={history} method={{meta:history.data?.metadata,
        definition:"Historical return and loss bins and upper-tail estimates across confidence levels.",
        formula:"VaR = inf{x : F(x) ≥ c}; ES = upper-tail mean",
        assumptions:"Complete compounded horizon returns from the selected as-of estimation sample.",
        limits:"Longer horizons leave fewer effectively independent tail observations.",
      }}>{data=><HistoricalTails history={data} risk={sourceForCharts} simulation={matched}/>}</Panel>
      <Panel title="VaR backtesting" panel={backtest} method={{meta:backtest.data?.metadata,
        definition:"Historical VaR forecasts evaluated against subsequent realized losses.",
        assumptions:"Training ends before each forecast period. Realized horizons do not overlap. Holdings are a fixed hypothetical allocation.",
        limits:"Likelihood-ratio tests are asymptotic. Few violations or correlated losses can limit inference.",
      }}>{data=><BacktestResults data={data} showTimeline={!history.data}/>}</Panel>
    </>}
    {group==="Monte Carlo"&&<>
      <Panel title="Portfolio Monte Carlo" panel={simulation} waiting="Set path count and run the simulation."
        controls={<div className="risk-inline"><RiskNumber label="Simulation paths" value={config.paths}
          onChange={paths=>update({paths})} min={1000} max={100000}/>{runButton(simulation,"Run simulation")}</div>}
        method={{meta:{estimation_start:sm?.estimation_start,estimation_end:sm?.estimation_end,observations:sm?.observations},
          definition:"Gaussian draws transform correlated daily asset returns into portfolio wealth paths.",
          formula:"r = μ + Lz; LLᵀ = Σ",assumptions:"Historical daily drift and selected covariance, daily rebalancing, no transaction costs.",
          limits:"Conditional parameter risk is not captured by Monte Carlo sampling intervals. A rare invalid draw returns a model error.",
          covariance:config.covariance,confidence:pct(config.confidence),horizon:`${config.horizon} trading days`,
        }}>{data=><MonteCarloResults data={data}/>}</Panel>
      <Panel title="Baseline versus regime switching" panel={switching} waiting="Run the paired unconditional and Markov-switching paths."
        controls={runButton(switching,"Run regime comparison")} method={{
          meta:switching.data?.metadata,definition:"State-dependent daily return draws with transition probabilities from the fitted HMM.",
          assumptions:"Both Phase 6 runs share seed, notional, horizon and weights. The Phase 6 sample comparator is separate from the configurable Phase 4 fit.",
          limits:"Differences describe this conditional model. Fitted probabilities and covariance can change in a later sample.",
          covariance:`Baseline: sample; state draws: ${config.regimeEstimator}`,
          sample:switching.data?`${switching.data.baseline.metadata.observations} baseline observations; ${num(switching.data.switching.metadata.simulations,0)} paths per model`:undefined,
          confidence:pct(config.confidence),horizon:`${config.horizon} trading days`,
        }}>{data=><RegimeSimulationComparison data={data}/>}</Panel>
    </>}
    {group==="Stress scenarios"&&<>
      <Panel title="Scenario availability" panel={coverage} method={{
        definition:"Checks daily quote coverage for each selected asset and benchmark before offering a historical replay.",
        assumptions:"Preset dates are fixed research windows. A valuation cutoff restricts scenarios to dates already observed.",
        limits:"Some ETFs lack early or complete history. Scenario windows are distinct from the dashboard’s historical chart range.",
      }}>{data=><>
        <label className="risk-field">Historical crisis scenarios<select multiple size={5} value={scenarioKeys} onChange={e=>
          setScenarioKeys(Array.from(e.target.selectedOptions,option=>option.value).slice(0,5))}>
          {catalog.map(row=><option key={row.scenario} value={row.scenario} disabled={!eligible.includes(row)}>
            {row.label}{eligible.includes(row)?` · ${row.observations} rows`:` · ${row.reason??"ends after cutoff"}`}</option>)}
        </select><small>Choose up to five windows.</small></label>
        <label className="risk-field">Hypothetical shock presets<select multiple size={5} value={presets} onChange={e=>
          setPresets(Array.from(e.target.selectedOptions,option=>option.value).slice(0,3))}>
          {Object.entries(data.presets).map(([key,name])=><option key={key} value={key}>{name}</option>)}</select>
          <small>Choose up to three shocks.</small></label>
        <button type="button" className="risk-link" onClick={()=>onOpen("stress",snapshotForLab)}>Open Stress Testing Laboratory <ArrowUpRight size={14}/></button>
      </>}</Panel>
      <Panel title="Crisis and hypothetical comparison" panel={stressed} controls={runButton(stressed,"Compare stress scenarios")}
        waiting="Choose available scenarios, then compare modeled results." method={{
          definition:"Replays historical returns and applies deterministic price or factor shocks. These are distinct scenario types.",
          assumptions:"Current holdings are applied hypothetically to historical conditions with daily target rebalancing.",
          limits:"Worst modeled loss is the largest in the selected set. Scenario severity is not a probability.",
        }}>{data=><StressTable data={data}/>}</Panel>
      <Panel title="Baseline and stressed distributional risk" panel={covarianceStress}
        controls={<div className="risk-inline"><RiskNumber label="Correlation blend (%)" value={stressBlend} min={0} max={100} step="any" onChange={setBlend}/>
          <RiskNumber label="Volatility multiplier" value={stressMultiplier} min={.01} max={10} step="any" onChange={setMultiplier}/>
          {runButton(covarianceStress,"Run covariance stress")}</div>} method={{
          definition:"PSD-preserving correlation blend and volatility rescaling, with one-day Gaussian tails.",
          formula:"Σ′ = D′[(1−λ)R + λRtarget]D′",assumptions:"Same weights, valuation window and confidence. The target has perfect positive cross-asset dependence.",
          limits:"Distributional stress is separate from immediate P&L and from the executive horizon comparison.",
          horizon:"1 daily period",confidence:pct(config.confidence),covariance:config.covariance,
          meta:{estimation_start:covarianceStress.data?.estimation_start,estimation_end:covarianceStress.data?.estimation_end,observations:covarianceStress.data?.observations},
        }}>{data=><CovarianceStress data={data}/>}</Panel>
      <Panel title="Reverse stress" panel={reverse} controls={<div className="risk-inline">
        <label>Reverse shock asset<select value={exposure??""} onChange={e=>setReverseAsset(e.target.value)}>
          {reverseOptions.map(asset=><option key={asset}>{asset}</option>)}</select></label>
        <RiskNumber label="Target portfolio loss (%)" value={targetLoss} min={.01} max={99.99} step="any" onChange={setTargetLoss}/>
        {runButton(reverse,"Solve reverse shock")}</div>} method={{
          definition:"Finds a single asset return shock that reaches a target portfolio loss within −95% to zero.",
          formula:"−wᵢsᵢ = target loss",assumptions:"Other asset returns remain unchanged.",limits:"A target can be unreachable within the bounds.",
        }}>{data=><ReverseResults data={data}/>}</Panel>
    </>}
    {group==="Regime comparison"&&<>
      <Panel title="Regime-conditioned risk comparison" panel={regimeRisk} method={{meta:regimeRisk.data?.metadata,
        definition:"Conditional and predictive daily portfolio loss distributions from the selected HMM calibration.",
        formula:"Σ = Σₖ pₖ[Σₖ + (μₖ−μ)(μₖ−μ)ᵀ]",
        assumptions:"Filtered observations estimate state moments. Forward occupation probabilities mix the complete loss distribution.",
        limits:"One-day tails use a different horizon than the executive panel when the global horizon exceeds one day. Rare states may lack effective observations.",
        horizon:"1 daily period",covariance:config.regimeEstimator,confidence:pct(config.confidence),
      }}>{data=><><RiskTable name="Unconditional, current, selected and mixture" values={[
        ["Unconditional",data.unconditional],["Current filtered state",data.current],
        [`Selected state ${config.state}`,data.states[config.state]??null],["Predictive mixture",data.mixture],
        ...data.states.flatMap((state,index):[string,typeof state][]=>index===config.state?[]:[[`State ${index} · ${state?.label??"Unavailable"}`,state]]),
      ]}/><Warnings values={data.metadata.warnings}/></>}</Panel>
      <Panel title="Static and regime-aware portfolio allocation" panel={regimeAllocation}
        controls={runButton(regimeAllocation,"Compare regime allocations")} method={{
          meta:regimeAllocation.data?.metadata,definition:"The existing optimizer compares static, rolling, hard-state and predictive allocations.",
          assumptions:"Long only, fully invested. Each allocation is evaluated on a common risk basis within the regime engine.",
          limits:"This is a conditional allocation comparison. It does not establish out-of-sample performance.",
        }}>{data=><AllocationResults data={data} onUse={newWeights=>update({source:"adaptive",weights:newWeights})}/>}</Panel>
      <Panel title="Regime-switching simulation risk" panel={switching}
        controls={runButton(switching,"Run switching risk comparison")} method={{
          meta:switching.data?.metadata,definition:"Paired independent and state-switching portfolio path distributions.",
          assumptions:"Identical simulation settings and portfolio, with a time-homogeneous fitted transition matrix.",
          limits:"Statistical and model uncertainty remain.",covariance:`Baseline: sample; state draws: ${config.regimeEstimator}`,
          sample:switching.data?`${switching.data.baseline.metadata.observations} baseline observations; ${num(switching.data.switching.metadata.simulations,0)} paths per model`:undefined,
          confidence:pct(config.confidence),horizon:`${config.horizon} trading days`,
        }}>{data=><RegimeSimulationComparison data={data}/>}</Panel>
    </>}
    {group==="Cross-asset"&&<>
      <Panel title="Cross-asset dependencies" panel={dependencies} method={{
        meta:dependencies.data?.metadata,definition:"Selected-universe covariance and implied correlation, rolling pair correlation, and recent network.",
        formula:"ρᵢⱼ = Σᵢⱼ / √(ΣᵢᵢΣⱼⱼ)",
        assumptions:"Covariance uses the global model with the rolling model fixed at 20 periods. The independent correlation control changes the pair and graph window.",
        limits:"Changes in statistical dependence do not identify causal exposure. Recent averages compare adjacent complete windows.",
      }} controls={<div className="risk-inline">
        <RiskNumber label="Rolling correlation window" value={config.correlationWindow}
          min={10} max={252} onChange={correlationWindow=>update({correlationWindow})}/>
        {validPair&&([0,1] as const).map(index=><label key={index}>{index===0?"Correlation asset A":"Correlation asset B"} <select value={validPair[index]}
          onChange={e=>setPair(index===0?[e.target.value,validPair[1]]:[validPair[0],e.target.value])}>
          {config.assets.filter(asset=>asset!==validPair[1-index]).map(asset=><option key={asset}>{asset}</option>)}</select></label>)}
      </div>}>{data=><DependenciesCharts data={data}/>}</Panel>
      <Panel title="Conditional covariance comparison" panel={regimeCovariance} method={{
        meta:regimeCovariance.data?.metadata,definition:"Compare estimated daily covariance by state with the unconditional and predictive mixture fits.",
        assumptions:"Identical calibration assets. Predictive covariance includes differences between the conditional means.",
        limits:"Rare states can be unavailable and regularization is reported.",covariance:config.regimeEstimator,
      }}>{data=>{
        const models=[{key:"unconditional",fit:data.unconditional},{key:"mixture",fit:data.mixture},...data.states.map((fit,i)=>({key:String(i),fit}))];
        const selected=models.find(item=>item.key===covarianceView)??models[0];
        return <><label className="risk-field">Covariance view<select value={selected.key} onChange={e=>setCovarianceView(e.target.value)}>
          {models.map(item=><option value={item.key} key={item.key}>{item.fit.label}</option>)}</select></label>
          <p>Effective sample {num(selected.fit.effective_observations)} · {selected.fit.warning??selected.fit.diagnostics?.adjustment}</p>
          {selected.fit.covariance&&<MatrixChart matrix={selected.fit.covariance} title="State-conditioned daily covariance" covariance/>}
          <Warnings values={[...data.metadata.warnings,...selected.fit.diagnostics?.warnings??[]]}/></>;
      }}</Panel>
    </>}
    {group==="Reproducibility"&&<>
      <Panel title="Research provenance" panel={dataset} method={{
        meta:rm,definition:"Dataset and model identifiers, configuration, and calculation timestamps for current results.",
        assumptions:"The exported configuration uses exact decimal weights and preserves each endpoint’s submitted assumptions.",
        limits:"Unavailable, stale and failed panels are listed as status only. Cache coverage below refers to the source; per-panel versions reflect the as-of prefix.",
      }}>{data=><>
        <dl className="risk-stat-list">
          <div><dt>Current analysis dataset</dt><dd>{rm?.dataset_id??"Unavailable"}</dd></div>
          <div><dt>Source cache dataset</dt><dd>{data.dataset_id}</dd></div><div><dt>Source</dt><dd>{data.source}</dd></div>
          <div><dt>Common source coverage</dt><dd>{data.common_start??"Unavailable"} to {data.common_end??"Unavailable"}</dd></div>
          <div><dt>Regime model</dt><dd>{transitions.data?.metadata.model_version??"Unavailable"}</dd></div>
          <div><dt>Source table SHA-256</dt><dd>{data.dataset_sha256??"Unavailable"}</dd></div>
          <div><dt>Simulation seed</dt><dd>{config.simulationSeed}</dd></div><div><dt>Build Git commit</dt><dd>{revision??"Not supplied by build"}</dd></div>
        </dl>
        <div className="risk-table-scroll"><table className="portfolio-bounds"><thead><tr><th>Panel</th><th>Status</th><th>Result received</th><th>Server calculation time</th></tr></thead>
          <tbody>{Object.entries(records).map(([name,panel])=>{
            const v=panel.data as {metadata?:{calculated_at?:string}}|undefined;
            return <tr key={name}><th>{name}</th><td>{panel.status}</td><td>{panel.completed??"—"}</td><td>{v?.metadata?.calculated_at??"—"}</td></tr>;
          })}</tbody></table></div>
        {data.software&&<details className="risk-warnings"><summary>Numerical runtime versions</summary><dl className="risk-stat-list">
          {Object.entries(data.software).map(([name,version])=><div key={name}><dt>{name}</dt><dd>{version}</dd></div>)}
        </dl></details>}
        <details className="risk-warnings"><summary>Full-precision portfolio configuration</summary><pre>{JSON.stringify({...config,weights},null,2)}</pre></details>
      </>}</Panel>
      <section className="panel risk-panel" aria-label="Research exports"><h2>Export current research</h2>
        <p>{available.length} current result sets. JSON preserves nested records; CSV exports the same numerical fields as path/value rows.</p>
        <div className="risk-inline"><button type="button" className="portfolio-optimize" onClick={()=>exportResults("json")} disabled={!weights||dataset.status==="loading"}>
          <Download size={14}/> Download JSON</button><button type="button" className="portfolio-optimize" onClick={()=>exportResults("csv")} disabled={!weights||dataset.status==="loading"}>
          <Download size={14}/> Download CSV</button></div><p role="status">{exportStatus}</p>
      </section>
    </>}
  </main>;
}
