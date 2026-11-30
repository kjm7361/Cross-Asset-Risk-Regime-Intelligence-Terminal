"use client";

import {useState} from "react";
import {pathChart} from "./monte-carlo-charts";
import {Plot, num, pct} from "./stress-charts";
import type {
  Allocation, AllocationResult, CovarianceResult, RegimeMetadata, RegimeRisk, RiskResult, StressResult,
  SwitchingResult, TransitionResult, UncertaintyResult,
} from "../lib/regime-risk";

const axisLabel = {color:"#9caac0"};
const legend = {textStyle:axisLabel};
const splitLine = {lineStyle:{color:"#253147"}};
const percentAxis = {min:0,max:100,axisLabel:{...axisLabel,formatter:"{value}%"},splitLine};
const money = (value:number) => value.toLocaleString("en-US",{maximumFractionDigits:2});
const title = (key:string) => key.replaceAll("_"," ");
const stateName = (state: {id:number;label:string}) => `${state.id} · ${state.label}`;

export function RegimeNotes({metadata}: {metadata:RegimeMetadata}) {
  return <div className="stress-notes">
    <p className="caption">{metadata.dataset_id} · {metadata.model_version} · Decision close {metadata.decision_timestamp}
      {" · "}{metadata.elapsed_ms.toFixed(0)} ms</p>
    <p className="caption">Training {metadata.training_start} to {metadata.training_end} · Estimation {metadata.estimation_start} to {metadata.estimation_end}</p>
    {metadata.warnings.length>0 && <ul className="warning">{metadata.warnings.map(w=><li key={w}>{w}</li>)}</ul>}
    <details><summary>Probability conventions and assumptions</summary><p>{metadata.probability_type}</p>
      <ul>{metadata.assumptions.map(item=><li key={item}>{item}</li>)}</ul>
    </details>
  </div>;
}

function Matrix({name,labels,matrix,covariance=false}: {
  name:string;labels:string[];matrix:(number | null)[][];covariance?:boolean;
}) {
  const scale = covariance ? 10000 : 100;
  const limit = covariance ? Math.max(.01,...matrix.flat().map(v=>Math.abs(v??0)*scale)) : 100;
  return <Plot name={name} option={{tooltip:{trigger:"item"},grid:{left:96,right:30,top:22,bottom:82},
    xAxis:{type:"category",data:labels,axisLabel:{...axisLabel,rotate:20}},yAxis:{type:"category",data:labels,axisLabel},
    visualMap:{min:-limit,max:limit,orient:"horizontal",left:"center",bottom:0,textStyle:axisLabel,
      inRange:{color:["#ef6975","#242c45","#35d0c4"]}},
    series:[{type:"heatmap",label:{show:true,formatter:covariance?"{@[2]}":"{@[2]}%"},data:matrix.flatMap((row,y)=>row.flatMap((value,x)=>
      value===null?[]:[[x,y,Number((value*scale).toFixed(covariance?4:2))]]))}],
  }}/>;
}

