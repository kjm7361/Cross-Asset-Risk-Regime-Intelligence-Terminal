"use client";

import {useEffect,useRef,useState} from "react";
import {cancelJob,type JobActivity} from "./analytics-jobs";
import {currentResult,inputKey} from "./dashboard-state";

interface Record<T> {key:string;run:number;data?:T;error?:string;completed?:string}
export type PanelStatus = "idle" | "loading" | "ready" | "error" | "stale";
export interface DashboardPanel<T> {
  status:PanelStatus;
  data?:T;
  error?:string;
  completed?:string;
  input:unknown;
  run:()=>void;
  job?:JobActivity;
  cancel?:()=>void;
}

export function useDashboardPanel<T>(
  input:unknown, loader:(input:unknown,signal:AbortSignal,onJob?:(job:JobActivity)=>void)=>Promise<T>, manual=false, delay=220,
):DashboardPanel<T> {
  const key=inputKey(input);
  const [request,setRequest]=useState<{key:string;run:number}>();
  const [retry,setRetry]=useState(0);
  const [record,setRecord]=useState<Record<T>>();
  const [activity,setActivity]=useState<{key:string;run:number;job:JobActivity}>();
  const sequence=useRef(0);
  const shouldRun=key !== null && (!manual || request?.key===key);
  const runNumber=manual ? request?.run??0 : retry;
  useEffect(()=>{
    if(manual && request && request.key!==key)setRequest(undefined);
  },[key,manual,request]);
  useEffect(()=>{
    if(!key || !shouldRun)return;
    const controller=new AbortController();
    const id=++sequence.current;
    const timer=window.setTimeout(()=>{
      loader(JSON.parse(key),controller.signal,job=>{
        if(!controller.signal.aborted&&sequence.current===id)setActivity({key,run:runNumber,job});
      }).then(data=>{
        if(!controller.signal.aborted&&sequence.current===id)setRecord({key,run:runNumber,data,completed:new Date().toISOString()});
      }).catch((failure:unknown)=>{
        if(!controller.signal.aborted&&sequence.current===id)setRecord({key,run:runNumber,error:failure instanceof Error?
          failure.message:"Calculation failed."});
      });
    },manual?0:delay);
    return ()=>{window.clearTimeout(timer);controller.abort();};
  },[key,loader,manual,shouldRun,runNumber,delay]);

  const same=record?.run===runNumber?currentResult(record && {key:record.key,data:record},key):undefined;
  const status:PanelStatus=key===null?"idle":!shouldRun?(record?.data?"stale":"idle"):
    same?.error?"error":same?.data!==undefined?"ready":"loading";
  const job=shouldRun&&activity?.key===key&&activity.run===runNumber?activity.job:undefined;
  const cancel=job&&(job.status==="queued"||job.status==="running")?()=>{
    const id=sequence.current;
    void cancelJob(job.id).then(updated=>{
      if(sequence.current===id)setActivity(current=>current?.job.id===job.id?{...current,job:updated}:current);
    }).catch((failure:unknown)=>{
      if(sequence.current===id)setRecord({key:key!,run:runNumber,error:failure instanceof Error?failure.message:"Cancellation failed."});
    });
  }:undefined;
  return {status,job,cancel,data:status==="ready"?same?.data:undefined,error:status==="error"?same?.error:undefined,
    completed:status==="ready"?same?.completed:undefined,input,
    run:()=>{if(key)manual?setRequest(old=>({key,run:(old?.run??0)+1})):setRetry(value=>value+1);}};
}
