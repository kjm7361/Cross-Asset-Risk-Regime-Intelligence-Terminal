# Research dataset versioning

The frozen manifest binds the Phase 1 source digest, canonical plan digest, transformation version, exchange calendar version, asset metadata and split. SHA-256 of the canonical preparation identity determines the snapshot directory. The source digest covers indexed observations and schema. Partition hashes additionally bind the Parquet bytes and are checked when read. Retrieval and preparation timestamps are provenance, independent of the logical content identifier. The manifest Git revision records the verified base checked out when preparation ran.

The source cache remains in `data/processed`. Provider acquisition creates an independent raw artifact under `data/research/raw`. Local snapshot preparation validates source data, aligns it to expected sessions, and atomically installs Parquet partitions and a manifest under `data/research/snapshots/<snapshot_id>`. Any existing destination stops preparation. Approved training and validation returns are calculated from selected data on access. Only snapshot metadata is tracked by Git.

From `backend/` with the pinned source installed:

```sh
uv sync --extra research
uv run --extra research python -m app.research.prepare_snapshot \
  --plan ../research/configs/m4-phase1-design-v1.json \
  --root ../data/research/snapshots --git-revision "$(git rev-parse HEAD)"
```

Use an unused output root to reproduce snapshot identity independently. A refreshed Yahoo retrieval may revise even earlier marks. Using a different source digest requires a new protocol revision. File encoding versions may change partition byte digests independently of source values.

Reads project requested symbols and apply a Parquet date predicate. Return matrices reuse the existing bounded frame cache keyed by snapshot identifier, cutoff, asset order and return type. The permitted artifact's file identity is checked before cached results can be used. The case of a different cutoff or snapshot uses a separate cache entry.