export function TransitionResults({data,explore=false}: {data:TransitionResult;explore?:boolean}) {
  const target = data.states[data.selected_state];
  const [probability,setProbability] = useState<"filtered"|"predicted"|"smoothed">("filtered");
  const last = data.forecast.at(-1)!;
  return <>
    <section className="panel simulation-table" aria-label="Current regime results">
      <h2>Current regime results</h2>
      <div className="regime-metrics">
        <div><span>Most probable state</span><strong>{stateName(data.states[data.current_state])}</strong></div>
        <div><span>Normalized entropy</span><strong>{pct(data.normalized_entropy)}</strong></div>
        <div><span>First future visit to {target.label} by step {last.horizon}</span><strong>{pct(last.first_passage)}</strong></div>
      </div>
      <table className="portfolio-bounds"><thead><tr><th>State</th><th>Filtered now</th><th>One step ahead</th>
        <th>Mean market return</th><th>Fitted trailing volatility</th><th>Expected state length</th></tr></thead>
        <tbody>{data.states.map(state=><tr key={state.id}><th>{stateName(state)}</th><td>{pct(data.filtered[state.id])}</td>
          <td>{pct(data.predicted[state.id])}</td><td>{pct(state.market_return)}</td><td>{pct(state.trailing_volatility)}</td>
          <td>{state.expected_duration===null?"Unbounded":`${num(state.expected_duration)} model steps`}</td></tr>)}</tbody>
      </table>
      <RegimeNotes metadata={data.metadata}/>
    </section>
    <div className="simulation-chart-grid">
      <Matrix name="Transition probability matrix" labels={data.states.map(stateName)} matrix={data.transition_matrix}/>
      <Plot name="Regime probability forecast" option={{legend,xAxis:{name:"Steps",type:"value",axisLabel},yAxis:percentAxis,
        series:data.states.map(state=>({name:stateName(state),type:"line",showSymbol:false,
          data:[[0,100*data.filtered[state.id]],...data.forecast.map(row=>[row.horizon,100*row.probabilities[state.id]])]}))}}/>
      {explore && <Plot name="First passage and state persistence" option={{legend,xAxis:{name:"Steps",type:"value",axisLabel},yAxis:percentAxis,
        series:[
          {type:"line",name:"First future visit",showSymbol:false,data:data.forecast.map(row=>[row.horizon,100*row.first_passage])},
          {type:"line",name:"Entry from another state",showSymbol:false,data:data.forecast.map(row=>[row.horizon,100*row.entry_probability])},
          {type:"line",name:"Stay if already in state",showSymbol:false,data:data.forecast.map(row=>[row.horizon,100*row.remain_given_state])},
          {type:"line",name:"Stay from current distribution",showSymbol:false,data:data.forecast.map(row=>[row.horizon,100*row.continuous_from_current])},
        ]}}/>}
    </div>
    <section className="regime-history">
      <label className="stress-inline">Historical probability view <select value={probability} onChange={e=>setProbability(e.target.value as typeof probability)}>
        <option value="filtered">Filtered at each close</option><option value="predicted">Predicted before each row</option>
        <option value="smoothed">Smoothed hindsight</option>
      </select></label>
      {probability==="smoothed" && <p className="warning">Hindsight-smoothed probabilities are for historical description only.</p>}
      <Plot name="Historical state probabilities" option={{legend,xAxis:{type:"time",axisLabel},yAxis:percentAxis,
        dataZoom:[{type:"inside"},{type:"slider",height:14}],
        series:data.states.map(state=>({name:stateName(state),type:"line",showSymbol:false,
          data:data.timeline.map(row=>[row.date,100*row[probability][state.id]])}))}}/>
    </section>
  </>;
}

export function RiskTable({name,values}: {name:string;values:[string,RegimeRisk | string | null][]}) {
  return <section className="panel simulation-table" aria-label={name}>
    <h3>{name}</h3>
    <table className="portfolio-bounds"><thead><tr><th>Distribution</th><th>Annualized vol.</th><th>Historical VaR</th>
      <th>Historical ES</th><th>Model VaR</th><th>Model ES</th><th>Effective sample</th><th>Downside dev.</th><th>Beta</th><th>Drawdown p95</th></tr></thead>
      <tbody>{values.map(([label,state])=><tr key={label}><th>{label}</th>
        {state && typeof state!=="string" ? <>
          <td>{pct(state.annualized_volatility)}</td><td>{pct(state.historical_var)}</td><td>{pct(state.historical_es)}</td>
          <td>{pct(state.gaussian_var)}</td><td>{pct(state.gaussian_es)}</td><td>{num(state.effective_observations)}</td>
          <td>{pct(state.downside_deviation)}</td><td>{num(state.benchmark_beta)}</td><td>{pct(state.drawdown_95)}</td>
        </>:<td colSpan={9}>{state ?? "Insufficient state data"}</td>}</tr>)}</tbody></table>
    {[...new Set(values.flatMap(([,state])=>state && typeof state!=="string"?state.warnings:[]))].map(warning=><p className="warning" key={warning}>{warning}</p>)}
  </section>;
}

