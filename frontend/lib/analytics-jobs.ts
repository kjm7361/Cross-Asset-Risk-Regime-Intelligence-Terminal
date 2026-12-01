const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export interface JobActivity {
  id: string;
  status: "queued" | "running" | "completed" | "failed" | "cancelled";
  execution_ms: number | null;
  cancel_requested: boolean;
  deadline_exceeded: boolean;
  error: {code: string; message: string} | null;
}

async function request<T>(path:string, options?:RequestInit):Promise<T> {
  const response = await fetch(API+path,{cache:"no-store",...options});
  if(!response.ok){
    const body=await response.json().catch(()=>null);
    throw new Error(body?.detail?.message??`Request failed (${response.status})`);
  }
  return response.json();
}

export function cancelJob(id:string) {
  return request<JobActivity>(`/api/jobs/${id}/cancel`,{method:"POST"});
}

export function jobEndpoint<T>(operation:string) {
  return async (configuration:unknown, signal:AbortSignal, onActivity?:(job:JobActivity)=>void):Promise<T> => {
    signal.throwIfAborted();
    let job=await request<JobActivity>("/api/jobs",{
      method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({operation,configuration}),
    });
    const id=job.id;
    // Even if input changed while submitting, the returned ID lets us cancel the obsolete job.
    const onAbort=()=>void cancelJob(id).catch(()=>{});
    signal.addEventListener("abort",onAbort,{once:true});
    try {
      if(signal.aborted)onAbort();
      signal.throwIfAborted();
      onActivity?.(job);
      while(job.status==="queued"||job.status==="running"){
        await new Promise(resolve=>setTimeout(resolve,300));
        signal.throwIfAborted();
        job=await request<JobActivity>(`/api/jobs/${id}`,{signal});
        onActivity?.(job);
      }
      if(job.status!=="completed")throw new Error(job.error?.message??"Calculation cancelled.");
      return await request<T>(`/api/jobs/${id}/result`,{signal});
    } finally {
      signal.removeEventListener("abort",onAbort);
    }
  };
}
