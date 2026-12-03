"""Optional Yahoo research acquisition. Never refreshes the application's pinned cache."""
from datetime import date, datetime, timedelta, timezone
from time import sleep
from uuid import uuid4
import json

import numpy as np
import pandas as pd

from ..data_engine import UNIVERSE, write_parquet


FIELDS = ("Open", "High", "Low", "Close", "Adj Close", "Volume")
PRICE_FIELDS = FIELDS[:-1]


def validate_bars(frame):
    if not isinstance(frame, pd.DataFrame) or frame.empty or set(FIELDS) - set(frame.columns):
        raise ValueError("provider payload missing required market fields")
    if not isinstance(frame.index, pd.DatetimeIndex) or not frame.index.is_monotonic_increasing or frame.index.has_duplicates:
        raise ValueError("provider timestamps must be sorted and unique")
    values = frame[list(FIELDS)].apply(pd.to_numeric, errors="raise")
    if values["Adj Close"].notna().sum() < 2:
        raise ValueError("provider supplied insufficient adjusted prices")
    if np.isinf(values).any().any() or (values[list(PRICE_FIELDS)] <= 0).any().any() or (values.Volume < 0).any():
        raise ValueError("provider supplied invalid prices or volume")
    return frame


def acquisition_window(start, through):
    if start >= through or through >= datetime.now(timezone.utc).date():
        raise ValueError("request must end in a completed historical period")
    return (through + timedelta(days=1)).isoformat()


def acquire_yahoo(root, start: date, through: date, fetch=None, attempts=3, pause=sleep):
    """Store original returned bars in a private, unique retrieval directory."""
    end = acquisition_window(start, through)
    if fetch is None:
        import yfinance as yf
        fetch = yf.download
    run = root / f"yahoo-{uuid4().hex}"
    run.mkdir(parents=True, exist_ok=False)
    errors = []
    for attempt in range(attempts):
        try:
            bars = fetch(list(UNIVERSE), start=start.isoformat(), end=end, interval="1d", actions=True,
                         auto_adjust=False, group_by="ticker", progress=False, threads=False)
            if not isinstance(bars.columns, pd.MultiIndex) or set(UNIVERSE) - set(bars.columns.get_level_values(0)):
                raise ValueError("provider did not supply the complete requested universe")
            for ticker in UNIVERSE:
                validate_bars(bars[ticker])
            if bars.index[0].date() < start or bars.index[-1].date() > through:
                raise ValueError("provider returned observations outside requested dates")
        except (ValueError, RuntimeError, OSError, AttributeError) as exc:
            errors.append(f"{type(exc).__name__}: {exc}")
            if attempt + 1 < attempts:
                pause(2**attempt)
        else:
            write_parquet(bars, run/"bars.parquet")
            break
    metadata = {"provider":"Yahoo Finance via yfinance","retrieved_at":datetime.now(timezone.utc).isoformat(),
                "start_requested":start.isoformat(),"end_exclusive":end,"frequency":"daily",
                "actions":True,"auto_adjust":False,"threads":False,"adjustment_field":"Adj Close",
                "attempt_errors":errors,"status":"available" if (run/"bars.parquet").exists() else "unavailable"}
    if metadata["status"] == "available":
        metadata.update(first_returned=bars.index[0].date().isoformat(), last_returned=bars.index[-1].date().isoformat(),
                        rows=len(bars), fields=sorted(set(bars.columns.get_level_values(1))))
    (run/"retrieval.json").write_text(json.dumps(metadata,indent=2)+"\n")
    return run, metadata
