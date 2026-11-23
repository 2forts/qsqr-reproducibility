# Calibrated-noise dataset and analysis

This module validates and summarizes the saved root-output histograms for TT198, its same-upper-bit exact-LSB control, exact FPRM, and the nominal six-bit non-restoring reimplementation.

The dataset contains 448 cases: 64 inputs for each of the first three models and 32 valid inputs for the prior model, each evaluated with simulator seeds 42 and 2026 and 4096 shots. The common-domain comparison uses 0–31. The three unsigned models additionally have complete 0–63 results.

From the repository root:

```bash
uv run --frozen python m6_noise_analysis/analyze.py --out results/noise-analysis
```

This command uses the standard library, reads `data/resultados_M6.zip`, verifies the cache keys, manifest fingerprint, complete coverage, histograms, metrics, and Wilson intervals, and writes CSV tables. It does not execute a noisy simulation.

For an independent rerun, `noise_profile.json` selects only these four models with the same shot counts, simulator seeds, and backend as the archived dataset:

```bash
uv run --frozen qsqr run --profile m6_noise_analysis/noise_profile.json --stages noise --output results/reproduced-noise
```

`verify_circuits.py` optionally checks the original source hashes, ideal outputs, native resource counts, and selected noiseless native executions against the saved records. It uses the pinned Qiskit environment.

`noise_by_input.csv` pools both seeds into 8192 shots per input. `noise_summary.csv` reports uniform means for the common and full domains separately. Standard deviations across inputs are not compiler-seed variability. Wilson intervals describe sampling uncertainty under the fixed noise model.

For each model, intended-output probability refers to its ideal transfer function; exact-arithmetic probability refers to `isqrt(A)`. Against a deterministic ideal output, TVD equals `1-p_intended`, squared Hellinger fidelity equals `p_intended`, and Hellinger distance equals `sqrt(1-sqrt(p_intended))`.

The model is based on the archived FakeBrisbane calibration, including native gate errors, readout errors, and gate-local thermal relaxation. The compilation seed is fixed at 42. These data are simulations, not device measurements.
