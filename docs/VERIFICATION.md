# Verification record

This record describes the archived dataset and checks performed on the supplied source tree. Detailed coverage is in `paper_results/COVERAGE.json`.

- The 52 core tests pass with Python 3.12 and the pinned package versions.
- The five coherent mean-encoding tests pass separately; the core pytest configuration does not discover that module's unittest suite automatically.
- The main-run source hashes match all 41 delivered scientific source/configuration/backend/lock files.
- All 40,800 expected routing cases are present. All 408 summaries have 100 seeds. Means, sample standard deviations, minima, maxima, and medians for four metrics agree with the cached records: 8160 statistic checks.
- The archived calibrated-noise dataset contains 448 valid cases at 4096 shots each. TT198 and both exact Boolean references cover 64 inputs with two simulator seeds; the nominal six-bit prior architecture covers its 32 valid inputs with both seeds.
- The wider 1152-case exploratory noise profile is not complete. The remaining 704 cases are not required for, or represented as part of, the reported four-model noise comparison.
- The independent prior-circuit audit verifies the exact and approximate block maps, all 32 nominal six-bit prior-model inputs, and all 64 TT198 inputs.
- The coherent application includes all 3072 initialized basis-state checks, phase-sensitive checks, and QPY round trips as recorded in its validation files.
- The measurement-assisted 38-T module supplies the complete reference routing dataset and coherent-channel verification certificates. Its branch-dependent counts are evaluated separately from the unitary core runner.
- No physical-hardware execution is included in the reported dataset.

The pinned Aer release emits a deprecation warning for `NoiseModel.from_dict` during the noise-remapping test. This does not cause a test failure in the recorded environment.

The original `results/repro-check` directory belongs to an older source revision. Its manifest is retained as historical provenance; it is not the reference dataset for the current comparisons.
