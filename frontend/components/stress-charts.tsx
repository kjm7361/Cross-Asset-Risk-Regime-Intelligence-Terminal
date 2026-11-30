"use client";

import {useReducedMotion} from "framer-motion";
import ReactECharts from "echarts-for-react";
import type {EChartsOption} from "echarts";
import type {Attribution, ComparisonResult, ComparisonRow, HistoricalResult, ReverseResult, SimulationPair} from "../lib/stress";

export const pct = (value: number | null | undefined) => value == null ? "—" : `${(value*100).toFixed(2)}%`;
export const num = (value: number | null | undefined) => value == null ? "—" : value.toLocaleString("en-US", {maximumFractionDigits: 2});
const labels = {color: "#98a6bc"};
const legend = {textStyle: labels};
const grid = {left: 82, right: 18, top: 40, bottom: 55};
const scale = {axisLabel: labels, splitLine: {lineStyle: {color: "#253147"}}};

export function Plot({name, option}: {name: string; option: EChartsOption}) {
  const reduced=useReducedMotion();
  return <section className="panel stress-plot" aria-label={name}><h3>{name}</h3>
    <ReactECharts notMerge style={{height: 285}} option={{
      color: ["#8b7cf6", "#35d0c4", "#ef6975"], tooltip: {trigger: "axis", backgroundColor: "#111a28",
        textStyle: {color: "#e7edf7"}, borderColor: "#293349"}, animationDuration: 300, grid, ...option, animation:!reduced, aria:{enabled:true,label:{description:name}},
    }}/>
  </section>;
}

export function HistoricalPlots({data}: {data: HistoricalResult}) {
  const path = data.path;
  return <div className="simulation-chart-grid">
    <Plot name="Historical portfolio and benchmark" option={{legend,
      dataZoom: [{type:"inside"}, {type: "slider", height: 14}],
      xAxis: {type: "time", axisLabel: labels}, yAxis: {type: "value", ...scale, scale: true},
      series: [{name: "Portfolio", type: "line", showSymbol: false, data: path.map(p => [p.date, p.value])},
        ...(path[0]?.benchmark_value == null ? [] : [{name: "Benchmark", type: "line" as const, showSymbol: false,
          data: path.map(p => [p.date, p.benchmark_value])}])],
    }}/>
    <Plot name="Historical drawdown" option={{xAxis: {type: "time", axisLabel: labels}, yAxis: {...scale, name: "Drawdown (%)"},
      dataZoom: [{type:"inside"}, {type: "slider", height: 14}],
      series: [{type: "line", name: "Drawdown", showSymbol: false, areaStyle: {opacity: .2}, data: path.map(p => [p.date, 100*p.drawdown])}],
    }}/>
    <Plot name="Historical asset performance" option={{xAxis: {type:"category", data: Object.keys(data.assets), axisLabel: labels},
      yAxis: {...scale, name:"Return (%)"}, series: [{name:"Return", type:"bar",
        data:Object.values(data.assets).map(asset => 100*asset.asset_return)}]}}/>
  </div>;
}

export function AttributionPlots({assets}: {assets: Attribution}) {
  const entries = Object.entries(assets);
  let total = 0;
  const bases = entries.map(([, item]) => {
    const before = total;
    total += item.monetary_pnl;
    return Math.min(before,total);
  });
  return <div className="simulation-chart-grid">
    <Plot name="Asset profit and loss contributions" option={{xAxis: {type: "category", data: entries.map(([ticker]) => ticker), axisLabel: labels},
      yAxis: {...scale, name:"Notional units"},
      series: [{type: "bar", name: "Asset P&L", data: entries.map(([, v]) => ({value:v.monetary_pnl,
        itemStyle:{color:v.monetary_pnl < 0 ? "#ef6975" : "#35d0c4"}}))}]}}/>
    <Plot name="Profit and loss waterfall" option={{xAxis: {type: "category", data: [...entries.map(([ticker])=>ticker), "Total"], axisLabel: labels},
      yAxis: {...scale, name:"Notional units"}, series: [
        {name:"Base", type:"bar", stack:"pnl", stackStrategy:"all", silent:true, tooltip:{show:false},
          itemStyle:{color:"transparent"}, data:[...bases, Math.min(0,total)]},
        {name:"Absolute contribution", type:"bar", stack:"pnl", stackStrategy:"all",
          data:[...entries.map(([, item]) => ({value:Math.abs(item.monetary_pnl), itemStyle:{color:item.monetary_pnl < 0 ? "#ef6975" : "#35d0c4"}})),
            {value:Math.abs(total),itemStyle:{color:"#8b7cf6"}}]},
      ]}}/>
  </div>;
}

