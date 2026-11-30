import numpy as np

from ..simulation.engine import MAX_ASSET_DRAWS, simulate
from ..simulation.models import covariance_factor
from ..simulation.schemas import SimulationRequest as PhaseFourRequest
from ..stress.dependence import transform
from .statistics import total_covariance
from .transitions import transition_matrix


def markov_paths(rng, initial, matrix, size, horizon):
    uniforms = rng.random((size,horizon))
    cdf = np.cumsum(matrix,axis=1)
    cdf[:,-1] = 1
    start = np.cumsum(initial)
    start[-1] = 1
    states = np.empty((size,horizon),dtype=np.intp)
    states[:,0] = np.sum(uniforms[:,0,None]>=start,axis=1)
    for day in range(1,horizon):
        states[:,day] = np.sum(uniforms[:,day,None]>=cdf[states[:,day-1]],axis=1)
    return states


class SwitchingDraws:
    def __init__(self, initial, matrix, means, factors, request):
        self.initial, self.matrix = initial, matrix
        self.means, self.factors = means, factors
        self.chain = np.random.default_rng(np.random.SeedSequence([request.simulation_seed, 61061]))
        self.student = request.model=="student_t"
        self.degrees = request.degrees_of_freedom
        self.occupancy = np.zeros((request.horizon,len(initial)), dtype=np.int64)
        self.histograms = np.zeros((len(initial),request.horizon+1),dtype=np.int64)
        self.counts = np.zeros_like(matrix,dtype=np.int64)

    def __call__(self, rng, radial, size, horizon):
        labels = markov_paths(self.chain,self.initial,self.matrix,size,horizon)
        z = rng.standard_normal((*labels.shape, self.means.shape[1]))
        draws = np.empty_like(z)
        if self.student:
            scales = np.sqrt((self.degrees-2)/radial.chisquare(self.degrees,labels.shape))
        for state in range(len(self.initial)):
            mask = labels==state
            self.occupancy[:,state] += mask.sum(axis=0)
            self.histograms[state] += np.bincount(mask.sum(axis=1),minlength=horizon+1)
            draws[mask] = z[mask]@self.factors[state].T
            if self.student:
                draws[mask] *= scales[mask,None]
            draws[mask] += self.means[state]
        pairs = len(self.initial)*labels[:,:-1]+labels[:,1:]
        self.counts += np.bincount(pairs.ravel(),minlength=self.counts.size).reshape(self.counts.shape)
        return draws


def switching_simulation(statistics, request):
    model = statistics.model
    if len(model.assets)*request.simulations*request.horizon > MAX_ASSET_DRAWS:
        raise ValueError("simulation exceeds the asset-day draw limit")
    matrix = transition_matrix(request.transition_matrix) if request.transition_matrix is not None else model.matrix
    initial = (np.asarray(request.initial_probabilities) if request.initial_probabilities is not None
               else model.current@matrix if request.initial_type == "predicted" else model.current)
    initial = initial/initial.sum()
    reachable = initial > 0
    future = initial
    for _ in range(request.horizon-1):
        future = future@matrix
        reachable |= future > 0
    mean, factors, available_covariances = [], [], []
    warnings = []
    for state, used in zip(statistics.states, reachable):
        if not used:
            mean.append(np.zeros(len(model.assets)))
            factors.append(np.zeros((len(model.assets), len(model.assets))))
            available_covariances.append(np.zeros_like(factors[-1]))
            continue
        if state.covariance is None:
            raise ValueError(state.warning)
        if request.model == "student_t" and state.ess < max(30, request.minimum_observations):
            raise ValueError(f"{state.label} lacks 30 effective observations for Student-t innovations")
        covariance, details = state.covariance, state.details
        if request.dependence:
            covariance, details = transform(covariance, details, request.dependence)
        warnings.extend(details["warnings"])
        mean.append(state.mean)
        factors.append(covariance_factor(covariance.to_numpy(), symmetric=True))
        available_covariances.append(covariance.to_numpy())
    phase4 = PhaseFourRequest(weights=request.weights, calibration_assets=model.assets, model=request.model,
        strategy=request.strategy, rebalance_interval=request.rebalance_interval, simulations=request.simulations,
        horizon=request.horizon, seed=request.simulation_seed, notional=request.notional, confidence=request.confidence,
        degrees_of_freedom=request.degrees_of_freedom, as_of=request.as_of)
    sampler = SwitchingDraws(initial,matrix,np.stack(mean),factors,request)
    before = statistics.unconditional
    weights = {asset: request.weights.get(asset,0.) for asset in model.assets}
    meta = {"dataset_id": model.dataset_id, "source": model.source, "estimation_start": statistics.frame.index[0],
            "estimation_end": statistics.frame.index[-1], "observations": len(statistics.frame),
            "seed": phase4.seed,"simulations": phase4.simulations,"horizon": phase4.horizon,"notional": phase4.notional,
            "confidence": phase4.confidence,"as_of": request.as_of,"weights": weights,"calibration_assets": model.assets,
            "optimization_method": None,"configured_covariance": "sample","warnings": list(model.warnings)}
    history = statistics.frame.to_numpy()
    baseline = simulate(phase4,(history,before.mean,covariance_factor(before.covariance.to_numpy(), symmetric=True),before.details,meta),
                        request.model)
    initial_mean, _ = total_covariance(np.stack(mean),np.stack(available_covariances),initial)
    conditional = simulate(phase4,(history,initial_mean,None,before.details,meta),request.model,draw_override=sampler)
    conditional["metadata"]["covariance_details"] = None
    conditional["metadata"]["covariance_estimator"] = None
    conditional["metadata"]["assumptions"].extend([
        "HMM transition draws depend on the prior state. The reported daily mean is for the initial distribution.",
        "The unconditional comparator uses the same innovation streams and portfolio."])
    if request.degrees_of_freedom <= 4 and request.model == "student_t":
        warnings.append("Student-t fourth moments do not exist at this degrees of freedom.")
    totals = sampler.counts.sum(axis=1)
    frequencies = [[float(value/total) if total else None for value in row] for row,total in zip(sampler.counts,totals)]
    probability_type = "custom initial probabilities" if request.initial_probabilities is not None else request.initial_type
    return {"metadata": model.metadata(probability_type,weights,warnings),
            "baseline": baseline,"switching": conditional,"states": model.states,
            "initial_probabilities": initial.tolist(),"transition_matrix": matrix.tolist(),
            "occupancy": (sampler.occupancy/request.simulations).tolist(),
            "occupancy_histograms": sampler.histograms.tolist(),"transition_counts": sampler.counts.tolist(),
            "transition_frequencies": frequencies}
