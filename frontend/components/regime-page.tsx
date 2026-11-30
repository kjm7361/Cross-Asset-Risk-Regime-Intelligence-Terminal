"use client";

import {useEffect,useState} from "react";
import ReactECharts from "echarts-for-react";
import {AlertTriangle,BrainCircuit,RefreshCw} from "lucide-react";
import {getRegimes} from "@/lib/api";
import type {HMMResult} from "@/lib/types";

const colors=["#36cfc0","#8b7cf6","#e7b75a","#ef6975","#55a7ff"];

export function RegimePage(){const [data,setData]=useState<HMMResult|null>(null),[error,setError]=useState(""),[seed,setSeed]=useState(42),[prob,setProb]=useState<"filtered"|"predicted"|"smoothed">("filtered");
const load=()=>{setData(null);
setError("");
getRegimes(seed).then(setData).catch(e=>setError(e.message))};
useEffect(load,[seed]);
if(error)return <main className="content">
<PageHead/>
<div className="state inline">
<AlertTriangle/>
<h2>HMM estimation unavailable</h2>
<p>{error}</p>
<p>Refresh daily Yahoo data to obtain the required complete history. The volatility baseline remains available on Overview.</p>
</div>
</main>;
if(!data)return <main className="content">
<PageHead/>
<div className="panel loading">
<RefreshCw className="spin"/>
<b>Fitting 2–5 state Gaussian HMM candidates</b>
<p>Chronological validation and probability diagnostics are computed on the backend.</p>
</div>
</main>;
const n=data.selected_states;
const probSeries=Array.from({length:n},(_,k)=>({name:`State ${k+1}`,type:"line",showSymbol:false,stack:prob==="smoothed"?"total":undefined,areaStyle:prob==="smoothed"?{opacity:.08}:undefined,data:data.timeline.map(x=>[x.date,x[prob][k]])}));
const performanceAssets=["SPY","IEF","HYG","LQD","GLD","VNQ"].filter(a=>data.asset_performance["0"]?.[a]);
const baselineColors:Record<string,string>={"Low-volatility expansion":"#35d0c4","High-volatility expansion":"#e7b75a","Defensive / contractionary":"#718097","Market stress":"#ef6975"};
return <main className="content">
<PageHead/>
<section className="researchbar">
<div>
<span>SELECTED MODEL</span>
<b>{n}-state Gaussian HMM</b>
<small>{data.selection}</small>
</div>
<label>Probability view<select value={prob} onChange={e=>setProb(e.target.value as typeof prob)}>
<option value="filtered">Filtered · real-time</option>
<option value="predicted">One-step predicted</option>
<option value="smoothed">Smoothed · hindsight</option>
</select>
</label>
<label>Random seed<input type="number" value={seed} onChange={e=>setSeed(Number(e.target.value))}/>
</label>
</section>{prob==="smoothed"&&<div className="warning">
<AlertTriangle/> {data.smoothed_warning}</div>}<section className="panel">
<div className="panelhead">
<div>
<small>STATE PROBABILITIES</small>
<h3>Historical regime inference</h3>
</div>
<span>{data.observations} complete observations</span>
</div>
<ReactECharts style={{height:360}} option={{color:colors,tooltip:{trigger:"axis"},legend:{textStyle:{color:"#8795aa"}},grid:{left:45,right:18,top:45,bottom:40},xAxis:{type:"time",axisLabel:{color:"#718097"}},yAxis:{type:"value",min:0,max:1,splitLine:{lineStyle:{color:"#1d2738"}},axisLabel:{color:"#718097",formatter:"{value}"}},series:probSeries}}/>
</section>
<div className="split">
<section className="panel">
<div className="panelhead">
<div>
<small>MARKOV DYNAMICS</small>
<h3>Transition matrix</h3>
</div>
</div>
<ReactECharts style={{height:310}} option={{tooltip:{},grid:{left:55,right:25,top:20,bottom:45},xAxis:{type:"category",data:Array.from({length:n},(_,i)=>`To S${i+1}`),axisLabel:{color:"#8190a6"}},yAxis:{type:"category",data:Array.from({length:n},(_,i)=>`From S${i+1}`),axisLabel:{color:"#8190a6"}},visualMap:{min:0,max:1,orient:"horizontal",bottom:0,left:"center",inRange:{color:["#121b2a","#4d4496","#35cfc0"]},textStyle:{color:"#718097"}},series:[{type:"heatmap",label:{show:true,color:"#e9eff7",formatter:(p:{value:number[]})=>Number(p.value[2]).toFixed(3)},data:data.transition_matrix.flatMap((row,i)=>row.map((v,j)=>[j,i,v]))}]}}/>
</section>
<section className="panel">
<div className="panelhead">
<div>
<small>STATE PERSISTENCE</small>
<h3>Expected duration</h3>
</div>
</div>
<ReactECharts style={{height:310}} option={{color:colors,xAxis:{type:"category",data:data.expected_durations.map((_,i)=>`State ${i+1}`),axisLabel:{color:"#8190a6"}},yAxis:{type:"value",name:"observations",splitLine:{lineStyle:{color:"#1d2738"}},axisLabel:{color:"#8190a6"}},grid:{left:55,right:20,top:35,bottom:35},series:[{type:"bar",data:data.expected_durations.map((v,i)=>({value:v,itemStyle:{color:colors[i]}}))}]}}/>
{data.expected_durations.some(value=>value===null)&&<p>Absorbing states have unbounded expected duration.</p>}
</section>
</div>
<section className="statecards">{data.state_statistics.map((s,i)=>
<article key={s.state} style={{borderTopColor:colors[i]}}>
<small>STATE {i+1}</small>
<h3>{s.interpretation}</h3>
<dl>
<div>
<dt>Mean return</dt>
<dd>{s.mean_return==null?"Unavailable":`${(s.mean_return*100).toFixed(3)}%`}</dd>
</div>
<div>
<dt>Volatility</dt>
<dd>{s.volatility==null?"Unavailable":`${(s.volatility*100).toFixed(3)}%`}</dd>
</div>
<div>
<dt>Equity–bond corr.</dt>
<dd>{s.mean_correlation?.toFixed(3)??"Unavailable"}</dd>
</div>
<div>
<dt>Observations</dt>
<dd>{s.observations}</dd>
</div>
</dl>
</article>)}</section>
<div className="split">
<section className="panel"><div className="panelhead"><div><small>BASELINE COMPARISON</small><h3>Volatility-threshold timeline</h3></div><span>Synchronized dates</span></div><ReactECharts style={{height:280}} option={{tooltip:{trigger:"axis"},grid:{left:20,right:20,top:20,bottom:35},xAxis:{type:"time",axisLabel:{color:"#718097"}},yAxis:{show:false,min:0,max:1},series:[{type:"bar",barWidth:"100%",data:data.baseline_timeline.map(x=>({value:[x.date,1],itemStyle:{color:baselineColors[x.label]??"#718097"},name:x.label}))}]}}/></section>
<section className="panel"><div className="panelhead"><div><small>REGIME-CONDITIONED PERFORMANCE</small><h3>Mean asset return by state</h3></div><span>{data.macro_source}</span></div><ReactECharts style={{height:280}} option={{color:colors,tooltip:{trigger:"axis",valueFormatter:(v:number)=>`${(v*100).toFixed(3)}%`},legend:{textStyle:{color:"#8190a6"}},grid:{left:55,right:20,top:45,bottom:35},xAxis:{type:"category",data:performanceAssets,axisLabel:{color:"#8190a6"}},yAxis:{type:"value",axisLabel:{color:"#8190a6",formatter:(v:number)=>`${(v*100).toFixed(2)}%`},splitLine:{lineStyle:{color:"#1d2738"}}},series:Array.from({length:n},(_,state)=>({name:`State ${state+1}`,type:"bar",data:performanceAssets.map(a=>data.asset_performance[String(state)]?.[a]?.mean_return??null)}))}}/></section>
</div>
<section className="panel diagnostics">
<div>
<small>MODEL SELECTION</small>
<h3>Candidate diagnostics</h3>
</div>
<table>
<thead>
<tr>
<th>States</th>
<th>Validation LL / obs.</th>
<th>AIC</th>
<th>BIC</th>
<th>Converged</th>
</tr>
</thead>
<tbody>{data.candidates.map(x=>
<tr className={x.states===n?"selected":""} key={x.states}>
<td>{x.states}{x.states===n&&<em> selected</em>}</td>
<td>{x.validation_log_likelihood_per_observation.toFixed(3)}</td>
<td>{x.aic.toFixed(1)}</td>
<td>{x.bic.toFixed(1)}</td>
<td>{x.converged?"Yes":"No"}</td>
</tr>)}</tbody>
</table>
<p>{data.timeline_scope} Training: {data.train_start}–{data.train_end};
 validation: {data.validation_start}–{data.validation_end};
 seed {data.random_seed}.</p>
</section>
</main>}
function PageHead(){return <div className="pagehead">
<div>
<small>MARKET REGIME INTELLIGENCE</small>
<h2>Latent-state research</h2>
<p>Compare persistent statistical states without treating hindsight estimates as tradable signals.</p>
</div>
<BrainCircuit/>
</div>}
