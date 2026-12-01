from __future__ import annotations
import hashlib
from importlib.metadata import version
from platform import python_version
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pandas as pd
import json
import os
from tempfile import NamedTemporaryFile
from .execution.cache import Cache
from .execution.matrices import get_frame, get_json, matrix_key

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
    return get_frame(("returns-v1",log,matrix_key(clean)),
                     lambda: (np.log(clean / clean.shift(1)) if log else clean.pct_change(fill_method=None)).iloc[1:])

def dataset_digest(prices: pd.DataFrame, source: str) -> str:
    schema = json.dumps({"source": source, "columns": prices.columns.tolist()},
                        default=str, separators=(",", ":")).encode()
    payload = schema + b"\0" + pd.util.hash_pandas_object(prices, index=True).values.tobytes()
    return hashlib.sha256(payload).hexdigest()


def dataset_version(prices: pd.DataFrame, source: str) -> str:
    return "ds_" + dataset_digest(prices, source)[:12]

def bundled_prices() -> tuple[pd.DataFrame, str]:
    """Deterministic real historical month-end observations (public adjusted-close sample)."""
    path = Path(__file__).with_name("sample_prices.csv")
    return validate_prices(pd.read_csv(path, index_col="date", parse_dates=True)), "Bundled historical sample (Yahoo Finance adjusted close; refresh for current data)"

PRICE_CACHE = Cache(16_000_000, ttl=600, max_entries=24)


def file_identity(path):
    try:
        stat = path.stat()
        return str(path.resolve()), stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns
    except FileNotFoundError:
        return str(path.resolve()), None


FINGERPRINT_CACHE = Cache(4096, ttl=600, max_entries=32)


def content_identity(path):
    stamp = file_identity(path)
    if stamp[1] is None:
        return stamp, None
    def digest():
        with path.open("rb") as stream:
            value = hashlib.file_digest(stream,"sha256").hexdigest()
        if stamp != file_identity(path):
            raise DataError("dataset changed while fingerprinting; retry")
        return value
    value, _ = FINGERPRINT_CACHE.get(stamp,digest,len)
    return stamp,value


def dataset_identity(data_dir):
    return tuple(content_identity(path) for path in (
        data_dir/"processed"/"prices.parquet", data_dir/"processed"/"fred_macro.parquet",
        Path(__file__).with_name("sample_prices.csv")))


def load_prices(data_dir: Path, *, columns=None, through=None) -> tuple[pd.DataFrame, str, datetime]:
    cache = data_dir / "processed" / "prices.parquet"
    bundled = Path(__file__).with_name("sample_prices.csv")
    identity = file_identity(cache)
    selected = tuple(columns) if columns is not None else None
    cutoff = pd.Timestamp(through) if through is not None else None
    if cutoff is not None and cutoff.tzinfo is not None:
        cutoff = cutoff.tz_convert("UTC").tz_localize(None)

    def read():
        if identity[1] is not None:
            filters = None
            if cutoff is not None:
                import pyarrow as pa
                import pyarrow.parquet as pq
                schema = pq.ParquetFile(cache).schema_arrow
                indices = (schema.pandas_metadata or {}).get("index_columns", [])
                if len(indices)==1 and isinstance(indices[0],str):
                    field = schema.field(indices[0])
                    if pa.types.is_timestamp(field.type):
                        limit = cutoff.normalize()+pd.Timedelta(days=1)
                        if field.type.tz:
                            limit = limit.tz_localize("UTC").tz_convert(field.type.tz)
                        filters = [(field.name,"<",limit)]
            raw = pd.read_parquet(cache,columns=selected,filters=filters)
            frame = validate_prices(raw) if not raw.empty else raw
            source = "Yahoo Finance adjusted close (local cache)"
            updated = datetime.fromtimestamp(identity[3]/1e9, timezone.utc)
            if file_identity(cache) != identity:
                raise DataError("price cache changed during reading; retry")
        else:
            frame, source = bundled_prices()
            if selected is not None:
                frame = frame[list(selected)]
            updated = datetime.fromtimestamp(bundled.stat().st_mtime, timezone.utc)
        if cutoff is not None:
            frame = frame.loc[:cutoff]
        return frame, source, updated

    (frame, source, updated), _ = PRICE_CACHE.get(
        (identity, file_identity(bundled) if identity[1] is None else None, selected, cutoff),
        read, lambda result: int(result[0].memory_usage(deep=True).sum()))
    return frame.copy(deep=True), source, updated


