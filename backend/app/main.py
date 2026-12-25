from datetime import timezone
import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from .analytics import classify_regime, risk_metrics
from .config import settings
from .data_engine import UNIVERSE, DataError, dataset_version, dataset_metadata, load_prices, refresh_yahoo, refresh_fred, load_fred, returns
from .regimes import build_features, fit_hmm_candidates, walk_forward_probabilities
from .dependencies import covariance_matrix, correlation_network, pca_analysis, rolling_covariance
from .schemas import Asset, Dashboard, DatasetMetadata, Metric
from .risk.routes import router as risk_router
from .portfolio.routes import router as portfolio_router
from .simulation.routes import router as simulation_router
from .stress.routes import router as stress_router
from .regime_risk.routes import router as regime_risk_router
from .dashboard.routes import router as risk_dashboard_router
from .research.robust_routes import router as robust_router
from .research.statistical_routes import router as statistical_router
from .research.benchmark_routes import router as benchmark_router

app = FastAPI(title=settings.app_name, version="0.1.0")
app.include_router(risk_router)
app.include_router(portfolio_router)
app.include_router(simulation_router)
app.include_router(stress_router)
app.include_router(regime_risk_router)
app.include_router(risk_dashboard_router)
app.include_router(benchmark_router)
app.include_router(statistical_router)
app.include_router(robust_router)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins.split(","), allow_methods=["*"], allow_headers=["*"], expose_headers=["X-Request-ID"])

@app.exception_handler(DataError)
async def data_error(_, exc):
    from fastapi.responses import JSONResponse
    return JSONResponse(status_code=422, content={"error": {"code": "DATA_ERROR", "message": str(exc)}})

@app.get("/api/health")
def health(): return {"status": "ok"}

@app.get("/api/assets", response_model=list[Asset])
def assets(): return [Asset(ticker=k, name=v[0], asset_class=v[1]) for k,v in UNIVERSE.items()]

