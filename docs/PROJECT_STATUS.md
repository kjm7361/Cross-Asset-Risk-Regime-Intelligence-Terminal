# Project status

Milestone 4 Phases 1–8 implemented locally on milestone-4-phase-8. Verified source 3ff8e7d from 3b07ac1. [Report](MILESTONE_4_PHASE_8_REPORT.md) · [Resume instructions](ROBUSTNESS_STUDIES.md). All 21 paths and matched diagnostics finished. 406 backend and five frontend tests passed. No pending compute jobs. Cross-schedule ranking and independent review remain open. Keep quarantine sealed. Next after review is Phase 9 research UI.

On restart check git status and log, then read the report. From backend run `.venv/bin/python -m app.research.robust_paths` followed by `.venv/bin/python -m app.research.robustness` only if resuming or reproducing. Verified artifacts are data/research/results/phase8/21790a3a-dfcf-463e-a752-873985fb4ffd.json and its -review.json sibling. Preserve original local inputs.

## Historical checkpoint · 2026-12-21

Milestones 1–3 and Milestone 4 Phases 1–7 complete locally on milestone-4-phase-6. Phase 5 base 784b1cb, proportional accounting f4b96ff, API and driver 214d9ae, tested revision fcff474. No push or merge. [Phase 6 report](MILESTONE_4_PHASE_6_REPORT.md) · [Verification](TRANSACTION_COST_VALIDATION.md) · [Ledger](EXECUTION_ACCOUNTING.md).

Frozen ds_9f1fbdd3cb0e manifest and all partition hashes matched. All 13 monthly zero-cost references reproduced. 125 validation cases, 1,007 paired daily outcomes and two executable monthly R3 fallbacks. 360 backend and five frontend tests passed, including seven independent mathematical references in the backend suite. Strict TypeScript, production build and Chromium passed. Generated artifacts remain ignored. No pending source changes at handoff.

Next after review, begin Phase 7 by testing paired daily mask alignment on scenario balances and gross mark eligibility against docs/STATISTICAL_EVALUATION_PLAN.md. Preserve the 10 bps R3 versus E net Sharpe contrast, distinguish opening funding from daily intervals, and keep quarantine sealed. No inference or candidate selection has been performed.

## Historical Phase 5 handoff


Milestones 1–3 and Milestone 4 Phases 1–5 are complete. Local branch `milestone-4-phase-5` builds on Phase 4 commit `9cb538b`, which includes GitHub main `02ceb2d`. Phase 4 and Phase 5 remain local. Verified source `1344e10956149583344beb32ff9b8a25b52506ca` passed 340 backend tests, seven independent references, five frontend tests, strict TypeScript, production build and browser regression. The [Phase 5 report](MILESTONE_4_PHASE_5_REPORT.md) records 100% matched daily coverage and two executed R3 fallbacks among 48 fills. The terminal signal also fell back. Gross observations are provisional. Phase 6 transaction costs and execution are next.

## Recovery record · 2026-12-20

## Repository

| Ref | Verified commit |
| --- | --- |
| Checked-out `milestone-4-phase-2` | `3bc7f07e655927919e9e0d5a48922b2ea1e8e4f3` |
| GitHub `main`, PR #3 merge | `3f5facea24a566a43d673440f020b83e21828c4f` |
| GitHub `milestone-4-phase-2`, PR #3 head | `e4b4fb10db38917df63cd786bf0d014ae61d53ff` |
| Local `main` | `f6da1eb62c570c14827b8646be94f8756388a07d` |

The fetch and live ref comparison confirmed the merge and PR head. The checked-out branch and GitHub main each have one unique commit after their shared Phase 2 implementation. The local-only acceptance commit adds joint-history eligibility, its test, documentation and browser harness refinements. Local main is four commits behind GitHub main. The worktree was clean at entry. There are no stashes. Git lists a prunable detached Phase 9 worktree under `/private/tmp/axiom-phase9-baseline`. All branch tips and existing work were preserved.

## Recovery verification

| Check | Result |
| --- | --- |
| Complete backend suite | 269 passed, 0 failed, 0 skipped, 980 warnings, 5.71 s |
| Research protocol and dataset subset | 47 passed, 0 failed, 0 skipped, included in the full suite |
| Independent mathematical references | 7 passed, 0 failed, 17 unrelated tests deselected |
| Frontend unit suite | 5 passed, 0 failed, 0 skipped, one Node module-type warning |
| Strict TypeScript | Passed with `--noEmit --strict --incremental false` |
| Production build | Passed with Next.js 15.5.29 and the checked-out revision embedded |
| Chromium and Docker runtime | Outside the recovery rerun. The Phase 2 report records prior Chromium acceptance. |

The full backend run used an isolated temporary cache with real marks through 2021-12-31 and a deterministic synthetic ETF extension for legacy tests requiring later dates. No quarantined strategy performance was fitted or evaluated. The test warnings include numerical-library deprecations, TestClient compatibility and sandbox CPU detection. No regression or missing dependency blocked the required checks. The live frozen reader returned a 252-session decision window for all 11 primary ETFs through validation end and rejected the first quarantine date. The test suite covers post-cutoff mutations, validation outcome gating and quarantine reader isolation.

## Frozen dataset

- Snapshot `b2cf62c27d1e5e43f72c7999151b5033409a60506c75ac4668e4b9d9d1a00d2f`, source `ds_9f1fbdd3cb0e`, split `daily-2007-2017-2021-2026-v1`.
- Source logical SHA-256 `9f1fbdd3cb0ed53e091280f674775702255ca7c89debe5b117867c1001ab9b3f`. Canonical plan SHA-256 `e82b07ecdc6fc5b0b36a31d1e6563e7810fd50a299a837f7153debdabccf61ae`.
- Local manifest matched the tracked manifest byte-for-byte. All three partition byte hashes and Parquet footer row counts matched. The pinned processed cache and independent raw acquisition byte hashes matched the provenance record. Snapshot files are local and ignored by Git.
- Training has 2,702 sessions from 2007-04-11 to 2017-12-29. Validation has 1,008 sessions from 2018-01-02 to 2021-12-31. Quarantine has 1,219 sessions from 2022-01-03 to 2026-11-10. The manifest records 4,929 sessions, 78,864 observed marks and 78,848 structurally usable adjacent returns for 16 extended and 11 primary ETFs. Quarantine verification used hashes and footer metadata only.

## Outstanding work and limitations

The current runner supports local validation with zero-cost gross accounting. Proportional cost application, paired inference, ablations, the research UI and controlled evaluation remain open.

The historical dataset has revised adjusted closes, incomplete publication metadata, no original point-in-time vintages and an ETF universe subject to selection and survivorship bias. Primary models exclude FRED. Quarantine overlaps earlier application use and needs a genuinely unseen independent or prospective counterpart for confirmation. Phase 6–8 execution and inference experiments, Phase 9 research workspace, and Phase 10 confirmation are pending. See the [checklist](DEVELOPMENT_CHECKLIST.md).
