# Coherent encoding of the mean integer root

This experiment compares TT198, exact FPRM, and the prior non-restoring reimplementation in a coherent mean-encoding block on uniformly distributed inputs A=0–63.

From the repository root:

```bash
uv run --frozen python m7_mean_estimation/run_m7_mean.py --output results/reproduced-mean
uv run --frozen python -m unittest discover -s m7_mean_estimation/tests -v
```

The run is local and requires the pinned project dependencies. It writes its own output directory and checks the run identity before reusing a directory. `reference_results/` supplies an archived execution.

## Construction

Six Hadamards prepare the uniform input. Three selector qubits are also prepared uniformly. The arithmetic circuit computes g(A), and a flag reads the root bits with selector multiplicities 4, 2, and 1; one selector state leaves the flag unchanged. Applying the inverse arithmetic circuit restores the input and workspace. The resulting flag probability is `E[g(A)]/8`.

The exact target mean is `77/16 = 4.8125`. TT198 and exact FPRM give the same target mean and flag probability, `77/128`. The prior reimplementation gives mean 5 and flag probability `5/8` on the common application domain.

The prior model uses its nominal eight-bit instance with both upper input bits fixed to zero. Its fourth root bit is checked to be zero on all 64 evaluated inputs, so the shared three-bit flag encoding is valid. TT198 itself retains six input bits.

## Resource accounting

Each preparation block contains two arithmetic calls, the selector/flag logic, and the necessary initialization. Compilation uses `rz,sx,x,cx`, optimization level 0, seed 42, and `qubits_initially_zero=False`, without placement/routing.

| Model | Preparation qubits | Preparation CNOT | Preparation depth |
|---|---:|---:|---:|
| TT198 | 14 | 220 | 405 |
| Exact FPRM | 14 | 288 | 713 |
| Prior reimplementation, nominal n=8 | 25 | 468 | 600 |

These counts cover one preparation, not a complete amplitude-estimation algorithm at specified precision. FPRM uses the ten-wire benchmark interface; its isolated native Boolean realization can use nine wires.

## Validation

The experiment checks all 1024 initialized input/selector/flag basis states per model, including workspace restoration. It verifies phase-sensitive coherent amplification through zero, one, and two iterations, retaining the global-sign convention. TT198 and FPRM also have full physical statevector checks. The larger prior circuit uses its exhaustively certified isometry instead of allocating a dense 25-qubit statevector. QPY exports are reloaded and checked.

Finite-shot predictions use `K ~ Binomial(N,p)` and the estimator `8K/N`, with exact analytical bias and variance. They describe ideal readout sampling, not hardware measurements or noisy simulation. Zero arithmetic bias does not remove finite-shot uncertainty.

## Output files

- `mean_results.csv`: target means, flag probabilities, and arithmetic bias.
- `application_resources.csv`: resources of the arithmetic, flag, and full preparation blocks.
- `amplification_results.csv`: simulated and theoretical flag probabilities and phase checks.
- `sampling_predictions.csv`: analytical ideal-sampling errors for the specified shot counts.
- `truth_tables.csv` and `coherent_basis_checks.csv.gz`: exhaustive input and initialized-subspace checks.
- `verification.json`, `compact_states.npz`, and `circuits/`: validation certificates, statevectors, QPY/QASM programs, and wire layouts.
- `figures/` and `tables/`: generated scientific figures and LaTeX summaries.
- `run_manifest.json`, `protocol.json`, and `checksums.json`: configuration, code/version identity, and output integrity.

The same experiment is also bundled as `resultados_m7_media.zip` in a completed run directory.
