# Milestone 4 Phase 7

**VALIDATION-ONLY · EXPLORATORY OR DEVELOPMENT EVIDENCE · NOT A CONFIRMATORY RESULT**

Base d6dfc8d. Implementation ac2268f, 658d15e and c907b5b. Tests and simulations 85a05c3. [Implementation and reproduction](STATISTICAL_ENGINE_IMPLEMENTATION.md) · [Tables including sensitivities and synthetic diagnostics](STATISTICAL_VALIDATION_RESULTS.md).

Verified all three partition hashes. Training ends 2017-12-29. Only validation from 2018-01-02 through 2021-12-31 was scored. Original monthly inputs matched their pinned hashes. No FRED, strategy changes, new search or quarantine evaluation. Use experiment 88d917cc-7e20-4731-ae5f-00d9b910ca76. Disregard earlier development run 028ad7ea-2629-43e6-9744-56ee07d38ada which wrongly treated sparse E positions as missing. Corrected output reproduced through the API, including every hypothesis and performance record.

H1 and H4 paired 1,007 daily intervals, H2 and H5 all 48 opportunities. H3 paired 965/1,007 (95.83%) after excluding 42 insufficient-ESS dates. H1 +0.05139 lies below 0.10 and its interval spans both zero and 0.10. H2 is negative. No registered test rejects at .05. Neither equivalence nor superiority follows. R3 paid 0.005140 versus 0.002895 for E per initial unit and used two E fallbacks. Gross and net return gaps were 1.1441 and 0.9044 percentage points.

Gaussian and mixture exceptions were 67 and 63 versus 48.25 expected, including 15 and 13 consecutive pairs. Kupiec p-values were .00873 and .03706, independence .0000202 and .0001048, conditional coverage .00000363 and .0000614. Both show excess and clustered breaches. Mean joint FZ0 was −4.81032 and −4.94639 with 42 unavailable dates each. These are supplementary diagnostics.

Wall time 19.10 s including 0.085 s metrics, 0.005 s alignment, 0.013 s covariance, 13.71 s daily tails, 1.897 s H1 with sensitivities, 0.038 s H2, 0.704 s H3, 1.953 s H4 and 0.037 s H5. Separate primary bootstrap 0.693 s. JSON write 0.101 s, 4,517,280 bytes, process peak RSS 508.64 MiB. Synthetic run 4.05 s. Null rejections 2/100 with Wilson interval 0.55–7.00%. These short simulations cannot establish exact test size.

Baseline 360 passed in 26.34 s. Final 383 passed in 25.17 s including 23 new cases and seven existing references. Both had 2,132 warnings including dependency deprecations and CPU detection. Five frontend tests passed with one Node module warning. Neither suite had skips or failures. Strict TypeScript, production build, Chromium, queued cancellation and JSON reconstruction passed. Legacy tests used isolated fixtures with synthetic post-2021 observations and the browser used pre-2022 history.

Vendor vintages are unavailable. Retrospective adjustment, universe selection, dependence changes and validation reuse limit interpretation. The quarantine overlaps earlier application usage. Stronger confirmation requires independent unseen or prospective data.
