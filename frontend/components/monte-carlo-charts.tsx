"use client";

import {useState} from "react";
import {useReducedMotion} from "framer-motion";
import ReactECharts from "echarts-for-react";
import type {EChartsOption, SeriesOption} from "echarts";
import {models, type Comparison, type DistributionKey, type Histogram, type SimulationResult} from "../lib/simulation";

const colors = ["#8b7cf6", "#35d0c4", "#e6b75e"];
const axisLabel = {color: "#9caac0"};
const splitLine = {lineStyle: {color: "#253147"}};
const legend = {textStyle: {color: "#a8b5c9"}, top: 0};
const base: EChartsOption = {
  color: colors, animationDuration: 400, animationDurationUpdate: 280,
  tooltip: {trigger: "axis", backgroundColor: "#111a28", borderColor: "#293349", textStyle: {color: "#e7edf7"}},
  grid: {top: 44, left: 82, right: 22, bottom: 63},
  dataZoom: [{type: "inside", filterMode: "none"}, {type: "slider", bottom: 5, height: 16, textStyle: axisLabel}],
};
const percentageAxis = {...axisLabel, formatter: (v: number) => `${v.toFixed(1)}%`};
const num = new Intl.NumberFormat("en-US", {maximumFractionDigits: 0});
const moneyAxis = {...axisLabel, formatter: (v: number) => num.format(v)};
const axis = (name: string, labels = axisLabel) => ({type: "value" as const, name, nameLocation: "middle" as const,
  nameGap: 32, nameTextStyle: axisLabel, axisLabel: labels, splitLine, scale: true});

function Chart({title, option, note}: {title: string; option: EChartsOption; note?: string}) {
  const reduced=useReducedMotion();
  return <section className="panel" aria-label={title}>
    <div className="panelhead"><h2>{title}</h2></div>
    <ReactECharts option={{...base, ...option, animation:!reduced, aria:{enabled:true,label:{description:note??title}}}} style={{height: 300}} notMerge/>
    {note && <p className="caption">{note}</p>}
  </section>;
}

const distributionLabels: Record<DistributionKey, string> = {
  returns: "Simulated return histogram", losses: "Portfolio loss distribution",
  terminal_values: "Terminal portfolio value distribution", maximum_drawdown: "Maximum drawdown distribution",
};

function histogramData(histogram: Histogram, scale: number, density = false) {
  const total = histogram.counts.reduce((sum, count) => sum + count, 0);
  return [...histogram.counts.map((count, i) => [histogram.edges[i]*scale,
    density ? count / (total * (histogram.edges[i+1]-histogram.edges[i])*scale) : count]),
    [histogram.edges.at(-1)!*scale, 0]];
}

function distributionChart(key: DistributionKey, result: SimulationResult) {
  const histogram = result.distributions[key];
  const money = key === "terminal_values";
  const tail = key === "losses";
  const varValue = 100*result.metrics.var.estimate;
  const es = 100*result.metrics.expected_shortfall.estimate;
  const tailNote = "The shaded tail starts at VaR and deepens above ES. ES is the mean loss in the worst tail probability mass.";
  return <Chart key={key} title={distributionLabels[key]} note={tail ? tailNote : undefined} option={{
    xAxis: axis(money ? "Portfolio value" : key === "maximum_drawdown" ? "Drawdown magnitude" : key === "losses" ? "Loss" : "Return",
      money ? moneyAxis : percentageAxis),
    yAxis: {...axis(""), scale: false},
    series: [{type: "line", name: "Path count", step: "end", showSymbol: false,
      areaStyle: {opacity: .25}, data: histogramData(histogram, money ? 1 : 100),
      markLine: tail ? {symbol: "none", label: {color: "#e7edf7", formatter: "{b}"},
        data: [{name: "VaR", xAxis: varValue, lineStyle: {color: "#e6b75e"}},
          {name: "ES", xAxis: es, lineStyle: {color: "#ef6975"}}]} : undefined,
      markArea: tail ? {silent: true, data: [
        [{xAxis: varValue, itemStyle: {color: "#e6b75e20"}}, {xAxis: es}],
        [{xAxis: es, itemStyle: {color: "#ef697535"}}, {xAxis: histogram.edges.at(-1)!*100}],
      ]} : undefined}],
  }}/>;
}

export function pathChart({paths}: SimulationResult) {
  const p = paths.percentiles;
  const point = (values: number[]) => paths.days.map((day, i) => [day, values[i]]);
  const delta = (high: number[], low: number[]) => high.map((value, i) => value-low[i]);
  const band: SeriesOption[] = [
    {type: "line", name: "5th percentile", stack: "fan", showSymbol: false,
      lineStyle: {opacity: 0}, silent: true, data: point(p["5"])},
    ...([[p["25"], p["5"], "#8b7cf62a"], [p["75"], p["25"], "#8b7cf655"],
      [p["95"], p["75"], "#8b7cf62a"]] as const).map(([high, low, color]): SeriesOption => ({
      type: "line", stack: "fan", silent: true, showSymbol: false, lineStyle: {opacity: 0},
      tooltip: {show: false}, areaStyle: {color, opacity: 1}, data: point(delta(high, low)),
    })),
  ];
  return <Chart title="Portfolio value fan and sample paths"
    note={`Shaded bands show 5th–95th and 25th–75th percentiles across ${num.format(paths.fan_observations)} paths. The eight sample trajectories are selected by seed.`}
    option={{legend: {...legend, data: ["Median value", "Sample paths"], selected: {"Sample paths": true}},
      xAxis: axis("Trading day"), yAxis: axis("", moneyAxis),
      series: [...band, ...(["5", "25", "75", "95"] as const).map(q => ({
        type: "line" as const, name: `${q}th percentile`, showSymbol: false, data: point(p[q]),
        lineStyle: {opacity: .35, width: 1, color: "#8b7cf6"},
      })), ...paths.sample_paths.map(values => ({
        type: "line" as const, name: "Sample paths", showSymbol: false, data: point(values),
        lineStyle: {color: "#9caac0", opacity: .25, width: 1},
      })), {type: "line", name: "Median value", showSymbol: false,
        lineStyle: {color: "#35d0c4", width: 2}, data: point(p["50"])}]}}/>;
}