export function ConditionalResults({risk,covariance}: {risk:RiskResult;covariance:CovarianceResult}) {
  const [chosen,setChosen] = useState("unconditional");
  const models = [covariance.unconditional,...covariance.states,covariance.mixture];
  const fit = models.find(model=>model.label===chosen)||models[0];
  const matrix = fit.correlation;
  const assets = matrix?Object.keys(matrix):[];
  const values:[string,RegimeRisk|null][] = [["Unconditional",risk.unconditional],
    ...risk.states.map((state,i):[string,RegimeRisk|null]=>[covariance.states[i].label,state]),["Predictive mixture",risk.mixture]];
  const groups = [...new Set(values.flatMap(([,row])=>Object.keys(row?.asset_class_risk??{})))];
  return <>
    <RiskTable name="Conditional portfolio risk" values={values}/>
    <div className="simulation-chart-grid">
      <Plot name="Volatility and tail risk by state" option={{legend,xAxis:{type:"category",data:values.map(([name])=>name),axisLabel},
        yAxis:{axisLabel:{formatter:"{value}%"}},series:(["annualized_volatility","gaussian_var","gaussian_es"] as const)
        .map(field=>({type:"bar",name:title(field),data:values.map(([,state])=>state ? 100*state[field]:null)}))}}/>
      <Plot name="Signed asset-class risk contributions" option={{legend,xAxis:{type:"category",data:values.map(([name])=>name),axisLabel},
        yAxis:{axisLabel:{formatter:"{value}%"}},series:groups.map(group=>({type:"bar",name:group, data:values.map(([,row])=>
          row?.asset_class_risk[group]==null?null:100*row.asset_class_risk[group]!)}))}}/>
    </div>
    <section className="panel simulation-table" aria-label="Covariance model selection">
      <label className="stress-inline">Covariance scenario <select value={fit.label} onChange={e=>setChosen(e.target.value)}>
        {models.map(model=><option key={model.label}>{model.label}</option>)}
      </select></label>
      <p>Effective observations {num(fit.effective_observations)} · condition number {num(fit.diagnostics?.condition_number)}</p>
      {fit.warning && <p className="warning">{fit.warning}</p>}
      {fit.diagnostics?.adjustment && <p>{fit.diagnostics.adjustment}</p>}
      {fit.diagnostics?.warnings.map(w=><p className="warning" key={w}>{w}</p>)}
      {fit.mean && <table className="portfolio-bounds"><thead><tr><th>Asset</th><th>Daily expected return</th><th>Annualized volatility</th></tr></thead>
        <tbody>{Object.entries(fit.mean).map(([asset,mean])=><tr key={asset}><th>{asset}</th><td>{pct(mean)}</td>
          <td>{pct(fit.annualized_asset_volatility?.[asset])}</td></tr>)}</tbody></table>}
      <p>Asset-class weight · {Object.entries(risk.unconditional.asset_class_weights).map(([group,w])=>`${group} ${pct(w)}`).join(" · ")}</p>
      <RegimeNotes metadata={risk.metadata}/>
    </section>
    {matrix && <Matrix name="Regime-conditioned correlation heatmap" labels={assets} matrix={assets.map(a=>assets.map(b=>matrix[a][b]))}/>}
    {fit.covariance && <Matrix covariance name="Regime-conditioned covariance heatmap (squared percent)"
      labels={assets} matrix={assets.map(a=>assets.map(b=>fit.covariance![a][b]))}/>}
  </>;
}

