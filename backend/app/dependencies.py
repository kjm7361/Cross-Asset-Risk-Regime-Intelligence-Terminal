from __future__ import annotations
import numpy as np
import pandas as pd
from sklearn.covariance import LedoitWolf
from sklearn.decomposition import PCA
from .data_engine import returns, UNIVERSE
from .execution.matrices import get_frame, get_json, matrix_key

def covariance_matrix(r: pd.DataFrame, method: str="sample", span: int=60) -> pd.DataFrame:
    x = r.dropna()
    return get_frame(("covariance-v1",method,span,matrix_key(x)),lambda: complete_covariance(x,method,span))


def complete_covariance(x, method, span):
    if len(x)<2: raise ValueError("insufficient complete observations")
    if method=="sample": cov=x.cov()
    elif method=="ewma":
        weights=np.exp(np.linspace(-1,0,len(x))*len(x)/max(span,1)); weights/=weights.sum()
        centered=x-x.mul(weights,axis=0).sum()
        cov=pd.DataFrame((centered.to_numpy()*weights[:,None]).T@centered.to_numpy(),index=x.columns,columns=x.columns)
    elif method=="ledoit_wolf": cov=pd.DataFrame(LedoitWolf().fit(x).covariance_,index=x.columns,columns=x.columns)
    else: raise ValueError("method must be sample, ewma, or ledoit_wolf")
    return (cov+cov.T)/2

def rolling_covariance(r: pd.DataFrame, asset_a: str, asset_b: str, window: int=60) -> pd.Series:
    if asset_a not in r or asset_b not in r: raise ValueError("requested assets are unavailable")
    return r[asset_a].rolling(window,min_periods=window).cov(r[asset_b]).dropna()

def pca_analysis(r: pd.DataFrame) -> dict:
    x = r.dropna()
    return get_json(("pca-v1",matrix_key(x)),lambda: complete_pca(x))


def complete_pca(x):
    if len(x)<2: raise ValueError("insufficient complete observations")
    standardized=(x-x.mean())/x.std(ddof=1).replace(0,np.nan)
    standardized=standardized.dropna(axis=1)
    if standardized.empty:
        raise ValueError("PCA requires at least one variable asset")
    model=PCA(svd_solver="full").fit(standardized)
    return {"assets":standardized.columns.tolist(),"explained_variance_ratio":model.explained_variance_ratio_.tolist(),
            "eigenvalues":model.explained_variance_.tolist(),"loadings":model.components_.tolist(),
            "observations":len(standardized)}

def correlation_network(prices: pd.DataFrame, window: int=60, threshold: float=.4, method: str="pearson") -> dict:
    r=returns(prices).tail(window).dropna(axis=1,thresh=max(3,window//2))
    corr=get_frame(("correlation-v1",method,window,matrix_key(r)),
                   lambda:r.corr(method=method,min_periods=max(3,window//2)).clip(-1, 1))
    from .analytics import periods_per_year
    annualization = periods_per_year(r.index)
    nodes=[]
    for ticker in corr:
        rv=r[ticker].dropna()
        nodes.append({"id":ticker,"name":ticker,"asset_class":UNIVERSE.get(ticker,(ticker,"Other"))[1],
                      "volatility":float(rv.std(ddof=1)*np.sqrt(annualization)) if len(rv)>1 else 0,
                      "return":float((1+rv).prod()-1) if len(rv) else 0})
    edges=[]
    for i,a in enumerate(corr.columns):
        for b in corr.columns[i+1:]:
            value=float(corr.loc[a,b])
            if np.isfinite(value) and abs(value)>=threshold: edges.append({"source":a,"target":b,"correlation":value,"weight":abs(value)})
    weighted={n["id"]:sum(e["weight"] for e in edges if e["source"]==n["id"] or e["target"]==n["id"]) for n in nodes}
    degree={n["id"]:sum(1 for e in edges if e["source"]==n["id"] or e["target"]==n["id"]) for n in nodes}
    adjacency=np.zeros((len(nodes),len(nodes))); lookup={n["id"]:i for i,n in enumerate(nodes)}
    for e in edges:
        i,j=lookup[e["source"]],lookup[e["target"]]; adjacency[i,j]=adjacency[j,i]=e["weight"]
    if adjacency.any():
        values,vectors=np.linalg.eigh(adjacency); central=np.abs(vectors[:,-1]); central/=central.max() or 1
    else: central=np.zeros(len(nodes))
    from scipy.sparse.csgraph import connected_components
    _,labels=connected_components(adjacency>0,directed=False)
    eigenvector={n["id"]:float(central[i]) for i,n in enumerate(nodes)}; communities={n["id"]:int(labels[i]) for i,n in enumerate(nodes)}
    possible=len(nodes)*(len(nodes)-1)/2
    return {"nodes":nodes,"edges":edges,"statistics":{"density":len(edges)/possible if possible else 0,
            "degree":degree,"weighted_degree":weighted,"eigenvector_centrality":eigenvector,"communities":communities,
            "community_count":len(set(labels.tolist()))},"window":len(r),"threshold":threshold,"method":method,
            "warning":"Correlation edges are statistical associations, not causal exposures or obligations."}

