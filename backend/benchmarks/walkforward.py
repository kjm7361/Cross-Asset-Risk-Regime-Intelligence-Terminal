"""Run from backend with .venv/bin/python -m benchmarks.walkforward."""
from datetime import date
import resource
import sys

from app.research.walkforward import Config, EqualWeight, Model, run

for end in (date(2018,12,31), date(2021,12,31)):
    for frequency, window, universe in (("monthly","rolling","primary"),
                                        ("quarterly","expanding","extended")):
        model = Model(covariance_estimator="sample", rebalance=frequency, estimation_window=window)
        result = run(Config(through=end, model=model, universe=universe), EqualWeight())
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        mib = peak / (1024**2 if sys.platform == "darwin" else 1024)
        print(end, frequency, window, universe, len(result.marks), len(result.executions),
              round(result.seconds,3), round(mib,1), flush=True)
