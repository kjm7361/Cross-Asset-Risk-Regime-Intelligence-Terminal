"use client";

import {useEffect,useId,useState} from "react";
import {connect,disconnect} from "echarts";
import type {EChartsOption} from "echarts";
import {RiskChart,axisLabel,legend,timeseriesZoom,pct,num,decimal,MetricGrid,Warnings} from "./risk-dashboard-ui";
import type {Backtest,DependencyData,HistoryData,Summary} from "../lib/dashboard-api";
import type {TransitionResult} from "../lib/regime-risk";
import type {Histogram} from "../lib/simulation";
import type {PortfolioAsset} from "../lib/api";
import {NetworkGraph} from "./network-page";

export const regimeColor=(label:string)=>label.startsWith("Transition")?"#EF9F27":label==="Calm"?"#1D9E75":
  label==="Crisis"?"#A32D2D":"#D85A30";
const dateAxis={type:"time" as const,axisLabel};
const percentAxis={name:"%",axisLabel:{...axisLabel,formatter:"{value}%"}};
const nameAxis={type:"value" as const,axisLabel};
const numberTimes100=(value:number|null)=>value===null?null:100*value;

export function RegimeRibbon({data}: {data:TransitionResult}) {
  const {states,filtered,predicted,current_state}=data;
  return <div className="risk-ribbon" role="group" aria-label="Filtered market regime ribbon">
    <div className="risk-ribbon-track" aria-hidden="true">{states.map((state,i)=><span key={state.id}
      style={{background:regimeColor(state.label),width:`${100*filtered[i]}%`}}/>)}</div>
    <ul>{states.map((state,i)=><li key={state.id}><i style={{background:regimeColor(state.label)}} aria-hidden="true"/>
      <strong>{state.id} · {state.label}{i===current_state?" (most probable)":""}</strong>
      <span>Filtered {pct(filtered[i])} · next step {pct(predicted[i])}</span></li>)}</ul>
  </div>;
}

export function RegimeTimeline({data}: {data:TransitionResult}) {
  const colors=data.states.map(s=>regimeColor(s.label));
  return <div className="risk-chart-grid">
    <RiskChart title="Historical filtered regime probabilities" description="Forward probabilities through each close under the displayed model. Each state also appears in the legend."
      option={{color:colors,legend,xAxis:dateAxis,yAxis:percentAxis,dataZoom:timeseriesZoom,
        series:data.states.map(s=>({name:s.label,type:"line",showSymbol:false,data:data.timeline.map(row=>[row.date,100*row.filtered[s.id]])}))}}/>
    <RiskChart title="Predicted regime probabilities" description="The filtered state vector propagated by the fitted transition matrix. Step zero is the current filtered probability."
      option={{color:colors,legend,xAxis:{...nameAxis,name:"Steps"},yAxis:percentAxis,
        series:data.states.map(s=>({name:s.label,type:"line",showSymbol:false,data:[[0,100*data.filtered[s.id]],
          ...data.forecast.map(step=>[step.horizon,100*step.probabilities[s.id]])]}))}}/>
  </div>;
}

function bands(data?:TransitionResult) {
  if(!data?.timeline.length)return [];
  const runs:{label:string;first:string;last:string}[]=[];
  for(const row of data.timeline){
    const label=data.states[row.state].label;
    const run=runs.at(-1);
    if(run?.label===label)run.last=row.date;
    else runs.push({label,first:row.date,last:row.date});
  }
  return runs.filter(run=>run.first!==run.last).map(run=>
    [{xAxis:run.first,itemStyle:{color:regimeColor(run.label)+"20"}},{xAxis:run.last}] satisfies [{xAxis:string;itemStyle:{color:string}},{xAxis:string}]);
}

