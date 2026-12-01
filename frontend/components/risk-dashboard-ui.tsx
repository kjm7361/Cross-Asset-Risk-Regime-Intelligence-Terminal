"use client";

import {useId,type ReactNode} from "react";
import {Info} from "lucide-react";
import ReactECharts from "echarts-for-react";
import {useReducedMotion} from "framer-motion";
import type {EChartsOption} from "echarts";
import type {DashboardPanel} from "../lib/use-dashboard-panel";
import type {RiskMetadata} from "../lib/dashboard-api";

export const pct=(value:number | null | undefined)=>value==null?"Unavailable":`${(100*value).toFixed(2)}%`;
export const num=(value:number | null | undefined,digits=2)=>value==null?"Unavailable":value.toLocaleString("en-US",{maximumFractionDigits:digits});
export const decimal=(value:number | null | undefined)=>value==null?"Unavailable":value.toPrecision(4);

interface MethodSpec {
  definition:string;assumptions:string;limits:string;formula?:string;
  meta?:{decision_timestamp?:string} & Partial<Pick<RiskMetadata,"estimation_start"|"estimation_end"|"return_frequency"|"confidence"|
    "horizon_observations"|"covariance_estimator"|"observations">>;
  sample?:string;frequency?:string;confidence?:string;horizon?:string;covariance?:string;
}
export function Methodology({spec}: {spec:MethodSpec}) {
  const {meta}=spec;
  return <details className="risk-method">
    <summary><Info size={13} aria-hidden="true"/> Methodology</summary>
    <div className="risk-method-body">
      <p>{spec.definition}</p>
      {spec.formula&&<p><code>{spec.formula}</code></p>}
      <dl>
        <dt>Estimation dates</dt><dd>{meta?.estimation_start??"—"} to {meta?.estimation_end??"—"}</dd>
        <dt>Frequency</dt><dd>{spec.frequency??meta?.return_frequency??"Daily where applicable"}</dd>
        <dt>Confidence</dt><dd>{spec.confidence??(meta?.confidence?pct(meta.confidence):"Not applicable")}</dd>
        <dt>Horizon</dt><dd>{spec.horizon??(meta?.horizon_observations?`${meta.horizon_observations} return periods`:"Not applicable")}</dd>
        <dt>Covariance</dt><dd>{spec.covariance??meta?.covariance_estimator??"Not used"}</dd>
        <dt>Sample</dt><dd>{spec.sample??(meta?.observations!=null?`${meta.observations} usable observations`:"See the panel results")}</dd>
      </dl>
      <p>{spec.assumptions}</p><p className="risk-limit">{spec.limits}</p>
      <a href="https://github.com/kjm7361/Cross-Asset-Risk-Regime-Intelligence-Terminal/blob/main/docs/MATHEMATICAL_MODELS.md"
        target="_blank" rel="noreferrer">Implementation notes</a>
    </div>
  </details>;
}

export function Warnings({values}: {values: string[] | undefined}) {
  return !!values?.length && <details className="risk-warnings"><summary>{values.length} methodological {values.length===1?"warning":"warnings"}</summary>
    <ul>{[...new Set(values)].map(w=><li key={w}>{w}</li>)}</ul>
  </details>;
}

export function Panel<T>({title,topic,panel,method,children,controls,waiting}: {
  title:string;topic?:string;panel:DashboardPanel<T>;method:MethodSpec;children:(data:T)=>ReactNode;controls?:ReactNode;waiting?:string;
}) {
  const id = useId();
  return <section className="panel risk-panel" aria-labelledby={id} aria-busy={panel.status==="loading"}>
    <div className="risk-panel-head"><div>{topic&&<small>{topic}</small>}<h2 id={id}>{title}</h2></div><Methodology spec={method}/></div>
    {controls}
    {panel.status==="ready"&&panel.data!==undefined&&children(panel.data)}
    {panel.status==="loading"&&<p className="risk-message" role="status">{panel.job?.cancel_requested?
      "Cancellation requested. A running calculation may still be finishing.":
      panel.job?.deadline_exceeded?"Deadline exceeded. Waiting for the calculation to stop.":
      panel.job?.status==="queued"?"Queued for analytical capacity…":
      panel.job?.status==="running"?"Running on an analytical worker…":`Calculating ${title.toLowerCase()}…`}</p>}
    {panel.cancel&&<button type="button" className="portfolio-optimize" onClick={panel.cancel}
      disabled={panel.job?.cancel_requested}>Cancel {title.toLowerCase()}</button>}
    {panel.job?.execution_ms!=null&&<p className="risk-timestamp">Execution {num(panel.job.execution_ms,0)} ms</p>}
    {panel.status==="idle"&&<p className="risk-message">{waiting??"Waiting for a valid portfolio configuration."}</p>}
    {panel.status==="stale"&&<p className="risk-message" role="status">Settings changed. Run this panel again to calculate current results.</p>}
    {panel.status==="error"&&<div className="risk-message" role="alert"><p>{panel.error}</p>
      <button className="portfolio-optimize" type="button" onClick={panel.run}>Retry {title.toLowerCase()}</button></div>}
    {panel.completed&&<p className="risk-timestamp">Received {new Date(panel.completed).toLocaleString()}</p>}
  </section>;
}

export function MetricGrid({items}: {items:{label:string;value:string;note?:string}[]}) {
  return <dl className="risk-metric-grid">
    {items.map(item=><div key={item.label}><dt>{item.label}</dt><dd>{item.value}</dd>{item.note&&<p>{item.note}</p>}</div>)}
  </dl>;
}

export const axisLabel={color:"#9cabc1"};
export const timeseriesZoom=[{type:"inside" as const,filterMode:"none" as const},{type:"slider" as const,height:14,bottom:9}];
export const legend={textStyle:axisLabel};
export const colors=["#8b7cf6","#35d0c4","#ef9f27","#d85a30","#55a7ff"];
export function RiskChart({title,description,option,height=265,sync}: {
  title:string;description:string;option:EChartsOption;height?:number;sync?:(chart:ReturnType<ReactECharts["getEchartsInstance"]>)=>void;
}) {
  const reduced=useReducedMotion();
  const id=useId();
  return <figure className="risk-chart" aria-labelledby={id}>
    <figcaption id={id}>{title}</figcaption>
    <ReactECharts option={{color:colors,animation:!reduced,animationDuration:320,
      grid:{top:48,left:72,right:22,bottom:58},tooltip:{trigger:"axis",backgroundColor:"#111a28",borderColor:"#283448",
        textStyle:{color:"#edf2fb"}},aria:{enabled:true,label:{description}},...option}}
      style={{height}} onChartReady={sync} notMerge/>
    <p className="risk-chart-caption">{description}</p>
  </figure>;
}