@app.get("/api/dashboard", response_model=Dashboard)
def dashboard(window: int = Query(12, ge=3, le=120), method: str = Query("pearson", pattern="^(pearson|spearman)$")):
    prices, source, updated = load_prices(settings.data_dir)
    r = returns(prices)
    complete = r.dropna(axis=1, thresh=max(3, len(r)//2))
    equal = complete.mean(axis=1)
    metrics = risk_metrics(equal)
    rolling_corr = complete.tail(window).corr(method=method)
    regime = classify_regime(complete, max(3, min(12, window//2)))
    normalized = prices.apply(lambda s: s / s.dropna().iloc[0] * 100 if s.notna().any() else s)
    last_regime = regime.iloc[-1]
    as_of = prices.index[-1].date()
    metric_rows = [
      Metric(key="regime", label="Estimated regime", value=last_regime.regime, window=f"{window} observations", as_of=as_of),
      Metric(key="probability", label="Classifier confidence", value=float(last_regime.confidence), unit="%", window="distance from expanding volatility median", as_of=as_of),
      Metric(key="volatility", label="Realized volatility", value=metrics["annualized_volatility"], unit="% annualized", window="full available sample", as_of=as_of),
      Metric(key="correlation", label="Average correlation", value=float((rolling_corr.values.sum()-len(rolling_corr))/(len(rolling_corr)*(len(rolling_corr)-1))), window=f"{window} observations", as_of=as_of),
      Metric(key="drawdown", label="Maximum drawdown", value=metrics["max_drawdown"], unit="%", window="full available sample", as_of=as_of),
      Metric(key="stress", label="Historical ES (95%)", value=metrics["historical_es"], unit="daily loss %", window="full available sample", as_of=as_of),
    ]
    points = {c: [{"date": i.date(), "value": float(v)} for i,v in normalized[c].dropna().items()] for c in normalized.columns}
    regimes = [{"date": i.date().isoformat(), "label": x.regime, "confidence": float(x.confidence)} for i,x in regime.iterrows()]
    return Dashboard(dataset_id=dataset_version(prices, source), source=source, updated_at=updated.astimezone(timezone.utc),
      date_start=prices.index[0].date(), date_end=as_of, metrics=metric_rows, normalized_prices=points, regime=regimes,
      correlation=rolling_corr.fillna(0).to_dict(), observations=len(complete.tail(window)),
      limitations=["ETF proxies are not identical to direct holdings of their underlying asset classes.",
        "The default regime label is a transparent volatility-threshold baseline, not a fitted HMM.",
        "Bundled data are a reproducible historical sample; refresh Yahoo data for current observations."])

@app.post("/api/data/refresh")
def refresh():
    version, rows = refresh_yahoo(settings.data_dir)
    return {"dataset_id": version, "rows": rows, "status": "completed"}

@app.post("/api/data/macro/refresh")
def refresh_macro(): return refresh_fred(settings.data_dir)

@app.get("/api/datasets/current", response_model=DatasetMetadata)
def current_dataset(): return dataset_metadata(settings.data_dir)

@app.get("/api/regimes/hmm")
def hmm_regimes(seed: int=Query(42,ge=0,le=2_147_483_647), train_fraction: float=Query(.75,ge=.6,le=.9)):
    prices, source, _=load_prices(settings.data_dir)
    try:
        macro=load_fred(settings.data_dir); features=build_features(prices,macro=macro)
        result=fit_hmm_candidates(features,seed=seed,train_fraction=train_fraction)
    except ValueError as exc: raise HTTPException(422,detail={"code":"INSUFFICIENT_REGIME_DATA","message":str(exc)}) from exc
    asset_returns=returns(prices).reindex(features.index)
    decoded=pd.Series([x["state"] for x in result["timeline"]],index=features.index)
    result["asset_performance"]={}
    for state in range(result["selected_states"]):
        sample=asset_returns.loc[decoded==state]
        result["asset_performance"][str(state)]={a:{"mean_return":float(sample[a].mean()),"volatility":float(sample[a].std())}
            for a in sample if sample[a].notna().sum()>2}
    baseline=classify_regime(returns(prices[["SPY","IEF","LQD","HYG","SHY"]]).reindex(features.index),60)
    result["baseline_timeline"]=[{"date":i.date().isoformat(),"label":x.regime,"confidence":float(x.confidence)} for i,x in baseline.iterrows()]
    result["macro_source"]="FRED observed series" if macro is not None else "ETF proxy fallback"
    result.update({"dataset_id":dataset_version(prices,source),"source":source,"observations":len(features)})
    return result

@app.get("/api/regimes/walk-forward")
def walk_forward(states: int=Query(3,ge=2,le=5),minimum_train: int=Query(500,ge=120),refit_interval: int=Query(252,ge=20),seed: int=42):
    prices,source,_=load_prices(settings.data_dir); features=build_features(prices)
    try: rows=walk_forward_probabilities(features,states,minimum_train,refit_interval,seed)
    except ValueError as exc: raise HTTPException(422,detail={"code":"INSUFFICIENT_WALK_FORWARD_DATA","message":str(exc),"observations":len(features)}) from exc
    return {"dataset_id":dataset_version(prices,source),"states":states,"minimum_train":minimum_train,"refit_interval":refit_interval,
            "timeline":rows,"method":"Expanding-window fit on through-trained_through ETF-proxy features. The filtered result includes the dated close."}

@app.get("/api/dependencies/covariance")
def covariance(method: str=Query("sample",pattern="^(sample|ewma|ledoit_wolf)$"), window: int=Query(252,ge=20,le=5000)):
    prices,source,_=load_prices(settings.data_dir); r=returns(prices).tail(window)
    try: cov=covariance_matrix(r,method)
    except ValueError as exc: raise HTTPException(422,detail={"code":"INSUFFICIENT_DATA","message":str(exc)}) from exc
    return {"dataset_id":dataset_version(prices,source),"method":method,"window":len(r.dropna()),"assets":cov.columns.tolist(),"matrix":cov.to_numpy().tolist()}

@app.get("/api/dependencies/covariance/rolling")
def covariance_rolling(asset_a: str="SPY",asset_b: str="IEF",window: int=Query(60,ge=10,le=1000)):
    prices,source,_=load_prices(settings.data_dir)
    try: series=rolling_covariance(returns(prices),asset_a,asset_b,window)
    except ValueError as exc: raise HTTPException(422,detail={"code":"INVALID_ASSET","message":str(exc)}) from exc
    return {"dataset_id":dataset_version(prices,source),"asset_a":asset_a,"asset_b":asset_b,"window":window,
            "series":[{"date":i.date().isoformat(),"value":float(v)} for i,v in series.items()]}

@app.get("/api/dependencies/pca")
def pca(window: int=Query(252,ge=20,le=5000)):
    prices,source,_=load_prices(settings.data_dir)
    try: result=pca_analysis(returns(prices).tail(window))
    except ValueError as exc: raise HTTPException(422,detail={"code":"INSUFFICIENT_PCA_DATA","message":str(exc)}) from exc
    result["dataset_id"]=dataset_version(prices,source); return result

@app.get("/api/dependencies/network")
def network(window: int=Query(60,ge=10,le=1000), threshold: float=Query(.4,ge=0,le=1), method: str=Query("pearson",pattern="^(pearson|spearman)$"), as_of: str|None=None):
    prices,source,_=load_prices(settings.data_dir)
    if as_of:
        prices=prices.loc[:as_of]
        if prices.empty: raise HTTPException(422,detail={"code":"INVALID_DATE","message":"No observations on or before as_of"})
    result=correlation_network(prices,window,threshold,method)
    result["dataset_id"]=dataset_version(prices,source); result["as_of"]=prices.index[-1].date().isoformat(); return result



from .execution.routes import install as install_execution
install_execution(app)