export function HistoricalCharts({data,regime,backtest}: {data:HistoryData;regime?:TransitionResult;backtest?:Backtest}) {
  const group=useId();
  useEffect(()=>()=>disconnect(group),[group]);
  const config:EChartsOption={legend,xAxis:dateAxis,dataZoom:timeseriesZoom,tooltip:{trigger:"axis",axisPointer:{type:"line"}}};
  function timeChart(title:string, description:string, fields:{label:string;key:Exclude<keyof HistoryData["rows"][number],"date">;pct?:boolean}[]){
    return <RiskChart key={title} title={title} description={description}
      sync={instance=>{instance.group=group;connect(group);}}
      option={{...config,yAxis:fields[0].pct?percentAxis:nameAxis,series:fields.map(({label,key,pct},index)=>({
        type:"line",name:label,showSymbol:false,connectNulls:false,
        data:data.rows.map(row=>[row.date,pct?numberTimes100(row[key]):row[key]]),
        markArea:index===0?{silent:true,data:bands(regime)}:undefined,
      }))}}/>;
  }
  const benchmark=data.rows.some(row=>row.benchmark_index!==null);
  return <div className="risk-chart-grid">
    {timeChart("Portfolio and benchmark performance","Indexed to 100 before the first displayed paired return. Gaps are omitted. Background bands mark adjacent dates with the same most-probable filtered state.",
      [{label:"Portfolio",key:"portfolio_index"},...(benchmark?[{label:"Benchmark",key:"benchmark_index" as const}]:[])])}
    {timeChart("Historical drawdown","Peak-to-current wealth change for the portfolio on available dates, beginning at unit wealth.",
      [{label:"Drawdown",key:"drawdown",pct:true}])}
    {timeChart("Rolling volatility","Observed daily sample standard deviation annualized by √252 over the selected trailing window.",
      [{label:"Annualized volatility",key:"volatility",pct:true}])}
    {timeChart("Rolling Sharpe","Annualized zero-rate Sharpe ratio over the same trailing returns.",
      [{label:"Sharpe ratio",key:"sharpe"}])}
    {timeChart("Rolling historical loss estimates","Descriptive VaR and ES estimated through each plotted close at the selected horizon. These are distinct from the out-of-sample exception series.",
      [{label:"Historical VaR",key:"var",pct:true},{label:"Historical ES",key:"es",pct:true}])}
    {backtest&&backtest.result.series.length>0&&<RiskChart title="Aligned VaR forecasts and realized exceptions"
      description="Each VaR forecast is plotted on the realized horizon's closing date. Its calibration ends before that horizon begins. Cross markers identify a realized loss above VaR."
      sync={instance=>{instance.group=group;connect(group);}}
      option={exceptionOption(backtest)}/>}
  </div>;
}

export function exceptionOption(backtest:Backtest):EChartsOption {
  const rows=backtest.result.series;
  return {legend,xAxis:dateAxis,yAxis:percentAxis,dataZoom:timeseriesZoom,series:[
    {name:"Forecast VaR",type:"line",showSymbol:false,data:rows.map(row=>[row.date,100*row.var,row.estimation_end,row.forecast_start])},
    {name:"Realized loss",type:"line",showSymbol:false,data:rows.map(row=>[row.date,numberTimes100(row.actual_loss)])},
    {name:"Exception",type:"scatter",symbol:"diamond",symbolSize:9,itemStyle:{color:"#f37b86"},
      data:rows.filter(row=>row.exception).map(row=>[row.date,numberTimes100(row.actual_loss)])},
  ]};
}

export function DistributionChart({title,description,histogram,percentage=false,varValue,esValue}: {
  title:string;description:string;histogram:Histogram | null;percentage?:boolean;varValue?:number | null;esValue?:number | null;
}) {
  if(!histogram)return <p className="risk-message">Insufficient complete horizon observations for {title.toLowerCase()}.</p>;
  const scale=percentage?100:1;
  const points=histogram.counts.map((count,i)=>[scale*histogram.edges[i],count]);
  const right=histogram.edges.at(-1)!*scale;
  const boundaries=[...(varValue!=null?[{name:"VaR",xAxis:varValue*scale}]:[]),
    ...(esValue!=null?[{name:"ES",xAxis:esValue*scale}]:[])];
  return <RiskChart title={title} description={description} option={{xAxis:{...nameAxis,scale:true,name:percentage?"%":"Value"},
    yAxis:{...nameAxis,name:"Count"},dataZoom:timeseriesZoom,
    series:[{type:"line",name:"Count",step:"end",showSymbol:false,areaStyle:{opacity:.18},data:[...points,[right,0]],
      markLine:{symbol:"none",data:boundaries,label:{color:"#eef2f9"}},
      markArea:varValue!=null?{silent:true,itemStyle:{color:"#f1787e25"},data:[[{xAxis:varValue*scale},{xAxis:right}]]}:undefined}],
  }}/>;
}

