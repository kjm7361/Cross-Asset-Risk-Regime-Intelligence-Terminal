"""Vectorized joint daily return draws."""
import numpy as np


def covariance_factor(covariance, *, symmetric=False):
    eigenvalues, vectors = np.linalg.eigh(covariance)
    scale = max(float(np.linalg.norm(covariance, ord=np.inf)), np.finfo(float).tiny)
    tolerance = 64 * len(covariance) * np.finfo(float).eps * scale
    if eigenvalues[0] < -tolerance:
        raise ValueError("simulation covariance is not positive semidefinite")
    factor = vectors * np.sqrt(eigenvalues.clip(min=0))
    return factor @ vectors.T if symmetric else factor


def gaussian(rng, size, horizon, mean, factor):
    innovations = rng.standard_normal((size, horizon, len(mean)))
    return innovations @ factor.T + mean


def student_t(rng, radial, size, horizon, mean, factor, degrees):
    if degrees <= 2:
        raise ValueError("covariance-matched Student-t requires degrees of freedom above two")
    centered = gaussian(rng, size, horizon, np.zeros_like(mean), factor)
    scale = np.sqrt((degrees - 2) / radial.chisquare(degrees, (size, horizon)))
    return mean + centered * scale[..., None]


def eligible_block_starts(returns, length):
    valid = np.isfinite(returns).all(axis=1).astype(int)
    if length > len(valid):
        return np.empty(0, dtype=np.int64)
    totals = np.r_[0, np.cumsum(valid)]
    return np.flatnonzero(totals[length:] - totals[:-length] == length)


def historical_bootstrap(rng, size, horizon, historical, length, starts):
    blocks = (horizon + length - 1) // length
    chosen = starts[rng.integers(len(starts), size=(size, blocks))]
    offsets = chosen[..., None] + np.arange(length)
    indices = offsets.reshape(size, -1)[:, :horizon]
    return historical[indices]
