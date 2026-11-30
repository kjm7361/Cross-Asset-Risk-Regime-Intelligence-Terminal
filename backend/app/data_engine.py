from __future__ import annotations
import hashlib
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pandas as pd
import json

UNIVERSE = {
    "SPY": ("US Large-Cap Equity", "Equities"), "QQQ": ("US Growth Equity", "Equities"),
    "IWM": ("US Small-Cap Equity", "Equities"), "EFA": ("Developed ex-US Equity", "Equities"),
    "EEM": ("Emerging Markets Equity", "Equities"), "TLT": ("Long Treasury ETF", "Fixed income"),
    "IEF": ("Intermediate Treasury ETF", "Fixed income"), "SHY": ("Short Treasury ETF", "Fixed income"),
    "LQD": ("Investment Grade Credit ETF", "Fixed income"), "HYG": ("High Yield Credit ETF", "Fixed income"),
    "GLD": ("Gold ETF", "Commodities"), "SLV": ("Silver ETF", "Commodities"),
    "USO": ("Oil ETF", "Commodities"), "DBC": ("Broad Commodities ETF", "Commodities"),
    "VNQ": ("US Real Estate ETF", "Real estate"), "UUP": ("US Dollar ETF", "Currency")
}

class DataError(RuntimeError): pass

def validate_prices(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty: raise DataError("price dataset is empty")
    out = df.copy()
    out.index = pd.to_datetime(out.index, utc=True).tz_convert(None).normalize()
    if out.index.hasnans: raise DataError("missing timestamps detected")
    if out.columns.has_duplicates: raise DataError("duplicate asset columns detected")
    if out.index.has_duplicates: raise DataError("duplicate timestamps detected")
    out = out.sort_index().apply(pd.to_numeric, errors="coerce")
    if np.isinf(out.to_numpy()).any() or (out <= 0).any().any():
        raise DataError("observed prices must be positive and finite")
    if not out.notna().any().any(): raise DataError("no observed prices")
    # Explicit missing sessions are retained so returns cannot bridge them.
    return out

def returns(prices: pd.DataFrame, log: bool = False) -> pd.DataFrame:
    clean = validate_prices(prices)
    return (np.log(clean / clean.shift(1)) if log else clean.pct_change(fill_method=None)).iloc[1:]

def dataset_version(prices: pd.DataFrame, source: str) -> str:
    schema = json.dumps({"source": source, "columns": prices.columns.tolist()},
                        default=str, separators=(",", ":")).encode()
    payload = schema + b"\0" + pd.util.hash_pandas_object(prices, index=True).values.tobytes()
    return "ds_" + hashlib.sha256(payload).hexdigest()[:12]

def bundled_prices() -> tuple[pd.DataFrame, str]:
    """Deterministic real historical month-end observations (public adjusted-close sample)."""
    path = Path(__file__).with_name("sample_prices.csv")
    return validate_prices(pd.read_csv(path, index_col="date", parse_dates=True)), "Bundled historical sample (Yahoo Finance adjusted close; refresh for current data)"

def load_prices(data_dir: Path) -> tuple[pd.DataFrame, str, datetime]:
    cache = data_dir / "processed" / "prices.parquet"
    if cache.exists():
        return validate_prices(pd.read_parquet(cache)), "Yahoo Finance adjusted close (local cache)", datetime.fromtimestamp(cache.stat().st_mtime, timezone.utc)
    frame, source = bundled_prices()
    return frame, source, datetime.now(timezone.utc)

def refresh_yahoo(data_dir: Path, start: str = "2005-01-01") -> tuple[str, int]:
    import yfinance as yf
    raw = yf.download(list(UNIVERSE), start=start, auto_adjust=False, progress=False, group_by="column")
    if raw.empty: raise DataError("provider returned no observations")
    field = "Adj Close"
    if field not in raw.columns.get_level_values(0):
        raise DataError("provider returned no adjusted-close field")
    prices = validate_prices(raw[field])
    target = data_dir / "processed" / "prices.parquet"
    target.parent.mkdir(parents=True, exist_ok=True)
    prices.to_parquet(target)
    coverage = {c: {"start": prices[c].first_valid_index().date().isoformat() if prices[c].notna().any() else None,
                    "end": prices[c].last_valid_index().date().isoformat() if prices[c].notna().any() else None,
                    "observations": int(prices[c].count()), "missing": int(prices[c].isna().sum())} for c in prices}
    source_name = "Yahoo Finance adjusted close (local cache)"
    metadata = {"dataset_id": dataset_version(prices, source_name), "provider": "Yahoo Finance via yfinance",
                "retrieved_at": datetime.now(timezone.utc).isoformat(), "start_requested": start,
                "price_field": field, "auto_adjust": False, "coverage": coverage}
    (data_dir / "processed" / "prices.metadata.json").write_text(json.dumps(metadata, indent=2))
    return dataset_version(prices, source_name), len(prices)

def dataset_metadata(data_dir: Path) -> dict:
    prices, source, updated = load_prices(data_dir)
    common = [c for c in ["SPY", "IEF", "LQD", "HYG", "SHY"] if c in prices]
    aligned = prices[common].dropna() if common else prices.dropna(axis=1, how="all")
    coverage = {c: {"start": prices[c].first_valid_index().date().isoformat(),
                    "end": prices[c].last_valid_index().date().isoformat(),
                    "observations": int(prices[c].count()), "missing": int(prices[c].isna().sum())}
                for c in prices if prices[c].notna().any()}
    return {"dataset_id": dataset_version(prices, source), "source": source, "updated_at": updated.isoformat(),
            "coverage": coverage, "model_universe": common, "common_start": aligned.index.min().date().isoformat(),
            "common_end": aligned.index.max().date().isoformat(), "common_observations": len(aligned),
            "adjustment": "Adjusted close where supplied; Yahoo refresh requests unadjusted payload and selects Adj Close",
            "missing_policy": "No zero fill; model features use complete common-date observations."}

def refresh_fred(data_dir: Path, start: str="2005-01-01") -> dict:
    series={"credit_spread":"BAMLH0A0HYM2","yield_curve_slope":"T10Y2Y"}; frames=[]
    for name,code in series.items():
        url=f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={code}&cosd={start}"
        frame=pd.read_csv(url,index_col=0,parse_dates=True,na_values=".").rename(columns={code:name})
        frames.append(frame)
    macro=pd.concat(frames,axis=1).sort_index().dropna(how="all")
    target=data_dir/"processed"/"fred_macro.parquet"; target.parent.mkdir(parents=True,exist_ok=True); macro.to_parquet(target)
    meta={"source":"Federal Reserve Bank of St. Louis FRED","series":series,"retrieved_at":datetime.now(timezone.utc).isoformat(),
          "start":macro.index.min().date().isoformat(),"end":macro.index.max().date().isoformat(),"observations":len(macro),
          "dataset_id":dataset_version(macro,"fred")}
    (data_dir/"processed"/"fred_macro.metadata.json").write_text(json.dumps(meta,indent=2)); return meta

def load_fred(data_dir: Path) -> pd.DataFrame | None:
    path=data_dir/"processed"/"fred_macro.parquet"
    return pd.read_parquet(path) if path.exists() else None

