"use client";

import {useEffect,useState} from "react";
import {useReducedMotion} from "framer-motion";
import ReactECharts from "echarts-for-react";
import {GitBranch,Info} from "lucide-react";
import {getNetwork} from "@/lib/api";
import type {NetworkResult} from "@/lib/types";

const classColors:Record<string,string>={"Equities":"#8b7cf6","Fixed income":"#35d0c4","Commodities":"#e7b75a","Real estate":"#ef6975","Currency":"#55a7ff"};

export type GraphData = Pick<NetworkResult,"nodes"|"edges">;

export function NetworkGraph({data,height=590}: {data:GraphData;height?:number}) {
  const reduced=useReducedMotion();
  return <ReactECharts style={{height}} option={{aria:{enabled:true,description:"Selected assets and estimated correlation links. Rows for retained links are also available in the dashboard."},animation:!reduced,animationDurationUpdate:700,tooltip:{formatter:(p:{dataType:string;
data:{name?:string;
correlation?:number;
volatility?:number;
return?:number}})=>p.dataType==="edge"?`ρ = ${p.data.correlation?.toFixed(3)}`:`${p.data.name}<br/>Vol ${(Number(p.data.volatility)*100).toFixed(1)}%<br/>Return ${(Number(p.data.return)*100).toFixed(1)}%`},legend:{data:Object.keys(classColors),textStyle:{color:"#8290a7"},top:0},series:[{type:"graph",layout:"force",roam:true,draggable:true,force:{repulsion:240,edgeLength:[55,180],gravity:.08},categories:Object.keys(classColors).map((name)=>({name,itemStyle:{color:classColors[name]}})),data:data.nodes.map(n=>({...n,name:n.id,symbolSize:22+Math.min(n.volatility*25,22),category:Object.keys(classColors).indexOf(n.asset_class),label:{show:true,color:"#dfe7f3",position:"right"}})),links:data.edges.map(e=>({...e,lineStyle:{width:1+e.weight*4,color:e.correlation>=0?"#35d0c4":"#ef6975",opacity:.25+e.weight*.6,curveness:.08}})),emphasis:{focus:"adjacency",lineStyle:{opacity:1}}}]}}/>;
}

export function NetworkPage(){const [data,setData]=useState<NetworkResult|null>(null),[window,setWindow]=useState(60),[threshold,setThreshold]=useState(.4),[method,setMethod]=useState("pearson"),[asOf,setAsOf]=useState(""),[error,setError]=useState("");
useEffect(()=>{const t=setTimeout(()=>{getNetwork(window,threshold,method,asOf).then(x=>{setData(x);setError("")}).catch(e=>setError(e.message))},180);
return()=>clearTimeout(t)},[window,threshold,method,asOf]);
return <main className="content">
<div className="pagehead">
<div>
<small>CROSS-ASSET DEPENDENCY MAP</small>
<h2>Correlation network</h2>
<p>Explore time-local statistical structure across asset classes.</p>
</div>
<GitBranch/>
</div>
<section className="researchbar networkcontrols">
<label>Historical as-of date<input type="date" max={data?.as_of} value={asOf} onChange={e=>setAsOf(e.target.value)}/>
</label>
<label>Rolling window<select value={window} onChange={e=>setWindow(Number(e.target.value))}>
<option value="20">20 observations</option>
<option value="60">60 observations</option>
<option value="120">120 observations</option>
<option value="252">252 observations</option>
</select>
</label>
<label>Method<select value={method} onChange={e=>setMethod(e.target.value)}>
<option value="pearson">Pearson</option>
<option value="spearman">Spearman</option>
</select>
</label>
<label className="range">Absolute threshold <b>{threshold.toFixed(2)}</b>
<input type="range" min="0" max=".9" step=".05" value={threshold} onChange={e=>setThreshold(Number(e.target.value))}/>
</label>
</section>{error&&<div className="warning">{error}</div>}<div className="networklayout">
<section className="panel networkcanvas">{data?<NetworkGraph data={data}/>:<div className="loading">
<b>Calculating network…</b>
</div>}</section>
<aside className="networkstats">
<article>
<small>NETWORK DENSITY</small>
<strong>{data?(data.statistics.density*100).toFixed(1):"—"}%</strong>
<p>{data?.edges.length??0} retained edges</p>
</article>
<article>
<small>EIGENVECTOR CENTRALITY</small>{data&&Object.entries(data.statistics.eigenvector_centrality).sort((a,b)=>b[1]-a[1]).slice(0,6).map(([k,v],i)=>
<div className="rank" key={k}>
<span>{i+1}</span>
<b>{k}</b>
<em>{v.toFixed(2)}</em>
</div>)}</article>
<article><small>COMMUNITIES</small><strong>{data?.statistics.community_count??"—"}</strong><p>Connected threshold communities</p></article>
<article className="legend">
<small>EDGE ENCODING</small>
<p>
<i className="positive"/> Positive correlation</p>
<p>
<i className="negative"/> Negative correlation</p>
<p>Width encodes |ρ|. Node size encodes annualized volatility.</p>
</article>
</aside>
</div>
<div className="notice">
<Info/>
<div>
<b>Interpretation boundary</b>
<p>{data?.warning??"Correlation is not causation."} Network centrality describes this estimated correlation graph only.</p>
</div>
<span>{data&&`${data.window} observations through ${data.as_of}`}</span>
</div>
</main>}