export function AllocationResults({data,onUse}: {data:AllocationResult;onUse:(weights:Record<string,number>)=>void}) {
  const [chosen,setChosen] = useState("predictive_mixture");
  const entries = Object.entries(data.allocations);
  const models = entries.filter((row):row is [string,Allocation]=>typeof row[1]!=="string");
  const selected = data.allocations[chosen];
  const assets = [...new Set(models.flatMap(([,model])=>Object.keys(model.weights)))];
  const classes = [...new Set(models.flatMap(([,model])=>Object.keys(model.asset_class_weights)))];
  return <>
    <section className="panel simulation-table" aria-label="Regime allocation results"><h3>Allocation comparisons</h3>
      <p>Filtered now {data.filtered_probabilities.map(pct).join(" / ")} · Forecast occupation {data.forecast_probabilities.map(pct).join(" / ")}</p>
      <table className="portfolio-bounds"><thead><tr><th>Approach</th><th>Status</th><th>Turnover</th><th>Estimated cost</th>
        <th>Risk on common covariance</th><th>Risk change</th><th>Constraint violation</th></tr></thead>
        <tbody>{entries.map(([key,row])=><tr key={key}><th>{title(key)}</th>{typeof row==="string"?<td colSpan={6}>{row}</td>:
          <><td>{row.status}</td><td>{pct(row.turnover)}</td><td>{pct(row.transaction_cost_fraction)}</td>
            <td>{pct(row.annualized_volatility)}</td><td>{pct(row.volatility_change)}</td><td>{row.max_constraint_violation.toExponential(2)}</td></>}</tr>)}</tbody></table>
      <label className="stress-inline">Allocation diagnostics <select value={chosen} onChange={e=>setChosen(e.target.value)}>
        {entries.map(([key])=><option value={key} key={key}>{title(key)}</option>)}</select></label>
      {typeof selected==="string"?<p>{selected}</p>:selected && <><p>{selected.solver} · {selected.iterations} iterations · {selected.diagnostics}</p>
        {selected.rules.map(rule=><p className="warning" key={rule}>{rule}</p>)}
        <table className="portfolio-bounds"><thead><tr><th>Asset</th><th>Proposed</th><th>Applied</th><th>Change from prior</th></tr></thead>
          <tbody>{Object.entries(selected.weights).map(([asset,w])=><tr key={asset}><th>{asset}</th><td>{pct(selected.proposed_weights[asset])}</td>
            <td>{pct(w)}</td><td>{pct(selected.weight_changes?.[asset])}</td></tr>)}</tbody></table>
        <button type="button" className="portfolio-optimize" onClick={()=>onUse(selected.weights)}>Use this allocation</button></>}
      <RegimeNotes metadata={data.metadata}/>
    </section>
    {models.length>0 && <div className="simulation-chart-grid">
      <Plot name="Static and adaptive portfolio weights" option={{legend,xAxis:{type:"category",axisLabel,data:assets},yAxis:percentAxis,
        series:models.map(([key,model])=>({type:"bar",name:title(key),data:assets.map(asset=>100*(model.weights[asset]??0))}))}}/>
      <Plot name="Asset-class exposure by allocation" option={{legend,xAxis:{type:"category",axisLabel,data:classes},yAxis:percentAxis,
        series:models.map(([key,model])=>({type:"bar",name:title(key),data:classes.map(group=>100*(model.asset_class_weights[group]??0))}))}}/>
    </div>}
  </>;
}

