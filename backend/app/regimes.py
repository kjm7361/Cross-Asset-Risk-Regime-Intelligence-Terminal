from __future__ import annotations
from hashlib import sha256
import pickle
from .execution.cache import Cache
import numpy as np
import pandas as pd
from scipy.special import logsumexp
from sklearn.preprocessing import StandardScaler
from hmmlearn.hmm import GaussianHMM
from .data_engine import returns

FEATURE_DEFINITIONS = {
    "market_return": "SPY arithmetic return at t",
    "realized_volatility": "20-observation trailing SPY volatility, including t",
    "equity_bond_correlation": "60-observation trailing SPY–IEF return correlation, including t",
    "credit_spread_proxy_change": "HYG return minus LQD return; a liquid credit-risk proxy, not an observed spread",
    "curve_proxy_change": "IEF return minus SHY return; a duration-price proxy, not a yield-curve slope",
    "credit_spread_change": "Daily change in FRED ICE BofA US High Yield Option-Adjusted Spread (BAMLH0A0HYM2)",
    "yield_curve_slope": "FRED 10-Year Treasury minus 2-Year Treasury constant-maturity spread (T10Y2Y)",
}

def build_features(prices: pd.DataFrame, vol_window: int = 20, corr_window: int = 60, macro: pd.DataFrame | None=None) -> pd.DataFrame:
    needed = ["SPY", "IEF", "SHY", "LQD", "HYG"]
    missing = set(needed) - set(prices)
    if missing: raise ValueError(f"regime features require: {', '.join(sorted(missing))}")
    r = returns(prices[needed])
    f = pd.DataFrame(index=r.index)
    f["market_return"] = r.SPY
    f["realized_volatility"] = r.SPY.rolling(vol_window, min_periods=vol_window).std()
    f["equity_bond_correlation"] = r.SPY.rolling(corr_window, min_periods=corr_window).corr(r.IEF)
    if macro is not None and {"credit_spread","yield_curve_slope"}.issubset(macro.columns):
        # Close-dated decisions only use macro observations labeled before that close.
        aligned=macro.reindex(macro.index.union(f.index)).sort_index().ffill().reindex(f.index).shift(1)
        f["credit_spread_change"] = aligned.credit_spread.diff()
        f["yield_curve_slope"] = aligned.yield_curve_slope
    else:
        f["credit_spread_proxy_change"] = r.HYG - r.LQD
        f["curve_proxy_change"] = r.IEF - r.SHY
    return f.replace([np.inf, -np.inf], np.nan).dropna()

def chronological_split(features: pd.DataFrame, train_fraction: float = .75) -> tuple[pd.DataFrame,pd.DataFrame]:
    cut = max(1, min(len(features)-1, int(len(features)*train_fraction)))
    return features.iloc[:cut], features.iloc[cut:]

def alignment(features, means):
    """Align refits by increasing training volatility, then mean market return."""
    volatility = features.index("realized_volatility")
    market = features.index("market_return")
    return np.lexsort((np.arange(len(means)), means[:, market], means[:, volatility]))


def filtered_probabilities(model: GaussianHMM, x: np.ndarray) -> tuple[np.ndarray,np.ndarray]:
    log_emission = model._compute_log_likelihood(x)
    filt = np.zeros_like(log_emission)
    pred = np.zeros_like(log_emission)
    prior = np.asarray(model.startprob_, dtype=float)
    for t in range(len(x)):
        pred[t] = prior / prior.sum()
        log_prior = np.log(pred[t], out=np.full_like(prior, -np.inf), where=pred[t] > 0)
        log_post = log_prior + log_emission[t]
        normalizer = logsumexp(log_post)
        if not np.isfinite(normalizer):
            raise ValueError("no reachable HMM state has a finite emission likelihood")
        filt[t] = np.exp(log_post - normalizer)
        prior = filt[t] @ model.transmat_
    return filt, pred

def parameter_count(states: int, features: int) -> int:
    return (states-1) + states*(states-1) + states*features + states*features*(features+1)//2

def state_interpretations(features: pd.DataFrame, states: np.ndarray, n_states: int) -> list[dict]:
    rows=[]
    for k in range(n_states):
        x=features.iloc[states==k]
        rows.append({"state":k,"mean_return":float(x.market_return.mean()) if len(x) else None,
                     "volatility":float(x.market_return.std()) if len(x)>1 else None,
                     "mean_correlation":float(x.equity_bond_correlation.mean()) if len(x) else None,"observations":len(x)})
    vol_order=sorted((row for row in rows if row["volatility"] is not None),key=lambda x:x["volatility"])
    for row in rows:
        row["interpretation"]="Insufficient observations"
    for rank,row in enumerate(vol_order):
        if len(vol_order)==1: row["interpretation"]="Only state with estimable volatility"
        elif rank==0: row["interpretation"]="Lower-volatility state"
        elif rank==len(rows)-1: row["interpretation"]="Higher-volatility state"
        else: row["interpretation"]="Intermediate state"
    return sorted(rows,key=lambda x:x["state"])

