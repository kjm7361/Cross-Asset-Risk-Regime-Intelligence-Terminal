"""Bounded, process-local single-flight cache."""
from collections import OrderedDict
from concurrent.futures import Future
from threading import Lock
from time import monotonic


class Cache:
    def __init__(self, max_bytes, ttl=300, max_entries=256):
        self.max_bytes = max_bytes
        self.ttl = ttl
        self.max_entries = max_entries
        self.entries = OrderedDict()
        self.inflight = {}
        self.lock = Lock()
        self.generation = 0
        self.bytes = self.hits = self.misses = self.shared = 0

    def _drop(self, key):
        _, size, _ = self.entries.pop(key)
        self.bytes -= size

    def get(self, key, calculate, sizeof):
        with self.lock:
            entry = self.entries.get(key)
            if entry and entry[2] > monotonic():
                self.entries.move_to_end(key)
                self.hits += 1
                return entry[0], "hit"
            if entry:
                self._drop(key)
            generation = self.generation
            flight = (generation,key)
            future = self.inflight.get(flight)
            leader = future is None
            if leader:
                future = self.inflight[flight] = Future()
                self.misses += 1
            else:
                self.shared += 1
        if not leader:
            return future.result(), "shared"

        try:
            value = calculate()
            size = sizeof(value)
            with self.lock:
                if generation == self.generation and 0 <= size <= self.max_bytes:
                    while self.entries and (self.bytes+size > self.max_bytes or len(self.entries) >= self.max_entries):
                        self._drop(next(iter(self.entries)))
                    if self.max_bytes:
                        self.entries[key] = (value, size, monotonic()+self.ttl)
                        self.bytes += size
            future.set_result(value)
            return value, "miss"
        except BaseException as error:
            future.set_exception(error)
            raise
        finally:
            with self.lock:
                self.inflight.pop(flight, None)

    def clear(self):
        with self.lock:
            self.entries.clear()
            self.generation += 1
            self.bytes = 0

    def metrics(self):
        with self.lock:
            return dict(hits=self.hits,misses=self.misses,shared=self.shared,entries=len(self.entries),
                        bytes=self.bytes, max_bytes=self.max_bytes)