export function SwitchingResults({data}: {data:SwitchingResult}) {
  const labels = data.states.map(stateName);
  const scenarios = [["Unconditional",data.baseline],["Switching",data.switching]] as const;
  return <>
    <section className="panel simulation-table" aria-label="Regime simulation results"><h3>Markov-switching risk</h3>
      <p>{money(data.switching.metadata.simulations)} paths · seed {data.switching.metadata.seed} · initial probabilities {data.initial_probabilities.map(pct).join(" / ")}</p>
      <table className="portfolio-bounds"><thead><tr><th>Model</th><th>VaR</th><th>Expected Shortfall</th><th>Probability of loss</th>
        <th>Median terminal value</th><th>Drawdown p95</th></tr></thead>
        <tbody>{scenarios.map(([label,r])=><tr key={label}><th>{label}</th><td>{pct(r.metrics.var.estimate)}</td>
          <td>{pct(r.metrics.expected_shortfall.estimate)}</td><td>{pct(r.metrics.loss_probability.estimate)}</td>
          <td>{money(r.metrics.median_terminal_value)}</td><td>{pct(r.metrics.drawdown_percentiles["95"])}</td></tr>)}</tbody></table>
      <RegimeNotes metadata={data.metadata}/>
    </section>
    {pathChart(data.switching)}
    <div className="simulation-chart-grid">
      <Plot name="Portfolio loss distribution comparison" option={{legend,xAxis:{type:"value",name:"Loss (%)",axisLabel,scale:true},
        yAxis:{name:"Density",axisLabel,splitLine},series:scenarios.map(([label,r])=>{
          const h=r.distributions.losses;
          return {type:"line",name:label,step:"end",showSymbol:false,
            data:[...h.counts.map((count,i)=>[100*h.edges[i],count/(r.metadata.simulations*100*(h.edges[i+1]-h.edges[i]))]),
              [100*h.edges.at(-1)!,0]]};
        })}}/>
      <Plot name="Simulated state occupancy by day" option={{legend,xAxis:{name:"Day",type:"value",axisLabel},yAxis:percentAxis,
        series:labels.map((label,i)=>({type:"line",name:label,showSymbol:false,data:data.occupancy.map((row,day)=>[day+1,100*row[i]])}))}}/>
      <Plot name="State occupancy distribution" option={{legend,xAxis:{name:"Days in state",type:"value",axisLabel},yAxis:{name:"Paths",axisLabel,splitLine},
        series:labels.map((label,i)=>({type:"line",name:label,showSymbol:false,data:data.occupancy_histograms[i].map((count,days)=>[days,count])}))}}/>
      <Matrix name="Simulated transition frequencies" labels={labels} matrix={data.transition_frequencies}/>
    </div>
  </>;
}

export function StressResults({data}: {data:StressResult}) {
  return <><RiskTable name="Regime stress comparisons" values={[["Unconditional",data.baseline],
    ...Object.entries(data.scenarios).map(([name,result]):[string,RegimeRisk|string]=>[title(name),result])]}/>
    <section className="panel"><p>Unconditioned probability of ending in the highest-volatility state after starting Calm
      {" · "}{pct(data.calm_to_stress_endpoint_probability)}</p><RegimeNotes metadata={data.metadata}/></section></>;
}

export function UncertaintyResults({data}: {data:UncertaintyResult}) {
  const labels=data.transition_early.map((_,i)=>String(i));
  return <><section className="panel" aria-label="HMM uncertainty diagnostics">
    <h3>Model uncertainty</h3>
    <p>{data.converged?"Convergence tolerance met":"Convergence tolerance not met"} · {data.iterations} iterations · likelihood change {num(data.likelihood_delta)}</p>
    <p>Normalized entropy {pct(data.normalized_entropy)} · largest transition change {pct(data.transition_max_absolute_change)}</p>
    <p>Recent-half effective observations · {data.half_window_effective_observations.map(num).join(" / ")}</p>
    <p>Equal-weight volatility change using the recent half · {Object.entries(data.window_volatility_change??{})
      .map(([state,value])=>`${state}: ${pct(value)}`).join(" · ")||"Unavailable"}</p>
    <RegimeNotes metadata={data.metadata}/>
  </section>
    <div className="simulation-chart-grid">
      <Matrix name="Early transition evidence" labels={labels} matrix={data.transition_early}/>
      <Matrix name="Late transition evidence" labels={labels} matrix={data.transition_late}/>
    </div></>;
}
