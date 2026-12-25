# Milestone 4 Phase 8 · robustness and selection

**VALIDATION-ONLY · EXPLORATORY MODEL DEVELOPMENT · SUBJECT TO MODEL-SELECTION BIAS · NOT CONFIRMATORY EVIDENCE**

Branch milestone-4-phase-8, base 3b07ac1. Registry 1c8d69f, checkpoint runner edc43ef, diagnostics 5c0564d, API and tests b03cdaa, verified source 3ff8e7d.

[Methods](ABLATION_METHODOLOGY.md) · [All configurations and matched results](ROBUSTNESS_VALIDATION_RESULTS.md) · [Selection rules](MODEL_SELECTION_IMPLEMENTATION.md) · [Stability](MODEL_STABILITY_ANALYSIS.md) · [Tail support](STATE_SUPPORT_DIAGNOSTICS.md) · [Resume commands](ROBUSTNESS_STUDIES.md)

Verified 13 Phase 6 paths and configuration digests, the original plan and all three partition byte hashes. The corrected Phase 7 input 88d917cc-7e20-4731-ae5f-00d9b910ca76 retained all five effects, including H1 +0.051393 with p=.1934. No evaluation used quarantine, FRED, revised strategy families or new search objectives.

21 configurations completed, zero failed runs. Four exploratory arms, eight rejected variants and nine within-schedule eligible paths. E fallback fills remain visible. The four- and five-state paths each had one nonconverged fit. All 21 paths retained 1,007 eligible daily intervals. The 0.55 confidence variant limited the monthly intersection to 46/48 (95.83%). Monthly proposal 7 uses a 504-session covariance window with mean normalized loss 0.068200, zero fallbacks and 0.0592 excess turnover per fill. The only quarterly candidate had 16/16, loss 0.087484. Neither schedule had another candidate in the 1% tie band. No cross-schedule winner or independent review. No confirmatory inference or selection adjustment.

The final artifact pair in data/research/results/phase8 uses ID 21790a3a-dfcf-463e-a752-873985fb4ffd. The -review.json SHA-256 is f491b989d50e7359df46ba35aac17ae14a51dc412d11a9ead526bb0fd4259cba. Use this pair instead of the earlier pre-boundary-fix development output. A test caught ordinary summation excluding an exact 1% tie. Compensated summation passed that unchanged test. The final cold run reproduced all candidate NAV metrics, turnover, fallback, loss dates and exclusions from the first run. The final report round-tripped through its schema and matched the separate review manifest.

Cold path generation took 103.92 s. HMM cache 458 hits and 441 misses after removing irrelevant downstream settings from the fit key. Candidate fit lifecycle time 60.99 s, conditional moments 0.398 s, mixture 0.168 s, optimization 1.923 s, accounting 0.480 s across newly measured alternatives. Checkpoint evaluation took 46.80 s including 0.50 ms registry, 0.376 s scoring and stability, 29.86 s inference and 14.92 s support. Evaluation peak RSS 484.17 MiB. These process measurements do not establish speedup. Barrier-controlled cancellation completed about 1.16 ms after request, excluding any wait for a running numerical operation.

383 prior backend cases plus 23 new cases passed (406 total, 33.77 s, 2,008 warnings, zero failures or skips). Focused selection and reference run passed 30 cases. Five frontend tests, strict TypeScript, isolated Next build and Chromium passed. Existing dependency deprecations, CPU detection and Node module warning remain. Legacy checks used isolated fixture data and Chromium used pre-2022 history. No generated result or vendor dataset belongs in Git.

Next after review is Phase 9. Display schedule-specific selection, unresolved review state, coverage, rejection reasons and matched uncertainty before offering any evaluation controls.

An independent API submission from the verified checkpoints reproduced the full matched matrix, schedule decisions, stability and daily support records exactly.
