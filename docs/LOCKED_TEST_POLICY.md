# Locked-test policy

| Partition | Inclusive source session dates | Source session count |
| --- | --- | --- |
| Initial training | 2007-04-11 through 2017-12-29 | 2,702 |
| Validation | 2018-01-02 through 2021-12-31 | 1,008 |
| Candidate historical locked interval | 2022-01-03 through 2026-11-10 | 1,219 |

Counts use only the inspected date index. The candidate historical partition overlaps dates previously available in Milestone 3 development and demonstrations. It is quarantined for this protocol, with its previously visible status recorded in the manifest. A fresh confirmatory claim requires an independently held unseen or prospective sample, sealed under a new version before outcomes are consulted. The available endpoint bounds are proposals, not permission to compute final results.

## Guard and authorization

The immutable Pydantic plan requires ordered disjoint windows, observed bounds, supported assets, matching dataset ID and full digest, a selection rule, and configuration provenance expressed as canonical SHA-256. Validation requests must match these fields and place their forecast outcomes wholly inside validation. Earlier training observations may enter fits. Post-decision fit or feature timestamps, same-close execution, and cross-partition outcomes are rejected. Exchange-session verification belongs to Phase 2. **Every final-test request is rejected in Phase 1**. The approval schema is a future audit contract and never grants authorization here.

A future final executor must require explicit authorization from a reviewer independent of model tuning. Store an approval outside the candidate configuration, bind it to the dataset digest, split ID, canonical plan hash, validation-selected artifact hash, Git revision, timestamp and reviewer, and record the decision in an append-only ledger. Register any allowed rerun before releasing new outputs. If parameters, data, split or evaluation change after outcomes are seen, version the protocol with a superseded hash and rationale and select a genuinely new held-out partition. Do not use the old holdout for another confirmatory claim.

This is procedural isolation and configuration validation. The local repository and interactive Milestone 3 APIs do not provide an access-control boundary. Phase 2 must use distinct physical dataset artifacts and an independently controlled evaluator where practical. Future tool calls should see only authorized validation dates and outcomes before sealing. Held-out empirical returns and private agent grading keys are separate resources.

## Research records

The design includes experiment UUID, hypothesis and strategy IDs, dataset/version hash, split, plan hash, Git revision, actual model settings, seed, time, duration, software, metrics, warnings, artifacts, and request/job/approval relationships. The temporary ledger only validates record linkage and rejects duplicate experiment UUIDs within its lifetime. Durable storage, audit approval authentication and execution remain future work. Phase 9 request and job traces supply correlation and timing keys without exposing locked outcomes.

## Phase 2 enforcement

Training and validation Parquet artifacts are physically separate from the quarantined file. The research reader requires a matching snapshot and protocol hash, split ID, stated purpose and explicit cutoff. Decision reads end no later than validation, and the separate validation outcome interface additionally checks the fill and outcome interval. This phase supplies no final evaluator or public research-data route. Protected market series may still exist in the underlying application cache or other data sources. Filesystem separation and input checks are procedural safeguards. Independent custody and authorization remain necessary for a new confirmatory holdout.

The primary research model excludes FRED. An optional filter for future research requires timezone-aware release and vintage timestamps and selects the latest eligible vintage for each reference date. Latest-vintage application caches cannot satisfy that contract.
