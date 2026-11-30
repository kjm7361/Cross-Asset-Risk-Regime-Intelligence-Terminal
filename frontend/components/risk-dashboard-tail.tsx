"use client";

import {type SimulationResult} from "../lib/simulation";
import type {Backtest,HistoryData,Summary} from "../lib/dashboard-api";
import type {SwitchingResult} from "../lib/regime-risk";
import {pathChart} from "./monte-carlo-charts";
import {DistributionChart,exceptionOption} from "./risk-dashboard-charts";
import {axisLabel,legend,MetricGrid,num,pct,RiskChart,Warnings} from "./risk-dashboard-ui";

export function TailMethods({risk,simulation}: {risk:Summary;simulation?:SimulationResult}) {
  const models=[
    ["Historical",risk.tail.historical?.var,risk.tail.historical?.expected_shortfall,
      risk.tail.historical?.monetary_var,risk.tail.historical?.monetary_expected_shortfall],
    ["Gaussian fitted to horizon losses",risk.tail.gaussian?.var,risk.tail.gaussian?.expected_shortfall,
      risk.tail.gaussian?.monetary_var,risk.tail.gaussian?.monetary_expected_shortfall],
    ["Gaussian Monte Carlo",simulation?.metrics.var.estimate,simulation?.metrics.expected_shortfall.estimate,
      simulation?.metrics.monetary_var,simulation?.metrics.monetary_expected_shortfall],
  ] as const;
  return <div className="risk-table-scroll"><table className="portfolio-bounds" aria-label="Matched horizon tail risk comparison">
    <thead><tr><th>Model</th><th>VaR</th><th>Expected Shortfall</th><th>VaR (notional units)</th><th>ES (notional units)</th></tr></thead>
    <tbody>{models.map(([name,varValue,es,money,moneyEs])=><tr key={name}><th scope="row">{name}</th><td>{pct(varValue)}</td>
      <td>{pct(es)}</td><td>{num(money)}</td><td>{num(moneyEs)}</td></tr>)}</tbody></table></div>;
}

export function HistoricalTails({history,risk,simulation}: {history:HistoryData;risk?:Summary;simulation?:SimulationResult}) {
  const results=history.sensitivities;
  return <>
    <p>{num(history.horizon_observations,0)} complete compounded horizon observations</p>
    <div className="risk-chart-grid">
      <DistributionChart title="Historical return distribution" description="Compounded portfolio returns over overlapping historical windows."
        histogram={history.return_distribution} percentage/>
      <DistributionChart title="Historical loss distribution" description="Positive values denote losses. The shaded tail starts at VaR. ES is the mean of the upper loss tail."
        histogram={history.loss_distribution} percentage varValue={risk?.tail.historical?.var} esValue={risk?.tail.historical?.expected_shortfall}/>
      {results.length>0&&<RiskChart title="Confidence-level sensitivity"
        description="Historical tail estimates are evaluated across confidence levels at the same horizon. Monte Carlo series appear for a matching calibrated run."
        option={{legend,xAxis:{type:"category",axisLabel,data:results.map(row=>pct(row.confidence))},yAxis:{axisLabel:{formatter:"{value}%"}},
          series:[
            {type:"line",name:"Historical VaR",data:results.map(row=>100*row.historical_var)},
            {type:"line",name:"Historical ES",data:results.map(row=>100*row.historical_es)},
            ...(simulation?[
              {type:"line" as const,name:"Monte Carlo VaR",data:results.map(row=>100*simulation.sensitivity[String(row.confidence)].var)},
              {type:"line" as const,name:"Monte Carlo ES",data:results.map(row=>100*simulation.sensitivity[String(row.confidence)].expected_shortfall)},
            ]:[]),
          ]}}/>}
    </div>
    {risk&&<TailMethods risk={risk} simulation={simulation}/>}
    <Warnings values={history.metadata.warnings}/>
  </>;
}

export function BacktestResults({data,showTimeline}: {data:Backtest;showTimeline:boolean}) {
  const r=data.result;
  const tests=[["Kupiec unconditional coverage",r.kupiec],["Christoffersen independence",r.christoffersen],
    ["Christoffersen conditional coverage",r.conditional_coverage]] as const;
  return <>
    <MetricGrid items={[{label:"Scored horizons",value:num(r.observations,0)},{label:"Exceptions",value:num(r.exceptions,0)},
      {label:"Observed exception frequency",value:pct(r.exception_rate)},
      {label:"Expected exception frequency",value:pct(r.expected_exception_rate),note:`${num(r.expected_exceptions)} expected exceptions`}]}/>
    <p>Each forecast precedes its realized horizon. These fixed weights provide a hypothetical backtest. Sparse outcomes and dependence can limit inference.</p>
    {!r.available&&<p className="risk-limit">{r.reason}</p>}
    <div className="risk-table-scroll"><table className="portfolio-bounds"><thead><tr><th>Likelihood-ratio test</th><th>Statistic</th><th>p-value</th></tr></thead>
      <tbody>{tests.map(([name,result])=><tr key={name}><th scope="row">{name}</th><td>{num(result?.statistic,4)}</td><td>{num(result?.p_value,4)}</td></tr>)}</tbody>
    </table></div>
    <p>A large p-value can reflect limited test power. It does not establish the model’s accuracy.</p>
    {showTimeline&&r.series.length>0&&<RiskChart title="VaR exception timeline"
      description="Forecast thresholds and realized losses are plotted at the end of nonoverlapping horizons. Diamonds mark exceptions."
      option={exceptionOption(data)}/>}
    <details className="risk-warnings"><summary>Latest forecast dates and exceptions</summary>
      <div className="risk-table-scroll"><table className="portfolio-bounds"><thead><tr><th>Training end</th><th>Horizon first return</th>
        <th>Realized horizon end</th><th>VaR</th><th>Loss</th><th>Exception</th></tr></thead>
        <tbody>{r.series.slice(-24).map(row=><tr key={row.date}><td>{row.estimation_end}</td><td>{row.forecast_start}</td>
          <td>{row.date}</td><td>{pct(row.var)}</td><td>{pct(row.actual_loss)}</td>
          <td>{row.exception==null?"Unscored":row.exception?"Yes":"No"}</td></tr>)}</tbody></table></div>
    </details>
    <Warnings values={r.warnings}/>
  </>;
}

