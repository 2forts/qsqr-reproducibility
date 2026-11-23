# QSQR reproducibility

Circuits, data, and analysis for **Boolean Design of a Compact 6-Bit Approximate Quantum Integer Square-Root Circuit**.

The main design, **TT198**, approximates `isqrt(A) = floor(sqrt(A))` for unsigned inputs `A = 0,...,63`. It preserves the six input qubits, writes a three-bit root, and restores one auxiliary qubit, using ten qubits in total. Its two upper output bits are exact; its least significant bit is approximate. Under ideal operation and uniformly weighted inputs, it produces 32 exact results, 16 overestimations, and 16 underestimations, with MAE 0.5 and zero signed bias.

The repository compares this fixed-width circuit with exact Boolean controls and independently implemented non-restoring architectures. The published evaluation combines exhaustive arithmetic checks, Boolean candidate enumeration, logical resource accounting, topology-aware compilation, calibrated-noise simulation, and a coherent mean-encoding application.

## Start with the reference results

The compact reference dataset is in [`paper_results/`](paper_results/). CSV files can be inspected without installing Python or running simulations.

| Study | Reference data |
|---|---|
| Arithmetic accuracy and relative error | [`accuracy.csv`](paper_results/accuracy.csv), [`error_profiles.csv`](paper_results/error_profiles.csv) |
| All 256 three-signal LSB rules and Pareto set | [`all_256_candidates.csv`](paper_results/all_256_candidates.csv), [`pareto_front.csv`](paper_results/pareto_front.csv) |
| Logical resources | [`logical_resources.csv`](paper_results/logical_resources.csv) |
| Routing across topologies and optimization levels | [`routing_summary.csv`](paper_results/routing_summary.csv), [`routing_paired_comparisons.csv`](paper_results/routing_paired_comparisons.csv) |
| Individual routing compilations, including layouts | [`routing_raw.csv.gz`](paper_results/routing_raw.csv.gz) |
| Calibrated-noise results | [`noise/noise_summary.csv`](paper_results/noise/noise_summary.csv), [`noise/noise_by_input.csv`](paper_results/noise/noise_by_input.csv) |
| Measurement-assisted 38-T implementation | [`tt198_38t/reference_results/`](tt198_38t/reference_results/) |
| Coherent mean encoding | [`application/`](paper_results/application/) |

[`COVERAGE.json`](paper_results/COVERAGE.json) records the actual dataset coverage. [`manifest.json`](paper_results/manifest.json) records the main run configuration, software versions, source hashes, and threading settings. The compressed routing CSV preserves the original records, including initial and final layouts; it is not a sample of the run.

From the repository root, verify the compact dataset with:

```bash
sha256sum -c paper_results/SHA256SUMS
```

### Dataset coverage

- **Routing:** 40,800 compilations: 34 circuit variants, four topologies, three optimization levels, and 100 seeds. There are 408 circuit/topology/level summaries.
- **Noise:** 448 cases, each with 4096 shots. TT198, the exact-LSB control, and exact FPRM cover all 64 inputs with simulator seeds 42 and 2026. The nominal six-bit prior architecture covers its 32 valid inputs with the same two seeds. Pooling both seeds gives 8192 shots per input.
- **Coherent application:** complete results for TT198, exact FPRM, and the zero-extended nominal eight-bit prior architecture on the common six-bit input domain.

The general `full` profile includes additional exploratory noisy circuits. Their remaining 704 cases are outside the supplied four-circuit noise dataset. The archived status of the wider run therefore does not certify completion of that entire optional sweep. The four models above have complete input/seed coverage.

## Installation and a first check

