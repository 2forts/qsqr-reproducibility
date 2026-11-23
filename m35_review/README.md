# Prior-circuit arithmetic audit

This module evaluates ideal MED/MAE, NMED, and absolute relative error for TT198 and a functional reimplementation of the nominal six-bit architecture in Figures 4–6 of Sajadimanesh et al. (2024), DOI: https://doi.org/10.1109/ACCESS.2024.3455997.

From the repository root:

```bash
uv run --frozen python m35_review/reproduce_m35.py --repo-root . --output results/reproduced-prior --profiles paper_results/error_profiles.csv
```

The `--profiles` argument is optional. With it, the independent calculation is additionally checked against the archived per-input results. An optional `--source-pdf` argument records the checksum of a locally available copy of the source paper.

## Domain and metrics

The prior circuit assumes a zero sign bit, giving its nominal six-bit instance a valid domain of 0–31. TT198 is compared on this common domain and also evaluated on its complete unsigned domain, 0–63.

MED equals MAE; NMED is MED divided by the common three-bit full scale, 7. Relative error is absolute arithmetic error divided by `isqrt(A)` and excludes A=0. Both circuit models return the exact result at zero.

| Domain | Model | MED | NMED | Mean relative error | Worst relative error |
|---|---|---:|---:|---:|---:|
| 0–31 | TT198 | 0.46875 | 0.066964 | 16.88% | 100% |
| 0–31 | Prior functional reimplementation | 0.59375 | 0.084821 | 25.48% | 100% |
| 0–63 | TT198 | 0.5 | 0.071429 | 13.02% | 100% |

## Checks and output

The validator checks the exact four-bit QCAS on 512 operand/control combinations, the approximate five-bit QCAS on 2048 combinations, and the approximate five-bit QCA on 2048 combinations. It compares all 32 prior-model roots and registers with an independent integer-register interpretation, and checks all 64 TT198 outputs, input preservation, and workspace cleanup.

Outputs include per-input truth tables, intermediate registers, exact-fraction metrics, circuit exports, and a versioned audit record. `reference_results/` contains the archived execution.

[`PROVENANCE.md`](PROVENANCE.md) states the construction choices. These are functional implementations of the specified blocks, not recovered author circuit files. The separate four-bit hardware example in the source paper remains an explicitly documented discrepancy. This module does not reproduce that hardware experiment or simulate noise.
