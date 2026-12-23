"""Signal-only forecasts and validation-only scoring, with separate inputs."""
import numpy as np
import pandas as pd

from ..regimes import GaussianHMM, filtered_probabilities
from ..regime_risk.tails import mixture_tail
from ..risk.backtest import coverage_tests
from ..risk.tail import gaussian_loss
from .conditional import state_estimates
from .dataset import research_returns
from .inference import Observation
from .walkforward import digest


def normalization(training):
    clean = training.dropna().to_numpy()
    if not len(clean):
        raise ValueError("no complete training returns")
    mean = clean.mean(axis=0)
    return mean, np.mean(np.sum((clean-mean)**2,axis=1)**2)


def covariance_loss(matrix,z,scale,w):
    cov = np.asarray(matrix)
    if scale<=0 or not np.isfinite(scale):
        return None,None
    if cov.shape!=(len(z),len(z)) or not np.isfinite(cov).all() or not np.allclose(cov,cov.T):
        raise ValueError("invalid daily covariance")
    return np.sum((cov-np.outer(z,z))**2)/scale, (w@cov@w-(w@z)**2)**2


def covariance_rows(paths,returns,mean,scale,code):
    pair = ("E","R3") if code=="H2" else ("R1","R2")
    orders = {c:{o.signal:o for o in paths[c].executions} for c in (*pair,"E")}
    dates = list(returns.index.date)
    rows = []
    for i,d in enumerate(paths["E"].decisions):
        signal = d.close.date()
        j = np.searchsorted(dates,signal,side="right")
        if j+1>=len(dates):
            continue
        outcome = dates[j+1]
        a,b = [paths[c].decisions[i] for c in pair]
        if (tuple(returns)!=d.assets or any(x.close!=d.close or x.assets!=d.assets or
                x.input_hash!=d.input_hash or x.end!=signal for x in (a,b))):
            raise ValueError("unmatched calibration or asset ordering")
        fills = [orders[c].get(signal) for c in (*pair,"E")]
        reason = None
        z = returns.iloc[j+1].to_numpy()-mean
        if any(not o or o.actual!=dates[j] or o.first_outcome!=outcome for o in fills):
            reason = "missing or delayed execution"
        elif not np.isfinite(z).all():
            reason = "missing t+2"
        elif scale<=0:
            reason = "zero training scale"
        elif not all(x.target and x.target.forecast for x in (a,b)) or not d.target:
            reason = "missing forecast"
        elif code=="H5":
            u,v = a.target.conditional,b.target.conditional
            if (a.fit_id!=b.fit_id or not u or not v or u.selected is None or
                    (u.selected,u.dates,u.shrinkage,u.probability_history)!=
                    (v.selected,v.dates,v.shrinkage,v.probability_history)):
                reason = "unmatched state inputs"
        left = right = None
        details = {}
        if not reason:
            w = np.array([d.target.weights[c] for c in d.assets])
            left,details["variance_left"] = covariance_loss(a.target.forecast,z,scale,w)
            right,details["variance_right"] = covariance_loss(b.target.forecast,z,scale,w)
        rows.append(Observation(day=outcome,signal=signal,fill=fills[0].actual if fills[0] else None,
                    left=left,right=right,reason=reason,diagnostics=details,
                    fallback=next((x.target.fallback for x in (a,b) if x.target and x.target.fallback),None)))
    return rows


def pinball(loss,q):
    return (.95-int(loss<q))*(loss-q)


def fz(loss,q,e):
    if e<=0 or e<q:
        return None
    return max(loss-q,0)/(.05*e)+q/e+np.log(e)-1


class Forward:
    """Restore a dated Phase 5 fit in aligned state order, without re-estimation."""
    def __init__(self,fit):
        p = fit.parameters
        if not fit.converged or digest(p)!=fit.identifier:
            raise ValueError("unverified fit")
        self.fit = fit
        order = p["order"]
        self.model = GaussianHMM(n_components=len(order),covariance_type="full")
        self.model.means_ = np.asarray(p["means_"])[order]
        self.model.covars_ = np.asarray(p["covars_"])[order]
        self.model.transmat_ = np.asarray(p["transmat_"])[np.ix_(order,order)]
        self.model.startprob_ = np.asarray(p["training_posterior"])@self.model.transmat_
        self.history = pd.DataFrame()
        self.last = pd.Timestamp(fit.end)

    def advance(self,data,window):
        p = self.fit.parameters
        features = data.hmm_features
        new = features.loc[(features.index>self.last)&(features.index<=pd.Timestamp(data.decision)),p["columns"]]
        if not len(new) or new.index[-1].date()!=data.decision:
            raise ValueError("missing filter endpoint")
        x = (new.to_numpy()-p["center"])/p["scale"]
        post,_ = filtered_probabilities(self.model,x)
        self.model.startprob_ = post[-1]@self.model.transmat_
        self.history = pd.concat([self.history,pd.DataFrame(post,index=new.index)]).tail(window)
        self.last = new.index[-1]
        return self.model.startprob_@self.model.transmat_