export function SimulationCharts({result}: {result: SimulationResult}) {
  const convergence = result.convergence;
  const tailSeries = (data: Array<[number, number, number]>) => [
    {type: "line" as const, name: "VaR", data: data.map(([x, varValue]) => [x, varValue*100])},
    {type: "line" as const, name: "Expected Shortfall", data: data.map(([x, , es]) => [x, es*100])},
  ];
  return <>
    {pathChart(result)}
    <div className="simulation-chart-grid">
      {(Object.keys(distributionLabels) as DistributionKey[]).map(key => distributionChart(key, result))}
      <Chart title="Confidence-level sensitivity" option={{
        legend, xAxis: axis("Confidence", percentageAxis), yAxis: axis("", percentageAxis),
        series: tailSeries(Object.entries(result.sensitivity).map(([confidence, v]) => [Number(confidence)*100, v.var, v.expected_shortfall])),
      }}/>
      <Chart title="Simulation convergence"
        note="Nested samples share the same path prefix. Dashed lines show the VaR sampling interval. More draws reduce sampling error while model risk remains."
        option={{legend, xAxis: axis("Simulated paths"), yAxis: axis("", percentageAxis),
          series: [...tailSeries(convergence.map(v => [v.simulations, v.var, v.expected_shortfall])),
            ...([0, 1] as const).map(i => ({type: "line" as const, name: i ? "VaR upper 95%" : "VaR lower 95%",
              showSymbol: false, lineStyle: {type: "dashed" as const, color: "#8b7cf6"},
              data: convergence.map(v => [v.simulations, 100*v.var_interval_95[i]])})),
            {type: "line", name: "ES Monte Carlo SE", lineStyle: {type: "dotted"},
              data: convergence.map(v => [v.simulations, v.es_standard_error === null ? null : 100*v.es_standard_error])}],
        }}/>
    </div>
  </>;
}

export function ComparisonCharts({comparison}: {comparison: Comparison}) {
  const [distribution, setDistribution] = useState<DistributionKey>("returns");
  const entries = Object.entries(comparison.models) as [keyof typeof models, Comparison["models"]["gaussian"]][];
  const keys = entries.map(([id]) => models[id]);
  const definitions = [
    {name: "VaR", extract: (m: typeof entries[number][1]["metrics"]) => m.var.estimate},
    {name: "Expected Shortfall", extract: (m: typeof entries[number][1]["metrics"]) => m.expected_shortfall.estimate},
    {name: "Probability of loss", extract: (m: typeof entries[number][1]["metrics"]) => m.loss_probability.estimate},
  ];
  const money = distribution === "terminal_values";
  return <>
    <div className="simulation-chart-grid">
      <Chart title="Distribution comparison by risk metric" option={{
        legend, dataZoom: [], xAxis: {type: "category", axisLabel, data: keys}, yAxis: axis("", percentageAxis),
        series: definitions.map(({name, extract}) => ({name, type: "bar", data: entries.map(([, v]) => 100*extract(v.metrics))})),
      }}/>
      <div>
        <label className="simulation-comparison-label">Compare distribution<select value={distribution}
          onChange={event => setDistribution(event.target.value as DistributionKey)}>
          {Object.entries(distributionLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
        </select></label>
        <Chart title="Model distribution overlay" note="Each histogram is normalized to probability density." option={{
          legend, xAxis: axis(distributionLabels[distribution], money ? moneyAxis : percentageAxis), yAxis: {...axis(""), scale: false},
          series: entries.map(([id, v]) => ({type: "line", name: models[id], step: "end", showSymbol: false,
            data: histogramData(v.distributions[distribution], money ? 1 : 100, true)})),
        }}/>
      </div>
    </div>
    <div className="panel simulation-table">
      <table className="portfolio-bounds">
        <thead><tr><th scope="col">Model</th><th scope="col">Median terminal value</th><th scope="col">95th pct. drawdown</th>
          <th scope="col">Skewness</th><th scope="col">Excess kurtosis</th></tr></thead>
        <tbody>{entries.map(([id, {metrics}]) => <tr key={id}><th scope="row">{models[id]}</th>
          <td>{num.format(metrics.median_terminal_value)}</td><td>{(100*metrics.drawdown_percentiles["95"]).toFixed(2)}%</td>
          <td>{metrics.skewness?.toFixed(2) ?? "Unavailable"}</td><td>{metrics.excess_kurtosis?.toFixed(2) ?? "Unavailable"}</td></tr>)}</tbody>
      </table>
      {entries.map(([id, {metadata}]) => <details key={id}><summary>{models[id]} assumptions and warnings</summary>
        <ul>{[...metadata.assumptions, ...metadata.warnings].map(item => <li key={item}>{item}</li>)}</ul>
      </details>)}
    </div>
  </>;
}
