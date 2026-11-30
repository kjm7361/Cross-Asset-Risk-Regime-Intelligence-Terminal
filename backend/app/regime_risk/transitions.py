import numpy as np


def transition_matrix(values):
    matrix = np.asarray(values, dtype=float)
    if (matrix.ndim != 2 or not len(matrix) or matrix.shape[0] != matrix.shape[1]
            or not np.isfinite(matrix).all() or np.any(matrix < 0)
            or not np.allclose(matrix.sum(axis=1), 1, atol=1e-9, rtol=0)):
        raise ValueError("HMM transition matrix is not a finite row-stochastic matrix")
    return matrix / matrix.sum(axis=1, keepdims=True)


def forecasts(probabilities, matrix, horizon, target):
    p = np.asarray(probabilities)
    survival = p.copy()
    no_entry = p.copy()
    entry_mask = matrix.copy()
    entry_mask[:, target] = 0.
    entry_mask[target, target] = matrix[target, target]
    rows = []
    for day in range(1, horizon+1):
        p = p @ matrix
        survival = survival @ matrix
        survival[target] = 0.
        no_entry = no_entry @ entry_mask
        persistence = float(matrix[target, target]**day)
        rows.append({"horizon": day, "probabilities": p.tolist(),
                     "first_passage": float(np.clip(1-survival.sum(), 0, 1)),
                     "entry_probability": float(np.clip(1-no_entry.sum(), 0, 1)),
                     "remain_given_state": persistence,
                     "continuous_from_current": float(probabilities[target]*persistence)})
    return rows


def expected_counts(filtered, emissions, matrix):
    """Forward pair probabilities conditioned on observations through each transition."""
    centered = emissions[1:] - emissions[1:].max(axis=1, keepdims=True)
    joint = filtered[:-1, :, None]*matrix[None] * np.exp(centered[:, None, :])
    mass = joint.sum(axis=(1,2), keepdims=True)
    return np.divide(joint, mass, out=np.zeros_like(joint), where=mass > 0)


def transition_estimate(counts):
    totals = counts.sum(axis=1)
    return [[float(value/total) if total >= 1 else None for value in row] for row,total in zip(counts,totals)]


def bridge_occupancy(matrix, horizon, start, target):
    """Mean state occupancy conditioned on a fixed start and endpoint."""
    powers = [np.eye(len(matrix))]
    for _ in range(horizon):
        powers.append(powers[-1]@matrix)
    endpoint = powers[-1][start,target]
    if endpoint == 0:
        raise ValueError("the terminal stress state is unreachable from calm at the requested horizon")
    distributions = [powers[t][start]*powers[horizon-t][:,target]/endpoint for t in range(1,horizon+1)]
    occupation = np.mean(distributions,axis=0)
    return occupation/occupation.sum(), float(endpoint)
