"""Descriptive diagnostics. No outcome enters model features."""
from collections import defaultdict
import numpy as np

from .forecast_scores import Forward


def probability(p):
    p = np.asarray(p,float)
    if p.ndim!=1 or len(p)<2 or not np.isfinite(p).all() or min(p)<0 or max(p)>1 or abs(sum(p)-1)>1e-10:
        raise ValueError("invalid state probabilities")
    return p


def entropy(p):
    p = probability(p)
    q = p[p>0]
    return float(-q@np.log(q)/np.log(len(p)))


def duration(P):
    a = np.asarray(P,float)
    if a.ndim!=2 or a.shape[0]!=a.shape[1]:
        raise ValueError("expected square transition")
    for row in a:
        probability(row)
    return [1/(1-x) if x<1 else None for x in a.diagonal()]


def ess(w):
    a = np.asarray(w,float)
    if not np.isfinite(a).all() or (a<0).any() or a.sum()<=0:
        raise ValueError("invalid observation weights")
    return a.sum()**2/(a@a)


def covariance(a,prev=None):
    a = np.asarray(a,float)
    if not np.allclose(a,a.T,atol=1e-14,rtol=1e-10):
        raise ValueError("asymmetric covariance")
    eig = np.linalg.eigvalsh(a)
    tol = max(1e-15,abs(eig).max()*1e-10)
    q = eig[eig>tol]
    q = q/q.sum() if len(q) else q
    diff = np.linalg.norm(a-prev) if prev is not None else None
    return dict(minimum=eig[0],maximum=eig[-1],psd_violation=bool(eig[0]<-tol),
                singular=bool(abs(eig).min()<=tol),condition=eig[-1]/eig[0] if eig[0]>tol else None,
                rank=np.exp(-q@np.log(q)) if len(q) and eig[0]>=-tol else None,distance=diff,
                relative=diff/np.linalg.norm(prev) if prev is not None and np.linalg.norm(prev)>0 else None)


def diagnostics(path):
    previous = last = prior_risk = None
    rows = []
    for d in path.decisions[:-1]:
        t = d.target
        row = dict(day=str(d.close.date()),n=d.observations,failure=d.failure)
        rows.append(row)
        if not t:
            continue
        w = np.array(list(t.weights.values()))
        row.update(concentration=w@w,holdings=1/(w@w),cap=bool(max(w)>=path.config.max_weight-1e-8),
                   movement=np.abs(w-last).sum() if last is not None else None,
                   fallback=t.fallback,weights=t.weights)
        last = w
        a = t.conditional
        if d.filtered:
            row.update(entropy=entropy(d.filtered),posterior=list(d.filtered))
        if a:
            row.update(reason=a.reason,solver=a.status,regularized=a.shrinkage!="none",
                       counts=[s.count for s in a.states],ess=[s.ess for s in a.states],
                       occupancy=np.mean(a.probability_history,axis=0).tolist() if a.probability_history else [],
                       transition=[list(t) for t in a.transition],durations=duration(a.transition) if a.transition else [],
                       occupation=list(a.occupation),first=list(a.first),selected=a.selected)
            if a.within:
                if not np.allclose(np.add(a.within,a.between),a.covariance,rtol=1e-10,atol=1e-14):
                    raise ValueError("mixture reconciliation")
                row.update(within=np.trace(a.within),between=np.trace(a.between))
        if t.forecast:
            row.update(covariance(t.forecast,previous))
            previous = np.asarray(t.forecast)
            mat = np.asarray(a.covariance if a and a.covariance and not t.fallback else t.forecast)
            if w@mat@w>0:
                risk = w*(mat@w)/(w@mat@w)
                row.update(risk_change=np.abs(risk-prior_risk).sum() if prior_risk is not None else None)
                prior_risk = risk
    return rows


def support(reader,path,prior,auth,check):
    fits = {f.signal:f for f in path.fits}
    groups = defaultdict(list)
    rows = []
    last = None
    for obs in prior.hypotheses["H3"].rows:
        check()
        day = obs.signal
        if day in fits:
            model = Forward(fits[day])
        data = reader.decision(as_of=day,window=252,**auth)
        pred = model.advance(data,252)
        h = model.history.to_numpy()
        p = h[-1]
        sizes = [ess(x) for x in h.T]
        for i,n in enumerate(sizes):
            if abs(n-obs.diagnostics[f"ess_{i}"])>1e-7:
                raise ValueError("state support differs from corrected evaluation")
        high = bool(data.hmm_features.realized_volatility.iloc[-1]>prior.provenance["threshold"])
        changed = last is not None and last.argmax()!=p.argmax()
        row = dict(signal=str(day),outcome=str(obs.day),cutoff=str(model.fit.end),n=len(h),
                   mass=h.sum(0).tolist(),occupancy=h.mean(0).tolist(),ess=sizes,
                   minimum=path.config.model.minimum_state_ess,filtered=p.tolist(),predicted=pred.tolist(),
                   entropy=entropy(p),change=np.abs(last-p).sum()/2 if last is not None else None,
                   refit=day in fits,transition=bool(changed),high=high,reason=obs.reason,
                   available=obs.reason is None,gaussian=obs.diagnostics.get("gaussian_hit"),
                   mixture=obs.diagnostics.get("mixture_hit"))
        for k in ("high","refit","transition","available"):
            groups[f"{k}={row[k]}"].append(row)
        groups[f"rank={int(p.argmax())}"].append(row)
        rows.append(row)
        last = p
    summary = {}
    for k,g in groups.items():
        valid = [r for r in g if r["available"]]
        counts = {m:sum(r[m] for r in valid) for m in ("gaussian","mixture")}
        summary[k] = dict(n=len(g),missing=len(g)-len(valid),hits=counts,
            rates={m:v/len(valid) if valid else None for m,v in counts.items()},
            low_power=len(valid)*.05<10 or min(counts.values())<10,
            entropy=np.mean([r["entropy"] for r in g]),occupancy=np.mean([min(r["occupancy"]) for r in g]),
            change=np.mean([r["change"] for r in g if r["change"] is not None]))
    return dict(groups=summary,history=rows)
