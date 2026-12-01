"""Run from backend with python -m benchmarks.phase9."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from threading import Barrier
import resource
import json
import platform
import statistics
import time
import tracemalloc

from fastapi.testclient import TestClient

from app.config import settings
from app.data_engine import load_prices, returns, UNIVERSE
from app.main import app


def workloads(client, large=False):
    weights = {"SPY": .6, "IEF": .4}
    risk = {"weights": weights, "estimation_window": 252}
    regime = {"assets": ["SPY", "IEF"], "states": 2, "training_window": 1000, "estimation_window": 504, "minimum_observations": 5}
    portfolio = {"weights": weights}
    jobs = {
        "covariance": ("/api/dependencies/covariance", None),
        "correlation": ("/api/dependencies/network", None),
        "pca": ("/api/dependencies/pca", None),
        "hmm_fit": ("/api/regimes/hmm", None),
        "regime_probabilities": ("/api/regime-risk/transitions", regime),
        **{method: ("/api/portfolio/optimize", {"assets": ["SPY","IEF","GLD"], "method":method,
                                               "estimation_window":252,"frontier_points":5})
           for method in ("equal_weight","minimum_variance","mean_variance","risk_parity","maximum_diversification","minimum_cvar")},
        "efficient_frontier": ("/api/portfolio/efficient-frontier",{"assets":["SPY","IEF","GLD"],"frontier_points":12}),
        "var_es": ("/api/risk", risk),
        "backtest": ("/api/risk/backtest", {**risk,"forecast_from":"2022-01-01","horizon":5}),
        "gaussian": ("/api/simulation/run", {**risk,"simulations":5000,"horizon":21}),
        "student_t": ("/api/simulation/run", {**risk,"simulations":5000,"horizon":21,"model":"student_t"}),
        "bootstrap": ("/api/simulation/run", {**risk,"simulations":5000,"horizon":21,"model":"bootstrap"}),
        "moving_block": ("/api/simulation/run", {**risk,"simulations":5000,"horizon":21,"model":"bootstrap","bootstrap_method":"moving_block"}),
        "switching": ("/api/regime-risk/simulate", {**regime,"weights":weights,"horizon":21,"simulations":5000}),
        "historical_stress": ("/api/stress/historical", {"portfolio":portfolio,"window":{"scenario":"covid_2020"}}),
        "factor_stress": ("/api/stress/factors", {"portfolio":portfolio,"factors":["equity","dollar","commodity"]}),
        "reverse_stress": ("/api/stress/reverse", {"portfolio":portfolio,"kind":"asset","exposure":"SPY","lower":-.8,"upper":0,"target_loss":.10}),
        "stressed_mc": ("/api/stress/monte-carlo", {"portfolio":portfolio,"horizon":21,"simulations":5000,"dependence":{"mode":"cross_asset_crowding","strength":.3}}),
    }
    if large:
        assets = list(UNIVERSE)
        jobs = {"gaussian_100k_252_16":("/api/simulation/run", {
            "weights":dict.fromkeys(assets,1/len(assets)), "simulations":100000, "horizon":252,
            "estimation_window":252,"strategy":"periodic","rebalance_interval":1})}
    def invoke(path, body):
        response = client.get(path) if body is None else client.post(path, json=body)
        if response.status_code != 200:
            raise RuntimeError(f"{path}: {response.status_code} {response.text[:250]}")
        return response.json()
    prices = load_prices(settings.data_dir)[0]
    yield "load_prices", lambda: load_prices(settings.data_dir)
    yield "returns", lambda: returns(prices)
    for label, (path, body) in jobs.items():
        yield label, lambda path=path,body=body: invoke(path,body)


def numerical_digest(value):
    volatile = {"started_at","calculated_at","elapsed_ms","dataset_id"}
    def strip(x):
        if isinstance(x,dict):
            return {key:strip(value) for key,value in x.items() if key not in volatile}
        if isinstance(x,list):
            return [strip(item) for item in x]
        return x
    return sha256(json.dumps(strip(value),sort_keys=True).encode()).hexdigest()


def concurrent_workloads(client, operations, repeats):
    response = {}
    names = ("var_es","minimum_variance","gaussian")
    for count in (1,5,10):
        response[count] = {}
        for kind in (*names,"mixed"):
            rows = []
            for _ in range(repeats):
                barrier = Barrier(count)
                def one(index):
                    barrier.wait(timeout=10)
                    start = time.perf_counter()
                    try:
                        operations[names[index%3] if kind=="mixed" else kind]()
                        status = "ok"
                    except RuntimeError as failure:
                        status = str(failure).split(": ",1)[-1].split(" ",1)[0]
                    return 1000*(time.perf_counter()-start), status
                with ThreadPoolExecutor(count) as executor:
                    start = time.perf_counter()
                    rows.extend(executor.map(one,range(count)))
                    elapsed = time.perf_counter()-start
            durations = [delay for delay,_ in rows]
            response[count][kind] = {"errors":sum(status!="ok" for _,status in rows),
                "repetitions":repeats,"requests":len(rows),"last_batch_requests_per_second":count/elapsed,
                "median_ms":statistics.median(durations),"p95_ms":statistics.quantiles(durations,n=20,method="inclusive")[-1]}
    return response


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--large",action="store_true")
    parser.add_argument("--concurrency",action="store_true")
    parser.add_argument("--uncached",action="store_true",help="Clear process caches before each timed repetition")
    options = parser.parse_args()
    if options.repeats<2:
        parser.error("at least two repetitions are required")
    prices = load_prices(settings.data_dir)[0]
    results = {}
    with TestClient(app) as client:
        operations = dict(workloads(client,options.large))
        if options.concurrency:
            print(json.dumps({"mixed_load":concurrent_workloads(client,operations,options.repeats),
                              "process_maxrss_raw":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss},indent=2))
            return
        for name, run in operations.items():
            if options.large and not name.startswith("gaussian_"):
                continue
            try:
                timings = []
                cpu = []
                for _ in range(options.repeats):
                    if options.uncached:
                        client.delete("/api/execution/cache")
                    start, cpu_start = time.perf_counter(), time.process_time()
                    run()
                    timings.append(1000*(time.perf_counter()-start))
                    cpu.append(1000*(time.process_time()-cpu_start))
                if options.uncached:
                    client.delete("/api/execution/cache")
                tracemalloc.start()
                try:
                    result=run()
                    peak = tracemalloc.get_traced_memory()[1]
                finally:
                    tracemalloc.stop()
                results[name] = dict(first_ms=timings[0], mean_ms=statistics.mean(timings),
                    median_ms=statistics.median(timings), p95_ms=statistics.quantiles(timings,n=20,method="inclusive")[-1],
                    cpu_mean_ms=statistics.mean(cpu), python_peak_bytes=peak,
                    numerical_digest=numerical_digest(result) if isinstance(result,dict) else None)
            except (RuntimeError, ValueError) as error:
                results[name] = {"error":str(error)}
    print(json.dumps({"platform":platform.platform(),"python":platform.python_version(),"prices":prices.shape,
                      "repetitions":options.repeats,"workloads":results,"process_maxrss_raw":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss},indent=2))


if __name__ == "__main__":
    main()