export function ExposureCharts({risk,history,assets}: {risk:Summary;history?:HistoryData;assets:PortfolioAsset[]}) {
  const [ticker,setTicker]=useState("");
  const [metric,setMetric]=useState<"percent"|"component"|"marginal">("percent");
  const rows=Object.entries(risk.risk_contributions);
  const active=rows.some(([asset])=>asset===ticker)?ticker:rows[0]?.[0];
  const group=(asset:string)=>assets.find(item=>item.ticker===asset)?.asset_class ?? "Other";
  const classWeights: Record<string,number>={};
  for(const [asset,row] of rows) {
    const name=group(asset);
    classWeights[name]=(classWeights[name]??0)+row.weight;
  }
  const groups=Object.keys(classWeights);
  const selected=risk.risk_contributions[active];
  const assetStats=history?.assets[active];
  const treemap=groups.map(name=>({name,value:100*classWeights[name],children:rows
    .filter(([id,row])=>group(id)===name&&row.weight>0).map(([id,row])=>({name:id,value:100*row.weight}))})).filter(row=>row.value>0);
  return <>
    <MetricGrid items={[{label:"Herfindahl concentration",value:decimal(risk.decomposition.hhi)},
      {label:"Effective holdings",value:num(risk.decomposition.effective_holdings)},
      {label:"Diversification ratio",value:num(risk.decomposition.diversification_ratio)}]}/>
    <div className="risk-chart-grid">
      <div><RiskChart title="Allocation treemap" description="Area is proportional to the nonnegative capital weight. Asset classes and all holdings are listed below."
        option={{tooltip:{trigger:"item",valueFormatter:value=>`${Number(value).toFixed(2)}%`},series:[{
          type:"treemap",roam:false,nodeClick:false,breadcrumb:{show:false},upperLabel:{show:true},
          label:{formatter:"{b}"},data:treemap}]}}/>
        <dl className="risk-stat-list">{groups.map(name=><div key={name}><dt>{name}</dt><dd>{pct(classWeights[name])}</dd></div>)}</dl></div>
      <div><label className="risk-field">Contribution measure<select value={metric} onChange={e=>setMetric(e.target.value as typeof metric)}>
        <option value="percent">Percentage of portfolio volatility</option><option value="component">Component annualized volatility</option>
        <option value="marginal">Marginal annualized volatility per unit weight</option></select></label>
        <RiskChart title="Signed asset risk contributions" description="Bars extend below zero for offsets. The table retains signed values and undefined contributions."
          option={{xAxis:{type:"category",axisLabel,data:rows.map(([asset])=>asset)},yAxis:percentAxis,series:[{
            type:"bar",name:"Contribution",data:rows.map(([,row])=>({value:numberTimes100(row[metric]),
              itemStyle:{color:(row[metric]??0)<0?"#f1787e":"#35d0c4"}}))}]}}/>
      </div>
    </div>
    <div className="risk-table-scroll"><table className="portfolio-bounds" aria-label="Asset class allocation and risk">
      <thead><tr><th>Asset class</th><th>Capital weight</th><th>Component annualized volatility</th><th>Share of total volatility</th></tr></thead>
      <tbody>{groups.map(name=><tr key={name}><th scope="row">{name}</th><td>{pct(classWeights[name])}</td>
        <td>{pct(risk.decomposition.asset_classes[name])}</td><td>{pct(risk.decomposition.asset_class_percent[name])}</td></tr>)}</tbody>
    </table></div>
    <div className="risk-table-scroll"><table className="portfolio-bounds" aria-label="Signed asset risk contributions"><thead><tr><th scope="col">Asset</th><th>Class</th><th>Weight</th>
      <th>Marginal</th><th>Component</th><th>Share of risk</th></tr></thead><tbody>{rows.map(([asset,row])=><tr key={asset}>
        <th scope="row">{asset}</th><td>{group(asset)}</td><td>{pct(row.weight)}</td><td>{pct(row.marginal)}</td>
        <td>{pct(row.component)}</td><td>{pct(row.percent)}</td></tr>)}</tbody></table></div>
    <label className="risk-field">Inspect asset<select value={active??""} onChange={e=>setTicker(e.target.value)}>
      {rows.map(([asset])=><option key={asset}>{asset}</option>)}</select></label>
    {selected&&<dl className="risk-stat-list">
      <div><dt>Weight</dt><dd>{pct(selected.weight)}</dd></div><div><dt>Daily mean return</dt><dd>{pct(assetStats?.mean_daily_return)}</dd></div>
      <div><dt>Realized annualized volatility</dt><dd>{pct(assetStats?.annualized_volatility)}</dd></div>
      <div><dt>Benchmark beta</dt><dd>{num(risk.benchmark?.asset_beta[active])}</dd></div></dl>}
    {risk.benchmark&&<dl className="risk-stat-list">
      <div><dt>Tracking error</dt><dd>{pct(risk.benchmark.tracking_error)}</dd></div><div><dt>Annualized alpha</dt><dd>{pct(risk.benchmark.alpha)}</dd></div>
      <div><dt>Correlation to benchmark</dt><dd>{num(risk.benchmark.benchmark_correlation)}</dd></div>
      <div><dt>Information ratio</dt><dd>{num(risk.benchmark.information_ratio)}</dd></div></dl>}
  </>;
}

