# Running and resuming validation

From backend in the existing local checkout, with the pinned snapshot, all Phase 6 monthly artifacts and corrected Phase 7 experiment available, run

```sh
.venv/bin/python -m app.research.robust_paths
.venv/bin/python -m app.research.robustness
```

Resume with the same commands. The first verifies training and validation hashes and the exact corrected Phase 7 file, reads pinned baseline paths, and constructs missing alternatives. The second resumes automatically, scores forecasts, reconstructs daily support, runs paired uncertainty calculations and writes new artifacts under ignored data/research/results/phase8. A digest-keyed checkpoint index is published by atomic rename after path serialization. Only completed paths with matching source, plan, snapshot, strategy, configuration, version metadata, payload digest, terminal date and five scenarios are reused. A corrupt index or payload is a verification failure. Preserve it for diagnosis. A partial path is not a completed matrix. The statistical and daily diagnostic passes restart after interruption.

GET /api/robustness lists arms and configurations. POST /api/robustness/validate or /api/robustness/jobs accepts {} and rejects search overrides. GET /api/robustness/jobs/{id} for stage, DELETE to cancel, GET /api/robustness/jobs/{id}/result for the typed aggregate. One worker and two queued requests, 480-second deadline, 16 MB result cap and 900-second retention. Cancellation checks occur at path boundaries, daily diagnostics and bootstrap batches. Numerical fits are not forcibly interrupted. Completed component checkpoints may survive cancellation. Cancelled jobs do not publish a final result.

Review the manifest, score calendars, fallback history and full matrix before proposing any freeze. Local identifiers are not a substitute for independent review. Adjusted closes may be revised and the universe may carry selection bias. The previously visible quarantine cannot supply independent confirmation.