def tail_inputs(data,stream,w,config):
    window = config.model.covariance_sessions
    first = stream.advance(data,window)
    r = data.simple_returns.loc[:pd.Timestamp(data.decision)].tail(window)
    if (tuple(r)!=data.eligible_assets or len(r)!=window or r.isna().any().any()
            or not r.index.equals(stream.history.index) or stream.fit.end>=r.index[0].date()):
        raise ValueError("ineligible calibration")
    loss = -r.to_numpy()@w
    baseline = gaussian_loss(loss.mean(),loss.std(ddof=1),.95)
    states = state_estimates(r,stream.history.to_numpy(),"R3",config.model.minimum_state_ess)
    info = {f"p2_{i}":v for i,v in enumerate(first)}
    info.update({f"ess_{i}":s.ess for i,s in enumerate(states)})
    if any(s.warning and p>0 for s,p in zip(states,first)):
        return baseline,None,info
    active = [(s,p) for s,p in zip(states,first) if p>0]
    mu = np.array([-w@s.mean for s,p in active])
    sd = np.sqrt([w@s.covariance.to_numpy()@w for s,p in active])
    return baseline,mixture_tail(mu,sd,np.array([p for s,p in active]),.95),info


def holdings(state,assets):
    # Marks only retain securities with nonzero shares. Targets are dense.
    if not state or not set(state.weights).issubset(assets):
        raise ValueError("missing E weights")
    w = np.array([state.weights.get(a,0.) for a in assets])
    if np.any(w<0) or not np.isclose(w.sum(),1,rtol=0,atol=1e-10):
        raise ValueError("invalid E weights")
    return w


def tail_rows(reader,paths,returns,auth,check):
    e,r = paths["E"],paths["R3"]
    fits = {f.signal:f for f in r.fits}
    scheduled = {d.close.date():d for d in r.decisions}
    targets = {d.close.date():d.target for d in e.decisions}
    marks = {m.day:m.state for m in e.marks}
    dates = [reader.plan.split.training.end,*returns.index.date]
    rows = []
    stream = None
    for i,day in enumerate(dates[:-2]):
        check()
        info = {}
        reason = None
        left = right = None
        try:
            if day in scheduled:
                stream = Forward(fits[day]) if day in fits else None
            if not stream:
                raise ValueError("missing scheduled model")
            data = reader.decision(as_of=day,window=r.config.model.covariance_sessions,**auth)
            state = targets[day] if day in targets else marks[day]
            w = holdings(state,tuple(returns))
            base,mix,info = tail_inputs(data,stream,w,r.config)
            if day in scheduled and not np.allclose([info[f"p2_{k}"] for k in range(len(stream.history.columns))],
                                                      scheduled[day].executable_prediction,atol=1e-10,rtol=0):
                raise RuntimeError("two-step reconstruction disagrees with saved forecast")
            loss = -w@returns.iloc[i+1].to_numpy()
            if not np.isfinite(loss):
                raise ValueError("missing daily outcome")
            info.update(loss=loss)
            for name,estimate in (("gaussian",base),("mixture",mix)):
                if estimate:
                    q,es = estimate
                    info.update({name+"_q":q,name+"_es":es,name+"_fz":fz(loss,q,es),
                                 name+"_hit":int(loss>q)})
            left = pinball(loss,base[0])
            if mix:
                right = pinball(loss,mix[0])
            else:
                reason = "insufficient conditional ESS"
        except (ValueError,np.linalg.LinAlgError) as exc:
            reason = str(exc)
        rows.append(Observation(signal=day,day=dates[i+2],fill=None,left=left,right=right,
                                reason=reason,diagnostics=info))
    return rows


def exceptions(rows,name):
    valid = [(i,r.diagnostics) for i,r in enumerate(rows) if not r.reason and r.right is not None]
    if not valid:
        return {"reason":"no paired forecasts"}
    flags = [bool(d[name+"_hit"]) for _,d in valid]
    linked = [j==i+1 for (i,_),(j,_) in zip(valid,valid[1:])]
    tests = coverage_tests(flags,.05,linked)
    counts = tests["christoffersen"]["transitions"]
    if any(counts["n"+k+"0"]+counts["n"+k+"1"]==0 for k in "01"):
        tests.update(christoffersen=None,conditional_coverage=None,reason="empty transition row")
    joint = [d[name+"_fz"] for _,d in valid if all(d[k+"_fz"] is not None for k in ("gaussian","mixture"))]
    return dict(tests,transitions=counts,consecutive=counts["n11"],expected=.05*len(flags),
                expected_rate=.05,observed=sum(flags),rate=sum(flags)/len(flags),
                low_power=min(sum(flags),.05*len(flags))<10,
                fz_mean=np.mean(joint) if joint else None,fz_unavailable=len(rows)-len(joint))
