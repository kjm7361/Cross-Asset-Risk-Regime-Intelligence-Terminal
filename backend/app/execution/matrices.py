"""Reusable content keys for priced and return matrices."""
from hashlib import sha256
import json

import numpy as np
import pandas as pd

from .cache import Cache

MATRIX_CACHE = Cache(16_000_000, ttl=300, max_entries=128)


def matrix_key(frame):
    # Canonicalizes the buffer layout, preserving column order and missing values.
    values = np.ascontiguousarray(frame.to_numpy(dtype=float))
    index = pd.util.hash_pandas_object(frame.index,index=False).to_numpy()
    digest = sha256(values.view(np.uint8))
    digest.update(index.view(np.uint8))
    return tuple(frame.columns), values.shape, digest.digest()


def get_frame(key, calculate):
    value, _ = MATRIX_CACHE.get(key,calculate,lambda frame:int(frame.memory_usage(index=True,deep=True).sum()))
    return value.copy(deep=True)


def get_json(key, calculate):
    value, _ = MATRIX_CACHE.get(key,lambda:json.dumps(calculate(),allow_nan=False),lambda data:len(data.encode()))
    return json.loads(value)