Use **Python 3.12** and [uv](https://docs.astral.sh/uv/getting-started/installation/). Run commands from the repository root:

```bash
uv sync --python 3.12 --frozen --extra test
```

The direct dependencies are pinned to Qiskit 2.5.2, Qiskit Aer 0.18.2, qiskit-ibm-runtime 0.51.0, NumPy 2.5.4, SciPy 1.18.1, SymPy 1.14.0, and Matplotlib 3.10.8. `uv.lock` also pins transitive dependencies.

Use the recorded threading settings when reproducing compilation results:

```bash
export QISKIT_NUM_PROCS=1
export RAYON_NUM_THREADS=1
export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export MKL_NUM_THREADS=1
```

Run the core tests and a small arithmetic-only workflow:

```bash
uv run --frozen pytest -q
uv run --frozen qsqr run --profile quick --stages accuracy --output results/reader-check
```

The resulting `results/reader-check/accuracy.csv` and `error_profiles.csv` contain exhaustive arithmetic results for the configured models. The `quick` profile is a pipeline check; its small routing and noise samples are not the statistical dataset used for the reported comparisons.

All published simulation and compilation studies run locally using archived backend data. They require no IBM account. The experiment runner does not submit hardware jobs.

## Principal circuit identifiers

| Identifier | Role and evaluation domain |
|---|---|
| `tt198` | Original ten-qubit approximate circuit; unsigned inputs 0–63. |
| `boolean_exact_q0` | Exact control retaining the same upper-bit gate sequence and replacing the final LSB computation; inputs 0–63. |
| `exact_fprm_6` | Independent exact fixed-polarity Reed–Muller synthesis; inputs 0–63. The benchmark reserves ten wires; the native Boolean circuit needs nine. |
| `sajad_approx_6_parallel_7t` | Functional reimplementation with parallel AND workspace and unitary compute/uncompute; valid nominal six-bit inputs 0–31. It returns root and remainder and overwrites the input register. |
| `sajad_approx_6_parallel_7t_preserved` | Input-preserving, root-only adaptation using compute–copy–uncompute; inputs 0–31. Costs include the interface conversion. |
| `sajad_approx_8_parallel_7t` | Nominal eight-bit prior architecture. The mean-encoding application fixes its two highest input bits to zero and evaluates inputs 0–63. TT198 itself remains six-bit. |

Additional models, including MUX9, direct minterm lookup, and wider signal bases, are exploratory controls. They are included in the full data and software but are distinct from the TT198 circuit studied in the main comparisons.

## Reproduce the studies

Use a new output directory for an independent reproduction. Existing output directories contain a fingerprint of their configuration, dependencies, source files, and backend data. Repeating an identical routing or noise command reuses its completed cache entries; incompatible fingerprints are rejected.

### Arithmetic, candidate search, and logical resources

```bash
uv run --frozen qsqr run --profile full --stages accuracy,search,logical --output results/reproduced-core
```

The LSB search enumerates the 256 Boolean functions of `(Q2,Q1,A0)`, evaluated over all 64 radicands. It does not enumerate arbitrary six-input Boolean functions. The uniform MAE, aggregate absolute bias over four specified input distributions, and LSB-stage gate-cost proxy define the Pareto objectives. See [`configs/full.json`](configs/full.json) and [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md) for definitions and counting conventions.

For the independent block-level audit of the prior architecture:

```bash
uv run --frozen python m35_review/reproduce_m35.py --repo-root . --output results/reproduced-prior --profiles paper_results/error_profiles.csv
```

This checks the published block interpretation, an independent integer-register model, all 32 valid prior-model inputs, and all 64 TT198 inputs. Construction choices and the separate four-bit hardware-example discrepancy are recorded in [`m35_review/PROVENANCE.md`](m35_review/PROVENANCE.md).

### Topology-aware routing

Inspect the workload before running it:

```bash
uv run --frozen qsqr plan --profile full
uv run --frozen qsqr run --profile full --stages routing --output results/reproduced-core
```

The full routing study uses optimization levels 1–3 and seeds 0–99 on the Brisbane and Torino coupling graphs, a 36-node bidirectional line, and a bidirectional 6×6 grid. This is a substantial compilation workload; the complete records are already supplied in `paper_results/`.

Topology comparisons use a common `rz,sx,x,cx` basis. Algorithmic SWAPs are decomposed before routing. Routing SWAPs remain explicit during placement/routing, and that same routed program is subsequently unrolled without a second routing pass. The final CNOT count must equal the pre-unrolling CNOT count plus three times the routing SWAP count.

### Calibrated-noise analysis

Regenerate the summary and per-input tables from the bundled counts, without simulating again:

```bash
uv run --frozen python m6_noise_analysis/analyze.py --out results/noise-analysis
```

The raw count archive is in [`m6_noise_analysis/data/`](m6_noise_analysis/data/). For an expensive independent rerun, the dedicated profile selects exactly the four published models:

```bash
uv run --frozen qsqr plan --profile m6_noise_analysis/noise_profile.json
uv run --frozen qsqr run --profile m6_noise_analysis/noise_profile.json --stages noise --output results/reproduced-noise
```

This schedules 448 cases, not the 1152-case exploratory noise sweep. Noisy statevector trajectories can require many CPU hours. Completed cases are cached individually.

To analyze a fresh run with the same validator:

```bash
uv run --frozen python -m zipfile -c results/reproduced-noise/noise_cases.zip results/reproduced-noise/cache/noise results/reproduced-noise/manifest.json
uv run --frozen python m6_noise_analysis/analyze.py --input results/reproduced-noise/noise_cases.zip --out results/reproduced-noise-analysis
```

The model uses the historical FakeBrisbane calibration bundled with Runtime 0.51.0, dated 26 February 2025. Circuits are compiled to native `rz,sx,x,ecr` operations at optimization level 1 with transpiler seed 42. Input-preparation X gates, gate errors, readout errors, and gate-local thermal relaxation are included. Additional idle-time and crosstalk models are not added.

Simulator seeds 42 and 2026 sample the same fixed compiled circuit for each model. They are distinct from the 100 transpiler seeds in the routing study.

### Measurement-assisted 38-T circuit

The executable ten-qubit implementation and branch-aware accounting are in [`tt198_38t/`](tt198_38t/). It uses six four-T temporary AND computations, four measurement-assisted erasures, and two ordinary seven-T Toffoli gates. The logical worst correction branch has 49 CNOT gates; the total T-count is 38 and the dependency-based T-depth is 23.

```bash
uv run --frozen python tt198_38t/analyze_38t.py --repo-root . --output results/reproduced-38t --source-image tt198_38t/source_figure.png --seeds 100 --jobs 2
```

The validation checks the complete logical channel on the initialized input subspace, including all measurement branches and QPY round trips. Routing statistics take the maximum over classical branches for each transpiler seed, then report the mean and sample standard deviation across seeds. The supplied reference data contain the full 100-seed study.

### Coherent mean encoding

```bash
uv run --frozen python m7_mean_estimation/run_m7_mean.py --output results/reproduced-mean
uv run --frozen python -m unittest discover -s m7_mean_estimation/tests -v
```

The application prepares uniform six-bit inputs, computes the root, encodes it in a flag, and uncomputes the arithmetic workspace. The flag probability is `E[g(A)]/8`. The exact mean is `77/16 = 4.8125`; TT198 preserves it under this distribution.

The experiment validates the compute–flag–uncompute block and zero, one, and two coherent amplification iterations. Reported qubit, CNOT, and depth counts cover one preparation block, not a complete finite-precision amplitude-estimation algorithm. Sampling RMSE values are analytical predictions for ideal finite-shot readout. This application study is separate from the noisy basis-input experiment.

### Figures, circuit exports, and LaTeX summaries

```bash
uv run --frozen python minor_error_metrics/make_figure.py
uv run --frozen qsqr run --profile full --stages export --output results/reproduced-core
uv run --frozen python scripts/make_tables.py results/reproduced-core
```

The first command regenerates the ideal arithmetic-error PDF/PNG from the saved 64-input truth table. The export stage writes executable circuit descriptions. `make_tables.py` produces generic LaTeX summaries of available CSV files; it is not a manuscript build system. The source-attributed literature overview is supplied separately in [`related_work_overview/`](related_work_overview/).

## Interpretation and conventions

- **Input domain:** TT198 and the exact Boolean controls cover 0–63. The nominal six-bit prior architecture assumes a zero sign bit and covers 0–31. Matched comparisons use the intersection. The eight-bit prior instance is zero-extended where explicitly stated.
- **Arithmetic metrics:** MED equals MAE. NMED uses the common three-bit full scale, `MAX=7`. Absolute relative error divides by `isqrt(A)` and excludes `A=0`; the absolute error at zero is reported separately.
- **Noise metrics:** intended-output probability measures agreement with each circuit's ideal transfer function. Exact-arithmetic probability measures agreement with `isqrt(A)`. For an ideal deterministic output, TVD is `1-p_intended` and squared Hellinger fidelity is `p_intended`. The ideal unit-error bound does not bound hardware-noise errors.
- **Resource regimes:** T-count includes T and T-dagger under the stated Clifford+T decomposition. T-depth is a logical dependency metric. Mapped gate counts, depth, and SWAPs describe compilation resources; calibrated-noise simulation evaluates the selected backend model. None is a measurement of present-day device performance.
- **Qubit width and interfaces:** count peak simultaneous workspace. The source architecture, an input-preserving adaptation, and the nine-wire native exact circuit have different interface requirements; their costs are labeled accordingly.
- **Statistics:** routing uncertainties are sample standard deviations over transpiler seeds. Per-input noise intervals describe sampling uncertainty under the fixed historical model. These are different sources of variation.

## Repository guide

| Path | Contents |
|---|---|
| `src/qsqr/` | Circuit constructors, arithmetic metrics, synthesis, compilation, noise model, and command-line runner |
| `configs/` | General quick and full experiment configurations |
| `data/circuits/` | Static TT198 circuit descriptions and interface metadata |
| `data/backends/` | Archived backend configurations, calibrations, provenance, and checksums |
| `paper_results/` | Compact reference tables and compressed seed-level records |
| `tests/` | Core arithmetic, quantum-channel, resource, and reproducibility tests |
| `m35_review/` | Independent audit of the prior circuit's arithmetic interpretation |
| `m6_noise_analysis/` | Raw four-circuit noise counts, validator, and dedicated noise profile |
| `tt198_38t/` | Measurement-assisted circuit, channel checks, and branch-aware resource data |
| `m7_mean_estimation/` | Coherent mean-encoding experiment and its tests |
| `minor_error_metrics/` | Ideal signed/relative error profile and plotting script |
| `related_work_overview/` | Literature-resource table and source notes |
| `docs/` | Detailed methodology, references, external-circuit interface, and validation record |
| `results/` | Generated runs and optional full per-job caches |

## Provenance and license

The prior circuits are independent functional implementations of the cited architectures, with explicit arithmetic primitives and ancilla conventions. Their measured resource counts are attributed to these implementations, not automatically to the authors' optimized circuits. Published resource formulas are separately source-attributed.

Primary sources:

- Muñoz-Coreas and Thapliyal, *T-count and Qubit Optimized Quantum Circuit Design of the Non-Restoring Square Root Algorithm*: [DOI](https://doi.org/10.1145/3264816).
- Sajadimanesh et al., *Inexact Quantum Square Root Circuit for NISQ Devices*: [DOI](https://doi.org/10.1109/ACCESS.2024.3455997).
- Gidney, *Halving the cost of quantum addition*: [DOI](https://doi.org/10.22331/q-2018-06-18-74).

See [`docs/SOURCES.md`](docs/SOURCES.md), [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md), and [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md). Project code is distributed under the [MIT license](LICENSE). Archived Qiskit backend data retain their Apache-2.0 license and recorded upstream provenance.