export type HeatMetric = "loss" | "drawdown" | "volatility" | "var" | "es";
export function comparable(row: ComparisonRow, measure: HeatMetric) {
  const r = row.result;
  if (!r) return null;
  if ("stressed" in r) return measure==="volatility" ? r.stressed.annualized_volatility :
    measure==="var" ? r.stressed.gaussian_var : measure==="es" ? r.stressed.gaussian_es : null;
  if (measure==="loss") return -r.return_fraction;
  if ("maximum_drawdown" in r) return measure==="drawdown" ? r.maximum_drawdown : measure==="volatility" ? r.annualized_volatility : null;
  return null;
}

export function ComparisonHeatmap({result, measure}: {result: ComparisonResult; measure: HeatMetric}) {
  const portfolios = [...new Set(result.rows.map(row => row.portfolio))];
  const scenarios = [...new Set(result.rows.map(row => row.scenario))];
  const data = result.rows.flatMap(row => {
    const value = comparable(row, measure);
    return value == null ? [] : [[scenarios.indexOf(row.scenario), portfolios.indexOf(row.portfolio), +(value*100).toFixed(2)]];
  });
  if (!data.length) return <p>None of these scenarios reports that metric.</p>;
  const values = data.map(point => point[2]);
  const min = Math.min(...values);
  return <Plot name="Portfolio-by-scenario heatmap" option={{
    grid:{...grid,bottom:82}, tooltip:{trigger:"item"},
    xAxis:{type:"category", data:scenarios, axisLabel:{...labels, rotate:20}}, yAxis:{type:"category", data:portfolios, axisLabel:labels},
    visualMap:{min,max:Math.max(min+.01,...values), orient:"horizontal", left:"center", bottom:0,
      inRange:{color:["#35d0c4","#303756","#ef6975"]}, textStyle:labels},
    series:[{type:"heatmap",name:"Metric (%)",data,label:{show:true, formatter:"{@[2]}%"}}],
  }}/>;
}

export function ReversePlot({result}: {result: ReverseResult}) {
  const factor = result.unit === "basis points" ? 1 : 100;
  return <Plot name="Reverse stress sensitivity" option={{
    xAxis:{type:"value",name:factor===1?"Shock (bp)":"Shock (%)",...scale,scale:true}, yAxis:{name:"Loss (%)",...scale},
    series:[{type:"line",name:"Estimated loss",showSymbol:false,data: result.sensitivity.map(point=>[point.shock*factor,100*point.loss]),
      markLine:{symbol:"none",data:[{name:"Target",yAxis:result.target*100}]}}],
  }}/>;
}

export function SimulationPlots({result}: {result: SimulationPair}) {
  return <div className="simulation-chart-grid">{(["returns","losses","terminal_values"] as const).map(key =>
    <Plot key={key} name={key==="returns" ? "Simulated return comparison" : key==="losses" ? "Simulated loss comparison" : "Terminal value comparison"}
      option={{legend,xAxis:{type:"value",name:key==="terminal_values"?"Value":"Percent",...scale,scale:true},
        yAxis:{name:"Density",...scale},dataZoom:[{type:"inside"},{type:"slider",height:14}],
        series:(["baseline","stressed"] as const).map(item=>{
          const h = result[item].distributions[key];
          const multiplier = key==="terminal_values"?1:100;
          const n = result[item].metadata.simulations;
          const points = h.counts.map((count,i)=>[h.edges[i]*multiplier,count/(n*(h.edges[i+1]-h.edges[i])*multiplier)]);
          return {type:"line",name:item,step:"end",showSymbol:false,data:[...points,[h.edges.at(-1)!*multiplier,0]]};
        })}}/>)}</div>;
}