HMM_CACHE = Cache(4_000_000, ttl=600, max_entries=64)


def fit_gaussian_hmm(x, states: int, seed: int, *, iterations: int = 300, scope=None) -> GaussianHMM:
    key = ("gaussian-hmm-full-v1", scope, x.shape, x.dtype.str, x.strides, sha256(x.tobytes()).digest(), states, seed, iterations)

    def fit():
        model = GaussianHMM(n_components=states, covariance_type="full", n_iter=iterations, tol=1e-4,
                            random_state=seed, min_covar=1e-5, implementation="log").fit(x)
        return pickle.dumps(model)

    # Bytes are produced by this process only. Each caller receives an isolated estimator.
    result, _ = HMM_CACHE.get(key, fit, len)
    return pickle.loads(result)


def fit_hmm_candidates(features: pd.DataFrame, states=(2,3,4,5), seed: int=42, train_fraction: float=.75) -> dict:
    if len(features) < 120: raise ValueError(f"at least 120 complete observations required; found {len(features)}")
    train, validation = chronological_split(features, train_fraction)
    scaler=StandardScaler().fit(train)
    x_train=scaler.transform(train); x_all=scaler.transform(features)
    candidates=[]; fitted={}
    for k in states:
        model=fit_gaussian_hmm(x_train, k, seed)
        ll=float(model.score(x_train)); val_ll=float(model.score(x_all))-ll; p=parameter_count(k,x_train.shape[1])
        candidates.append({"states":k,"train_log_likelihood":ll,"validation_log_likelihood":val_ll,
                           "validation_log_likelihood_per_observation":val_ll/len(validation),"aic":2*p-2*ll,
                           "bic":p*np.log(len(x_train))-2*ll,"converged":bool(model.monitor_.converged)})
        fitted[k]=model
    selected=max(candidates,key=lambda x:x["validation_log_likelihood_per_observation"])["states"]
    model=fitted[selected]
    filtered,predicted=filtered_probabilities(model,x_all)
    smoothed=model.predict_proba(x_all); decoded=filtered.argmax(axis=1)
    stats=state_interpretations(features,decoded,selected)
    dates=[d.date().isoformat() for d in features.index]
    timeline=[]
    for i,d in enumerate(dates):
        timeline.append({"date":d,"state":int(decoded[i]),"filtered":filtered[i].tolist(),
                         "predicted":predicted[i].tolist(),"smoothed":smoothed[i].tolist()})
    durations=[float(1/(1-p)) if p < 1 else None for p in np.diag(model.transmat_)]
    return {"model":"Gaussian HMM","selected_states":selected,"selection":"maximum chronological validation log likelihood per observation",
            "candidates":candidates,"transition_matrix":model.transmat_.tolist(),"expected_durations":durations,
            "timeline":timeline,"state_statistics":stats,"feature_definitions":{k:FEATURE_DEFINITIONS[k] for k in features.columns},"random_seed":seed,
            "train_start":train.index[0].date().isoformat(),"train_end":train.index[-1].date().isoformat(),
            "validation_start":validation.index[0].date().isoformat(),"validation_end":validation.index[-1].date().isoformat(),
            "decision_eligible_after":validation.index[-1].date().isoformat(),
            "timeline_scope":"Retrospective diagnostics. Only filtered/predicted probabilities after model selection are decision-eligible.",
            "scaler_fit":"training observations only","smoothed_warning":"Hindsight-based; never use for historical decisions."}

def walk_forward_probabilities(features: pd.DataFrame,n_states: int=3,minimum_train: int=500,refit_interval: int=252,seed: int=42) -> list[dict]:
    if len(features)<=minimum_train: raise ValueError("insufficient observations for walk-forward estimation")
    rows=[]
    for start in range(minimum_train,len(features),refit_interval):
        stop=min(start+refit_interval,len(features)); train=features.iloc[:start]; test=features.iloc[start:stop]
        scaler=StandardScaler().fit(train); model=fit_gaussian_hmm(scaler.transform(train), n_states, seed)
        # Refilter training under the new fit to initialize the first test state.
        combined=pd.concat([train,test]); filtered,predicted=filtered_probabilities(model,scaler.transform(combined))
        order = alignment(list(features.columns), scaler.inverse_transform(model.means_))
        for i,date in enumerate(test.index,len(train)): rows.append({"date":date.date().isoformat(),"filtered":filtered[i,order].tolist(),
            "predicted":predicted[i,order].tolist(),"state":int(filtered[i,order].argmax()),"trained_through":train.index[-1].date().isoformat()})
    return rows