def write_parquet(frame, target):
    with NamedTemporaryFile(dir=target.parent,suffix=".parquet",delete=False) as temporary:
        staged = Path(temporary.name)
    try:
        frame.to_parquet(staged)
        os.replace(staged,target)
    finally:
        staged.unlink(missing_ok=True)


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
    write_parquet(prices,target)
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
    return get_json(("dataset-metadata-v1", source, updated, matrix_key(prices)),
                    lambda: describe_dataset(prices, source, updated))


def describe_dataset(prices, source, updated):
    common = [c for c in ["SPY", "IEF", "LQD", "HYG", "SHY"] if c in prices]
    aligned = prices[common].dropna() if common else prices.dropna(axis=1, how="all")
    coverage = {c: {"start": prices[c].first_valid_index().date().isoformat(),
                    "end": prices[c].last_valid_index().date().isoformat(),
                    "observations": int(prices[c].count()), "missing": int(prices[c].isna().sum())}
                for c in prices if prices[c].notna().any()}
    digest = dataset_digest(prices, source)
    return {"dataset_id": "ds_" + digest[:12], "dataset_sha256": digest,
            "hash_scheme": "schema-and-indexed-rows-v2",
            "software": {"python": python_version(),
                         **{name: version(name) for name in ("numpy","pandas","scipy","scikit-learn","hmmlearn","pyarrow","fastapi")}},
            "source": source, "updated_at": updated.isoformat(),
            "coverage": coverage, "model_universe": common, "common_start": aligned.index.min().date().isoformat() if len(aligned) else None,
            "common_end": aligned.index.max().date().isoformat() if len(aligned) else None, "common_observations": len(aligned),
            "adjustment": "Adjusted close where supplied; Yahoo refresh requests unadjusted payload and selects Adj Close",
            "missing_policy": "No zero fill; model features use complete common-date observations."}

def refresh_fred(data_dir: Path, start: str="2005-01-01") -> dict:
    series={"credit_spread":"BAMLH0A0HYM2","yield_curve_slope":"T10Y2Y"}; frames=[]
    for name,code in series.items():
        url=f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={code}&cosd={start}"
        frame=pd.read_csv(url,index_col=0,parse_dates=True,na_values=".").rename(columns={code:name})
        frames.append(frame)
    macro=pd.concat(frames,axis=1).sort_index().dropna(how="all")
    target=data_dir/"processed"/"fred_macro.parquet"; target.parent.mkdir(parents=True,exist_ok=True); write_parquet(macro,target)
    meta={"source":"Federal Reserve Bank of St. Louis FRED","series":series,"retrieved_at":datetime.now(timezone.utc).isoformat(),
          "start":macro.index.min().date().isoformat(),"end":macro.index.max().date().isoformat(),"observations":len(macro),
          "dataset_id":dataset_version(macro,"fred")}
    (data_dir/"processed"/"fred_macro.metadata.json").write_text(json.dumps(meta,indent=2)); return meta

def load_fred(data_dir: Path) -> pd.DataFrame | None:
    path=data_dir/"processed"/"fred_macro.parquet"
    stamp = file_identity(path)
    if stamp[1] is None:
        return None

    def read():
        frame = pd.read_parquet(path)
        if file_identity(path) != stamp:
            raise DataError("macro cache changed during reading; retry")
        return frame

    frame, _ = PRICE_CACHE.get(("macro-v1",stamp),read,lambda table:int(table.memory_usage(deep=True).sum()))
    return frame.copy(deep=True)

