# Milestone 4 Phase 2 · Historical data preparation

Verified base `e3ee6906c18689657ff6543ee8b4b4df370fd76f` integrated the Phase 1 research protocol on GitHub main. Phase 2 was developed on `milestone-4-phase-2`. The Phase 1 baseline was 254 backend tests and five frontend tests.

The phase produces a frozen daily ETF snapshot for the primary 11-ETF fixed universe, an extended eligible universe of up to 16 ETFs, and a separate validation outcome interface. The snapshot uses the pinned Yahoo adjusted-close cache. An independent Yahoo acquisition returned all 16 assets with daily bars and corporate-action fields. The existing application, test suite and numerical engines retain their current interfaces.

- [Data inventory and individual ETF coverage](RESEARCH_DATA_INVENTORY.md)
- [Chronological coverage and partition counts](CHRONOLOGICAL_SPLIT.md)
- [Quality and missing-data rules](DATA_QUALITY_REPORT.md)
- [Provider provenance and limitations](DATA_PROVENANCE.md)
- [Local preparation and versioning](DATASET_VERSIONING.md)
- [Frozen machine-readable manifest](../research/manifests/m4-phase2-xnys.json)
- [Locked-test handling](LOCKED_TEST_POLICY.md)

The local snapshot covers 4,929 sessions from 2007-04-11 to 2026-11-10. There are 78,864 observed price cells and 78,848 structurally usable adjacent returns across all ETFs. The quarantine was structurally inspected and physically separated. No registered strategy evaluation, model selection, or final-test scoring ran during Phase 2.

## Verification

| Check | Result |
| --- | --- |
| Full backend suite | 268 passed, 0 failed, 0 skipped in 6.02 s, 1,007 dependency and compatibility warnings |
| Dedicated research data tests | 14 passed, 0 failed, 0 skipped |
| Independent mathematical fixtures | 7 passed, 17 unrelated tests deselected |
| Frontend unit tests | 5 passed, 0 failed, 0 skipped, one Node module-type warning |
| TypeScript and production build | Passed |
| Chromium integration | Optimizer handoff, numerical API comparison, regime, simulation, stale state, stress, history, dependency panels, export, tablet and keyboard passed |

The cutoff tests mutate observations after the decision and check earlier prices, arithmetic and log returns, eligibility, rolling and covariance inputs, and HMM features. They also check validation boundary enforcement, snapshot identity and integrity, and macro release and vintage gates. Browser regression uses the existing application workflow and its original market cache.

## Final acceptance review

- Matched the frozen manifest to the pinned research plan and local manifest, and independently verified all 16 ETF coverage records against the pinned cache. Rebuilt the snapshot under a temporary root and reproduced its identifier, partition counts and all three Parquet SHA-256 hashes. Verified the pinned cache and independent Yahoo retrieval provenance against local metadata and file hashes.
- Verified the validation cutoff, separate outcome authorization, and quarantine file separation and permissions. Quarantine inspection covered file integrity and structural quote availability. No Milestone 4 strategy was scored, fitted or selected on quarantine data.
- Corrected the eligibility check to require a shared complete history for the eligible panel as well as individual ETF history. The regression uses staggered missing quotes that pass the individual checks but fail joint completeness.
- The final backend run passed all 268 existing tests plus the eligibility regression. The run used the market cache through 2021-12-31 and a deterministic synthetic extension for legacy tests that require later dates. The seven independent mathematical references, five frontend unit tests, strict TypeScript check and production build passed.
- Chromium passed the full dashboard integration against the production build and a real market cache ending 2021-12-31. The historical stress comparisons used the 2008 financial crisis and March 2020, and the switching simulation used a 504-session estimation window.

## Local query timings

On the development Mac, a 252-session read ending 2020-12-31 took 115.21 ms on the first primary request and 8.14 ms median over five warm repeats. The extended universe took 9.33 ms on its first request in the same process and 8.03 ms median over five warm repeats. These are local end-to-end decision reads, including validation, eligibility and feature generation. The first primary request includes library and file initialization. The extended first request shares that initialization and the operating-system cache.

## Research limitations

Revised adjusted closes, incomplete historical vendor publication metadata, ETF selection and survivorship bias, and the prior visibility of the candidate quarantine limit confirmatory inference. No original daily vendor vintages or eligible macro vintages were available. A genuinely unseen confirmatory sample requires a future independently controlled protocol. The research data contract is local and typed. The public application has no new research endpoint or inspection workspace. Phase 3 walk-forward implementation is outside this delivery.