export function MatrixChart({matrix,title,covariance=false}: {
  matrix:Record<string,Record<string,number|null>>;title:string;covariance?:boolean;
}) {
  const assets=Object.keys(matrix);
  const scale=covariance?10000:1;
  const range=covariance?Math.max(.0001,...Object.values(matrix).flatMap(row=>Object.values(row).map(v=>Math.abs(v??0)*scale))):1;
  const value=(a:string,b:string)=>matrix[a][b]==null?null:matrix[a][b]!*scale;
  return <><RiskChart title={title} description={covariance?"Entries are daily covariance in squared percentage points.":"Pearson-style correlation implied by the displayed covariance, ranging from −1 to +1."}
    option={{tooltip:{trigger:"item"},grid:{top:10,left:62,right:20,bottom:58},visualMap:{min:-range,max:range,bottom:0,
      orient:"horizontal",left:"center",textStyle:axisLabel,inRange:{color:["#ef6975","#222b43","#35d0c4"]}},
      xAxis:{type:"category",axisLabel,data:assets},yAxis:{type:"category",axisLabel,data:assets},
      series:[{type:"heatmap",label:{show:assets.length<=5,formatter:"{@[2]}"},data:assets.flatMap((a,y)=>
        assets.flatMap((b,x)=>value(a,b)==null?[]:[[x,y,Number(value(a,b)!.toFixed(covariance?4:2))]]))}]}}/>
    <details className="risk-warnings"><summary>{title} values</summary><div className="risk-table-scroll"><table className="portfolio-bounds">
      <thead><tr><th>Asset</th>{assets.map(a=><th key={a}>{a}</th>)}</tr></thead>
      <tbody>{assets.map(a=><tr key={a}><th>{a}</th>{assets.map(b=><td key={b}>{decimal(value(a,b))}</td>)}</tr>)}</tbody>
    </table></div></details></>;
}

export function DependenciesCharts({data}: {data:DependencyData}) {
  const current=data.mean_pairwise_correlation;
  const previous=data.previous_mean_correlation;
  const diff=current!==null&&previous!==null?current-previous:null;
  return <>
    <MetricGrid items={[{label:"Mean pairwise correlation",value:num(current)},
      {label:"Previous adjacent window",value:num(previous)},
      {label:"Diversification pressure",value:diff==null?"Unavailable":diff>.005?"Correlation rising":diff<-.005?"Correlation falling":"Little change",
        note:diff==null?undefined:`Correlation change ${diff.toFixed(3)}. Threshold ±0.005.`}]}/>
    <div className="risk-chart-grid">
      <div><MatrixChart title="Selected-universe correlation heatmap" matrix={data.correlation}/></div>
      <div><MatrixChart covariance title="Selected-universe daily covariance" matrix={data.covariance}/></div>
      {data.pair&&data.rolling_correlation.length>0&&<RiskChart title="Rolling cross-asset correlation"
        description={`${data.pair[0]} vs ${data.pair[1]} on complete paired dates. Statistical association does not identify causation.`}
        option={{xAxis:dateAxis,yAxis:{min:-1,max:1,axisLabel},dataZoom:timeseriesZoom,
          series:[{type:"line",showSymbol:false,data:data.rolling_correlation.map(row=>[row.date,row.value])}]}}/>}
    </div>
    <details className="risk-warnings"><summary>Correlation network · {data.network?.edges.length??0} retained links</summary>
      {data.network?<><NetworkGraph data={data.network} height={300}/><p>{data.network.warning}</p>
        <div className="risk-table-scroll"><table className="portfolio-bounds"><thead><tr><th>From</th><th>To</th><th>Pearson correlation</th></tr></thead>
          <tbody>{data.network.edges.map(edge=><tr key={JSON.stringify([edge.source,edge.target])}><td>{edge.source}</td>
            <td>{edge.target}</td><td>{decimal(edge.correlation)}</td></tr>)}</tbody>
        </table></div></>:<p>There is no complete network sample for these settings.</p>}
    </details>
    <Warnings values={data.metadata.warnings}/>
  </>;
}