export function MonteCarloResults({data}: {data:SimulationResult}) {
  const origin=data.metadata.estimation_end;
  return <>
    <MetricGrid items={[{label:"Forecast origin",value:origin},{label:"Trading-day horizon",value:num(data.metadata.horizon,0)},
      {label:"Simulation paths",value:num(data.metadata.simulations,0),note:`Seed ${data.metadata.seed}`},
      {label:"Monte Carlo VaR",value:pct(data.metrics.var.estimate)},
      {label:"Monte Carlo Expected Shortfall",value:pct(data.metrics.expected_shortfall.estimate)},
      {label:"Probability of loss",value:pct(data.metrics.loss_probability.estimate)}]}/>
    <p>Seeded daily-rebalanced paths conditional on fitted daily returns. Monetary values use the configured notional.</p>
    {pathChart(data)}
    <div className="risk-chart-grid">
      <DistributionChart title="Monte Carlo terminal value" description="Binned terminal notional values across simulated paths."
        histogram={data.distributions.terminal_values}/>
      <DistributionChart title="Monte Carlo portfolio losses" description="Binned simulated horizon losses. The shaded area starts at Monte Carlo VaR."
        histogram={data.distributions.losses} percentage varValue={data.metrics.var.estimate} esValue={data.metrics.expected_shortfall.estimate}/>
    </div>
    <details className="risk-warnings"><summary>Fan percentiles and sampling uncertainty</summary>
      <p>Median and 50% and 90% percentile bands. Selected sample paths are seeded. Uncertainty intervals condition on the fitted model.</p>
      <div className="risk-table-scroll"><table className="portfolio-bounds"><thead><tr><th>Trading day</th><th>5th</th><th>25th</th>
        <th>Median</th><th>75th</th><th>95th</th></tr></thead><tbody>{data.paths.days.filter((day,i)=>i===0||i===data.paths.days.length-1)
          .map(day=><tr key={day}><th>{day}</th>{(["5","25","50","75","95"] as const).map(q=>
            <td key={q}>{num(data.paths.percentiles[q][day])}</td>)}</tr>)}</tbody></table></div>
    </details>
    <Warnings values={data.metadata.warnings}/>
  </>;
}

export function RegimeSimulationComparison({data}: {data:SwitchingResult}) {
  const models=[["Phase 6 unconditional comparator",data.baseline],["Markov-switching",data.switching]] as const;
  return <>
    <p>Decision close {data.metadata.decision_timestamp} · {data.switching.metadata.horizon} trading days · seed {data.switching.metadata.seed}.
      Both runs use the same portfolio, rebalancing schedule, and simulation count. The unconditional comparator uses its own sample covariance fit.</p>
    <div className="risk-table-scroll"><table className="portfolio-bounds" aria-label="Unconditional and Markov-switching risk"><thead><tr><th>Distribution</th><th>VaR</th><th>ES</th>
      <th>Loss probability</th><th>Median terminal value</th></tr></thead><tbody>{models.map(([name,model])=><tr key={name}><th>{name}</th>
        <td>{pct(model.metrics.var.estimate)}</td><td>{pct(model.metrics.expected_shortfall.estimate)}</td>
        <td>{pct(model.metrics.loss_probability.estimate)}</td><td>{num(model.metrics.median_terminal_value)}</td></tr>)}</tbody></table></div>
    {pathChart(data.switching)}
    <RiskChart title="Baseline and switching loss distributions" description="Normalized simulated bin densities on the same horizon and loss scale."
      option={{legend,xAxis:{type:"value",name:"Loss (%)",axisLabel},yAxis:{name:"Density",axisLabel},
        series:models.map(([name,model])=>{const h=model.distributions.losses;
          return {type:"line",name,step:"end",showSymbol:false,data:[...h.counts.map((n,i)=>
            [100*h.edges[i],n/(model.metadata.simulations*100*(h.edges[i+1]-h.edges[i]))]),[100*h.edges.at(-1)!,0]]};})}}/>
    <Warnings values={data.metadata.warnings}/>
  </>;
}
