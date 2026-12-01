"""Measure bounded analytical job throughput and health latency using TestClient."""
from concurrent.futures import ThreadPoolExecutor
import json
import resource
from statistics import median, quantiles
from threading import Barrier
from time import perf_counter, sleep

from fastapi.testclient import TestClient
from app.main import app


def summarize(values):
    return {"median_ms":median(values),"p95_ms":quantiles(values,n=20,method="inclusive")[-1]} if len(values)>1 else {
        "median_ms":values[0],"p95_ms":values[0]} if values else {}


def run(client, users):
    group = ("risk.summary","portfolio.optimize","simulation.run")
    weights = {"SPY":.6,"IEF":.4}
    barrier=Barrier(users)

    def work(index):
        operation = group[index%3]
        config={"estimation_window":252,"weights":weights}
        if operation=="portfolio.optimize":
            config={"assets":["SPY","IEF","GLD"],"estimation_window":252,"frontier_points":5}
        if operation=="simulation.run":
            config.update(simulations=10000,horizon=21,seed=42)
        barrier.wait(timeout=10)
        started=perf_counter()
        response=client.post("/api/jobs",json={"operation":operation,"configuration":config})
        if response.status_code!=202:
            return {"status":response.status_code}
        row=response.json()
        while row["status"] in ("queued","running") and perf_counter()-started<10:
            sleep(.005)
            row=client.get("/api/jobs/"+row["id"]).json()
        return {"status":row["status"],"elapsed_ms":1000*(perf_counter()-started),
                "queue_ms":row["queue_ms"],"cache_status":row["cache_status"]}

    health = []
    with ThreadPoolExecutor(users) as pool:
        started=perf_counter()
        futures=[pool.submit(work,index) for index in range(users)]
        while not all(future.done() for future in futures):
            tick=perf_counter()
            assert client.get("/api/health").status_code==200
            health.append(1000*(perf_counter()-tick))
            sleep(.002)
        rows=[future.result() for future in futures]
        elapsed=perf_counter()-started
    completed=[row for row in rows if row["status"]=="completed"]
    return {"completed":len(completed),"errors":users-len(completed),"throughput_jobs_per_second":len(completed)/elapsed,
            "end_to_end":summarize([row["elapsed_ms"] for row in completed]),"queue":summarize([row["queue_ms"] for row in completed]),
            "health":summarize(health),"cache_status":[row["cache_status"] for row in completed]}


if __name__=="__main__":
    with TestClient(app) as client:
        output={}
        for users in (1,5,10):
            for phase in ("cold","warm"):
                if phase=="cold":
                    client.delete("/api/execution/cache")
                output[f"{users}-{phase}"]=run(client,users)
        output["process_maxrss_raw"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        print(json.dumps(output,indent=2))
