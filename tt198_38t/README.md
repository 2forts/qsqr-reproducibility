# Measurement-assisted TT198 with 38 T gates

This module implements the ten-qubit TT198 circuit using six four-T temporary logical AND computations, four measurement-assisted erasures, and two ordinary seven-T Toffoli gates. `source_figure.png` records the gate grouping used for the implementation; `circuit_38t.py` defines every primitive explicitly.

The four-T AND is RCCX followed by S-dagger on an initially clean target. Erasure applies H, measures the target, conditionally applies CZ to the controls, and resets the target. The full logical channel preserves the ideal TT198 map on the initialized input subspace.

Reference results:

| Quantity | Value |
|---|---:|
| Peak width | 10 qubits |
| T plus T-dagger count | 38 |
| Dependency-based T-depth | 23 |
| Logical CNOT count, worst correction branch | 49 |
| Mean routing SWAP count over 100 seeds | 32.86 |
| Sample standard deviation of routing SWAP count | 3.67 |

The original unitary 84-T circuit is included as a compilation control. For each circuit and transpiler seed, resource accounting traverses the complete control-flow tree and takes the maximum over measurement outcomes. It then summarizes this worst-branch cost across seeds. Gate counts of the outer circuit alone omit conditional operations and are insufficient.

From the repository root:

```bash
uv run --frozen python tt198_38t/analyze_38t.py --repo-root . --output results/reproduced-38t --source-image tt198_38t/source_figure.png --seeds 100 --jobs 2
```

`reference_results/` contains the complete 100-seed dataset, per-branch logical resources, executable QPY/QASM circuits, and verification certificates. The validator checks all 64 basis inputs and all 16 Kraus branches, including the independence of branch amplitudes from the input. It repeats the channel check after QPY loading and Clifford+T decomposition.

T-depth is a dependency-layer count. Measurement and classical feed-forward latency are not physical timing estimates in this metric.
