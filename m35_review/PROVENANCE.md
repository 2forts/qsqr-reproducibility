# M3.5: source specification, implementation choices, and limits

Source: S. Sajadimanesh et al., *Inexact Quantum Square Root Circuit for NISQ Devices*, IEEE Access 12 (2024), DOI 10.1109/ACCESS.2024.3455997.

This audit concerns ideal root outputs at nominal radicand width n=6. It is not an authentication of the authors' source files, an optimized gate-count reproduction, or a reproduction of their hardware experiment.

## Taken from the publication

| Item | Source and use |
|---|---|
| Registers | Fig. 4: A has 6 wires, B has 5, Ctrl has 1; B and Ctrl start at zero. |
| Supported inputs | Section III-A explicitly fixes the positive two's-complement sign bit A5 to zero; this gives inputs 0..31. Zero is included as a boundary case and handled explicitly. |
| External gates | The NOT, positive/negative-control CNOT, and SWAP order in Fig. 4 is transcribed. The independent word model names the same gates and stages. |
| Protected block | Section IV preserves the most significant QCAS, QCAS1 in Fig. 4, exactly. |
| Exact block map | The QCAS definition specifies addition for Ctrl=0 and subtraction for Ctrl=1; only the fixed-width register result is retained. |
| Approximate QCAS | Fig. 5 removes carry propagation. Its conditional complement layers cancel around the bitwise XOR, so its ideal A output is A XOR B for either control value. |
| Approximate QCA | Fig. 6 uses one controlled AND per bit, XORs its output into A, then cleans the AND output. The ideal map is A XOR (Ctrl AND B), bit by bit. |
| Root extraction | After Fig. 4's final swaps, B2, B3, B4 are Q0, Q1, Q2. The A register holds the circuit's remainder data and is not the preserved input. |

## Choices made for this executable study

These are concrete realizations or evaluation conventions, not assertions that every mathematical block in the source was unspecified.

1. The exact four-bit QCAS is instantiated using the repository's modular ripple arithmetic. Its basis-state map is checked for all 16 x 16 x 2 operand/control combinations. We do not attribute its elementary gate schedule or gate counts to the authors.
2. Seven-T Toffoli compute/uncompute is used for the executable logical-AND realization in this ideal arithmetic audit. It implements the same classical block map on the stated inputs; it is not used to reproduce the paper's four-T accounting or hardware compilation. The five-bit QCA map is checked for all 32 x 32 x 2 combinations, including helper cleanup.
3. Qiskit integers use A0 as the least significant input bit and Q0=B2 as the least significant root bit. This representation is stated explicitly.
4. All 32 valid n=6 inputs receive equal weight in the comparison. The common NMED denominator is 7, the full scale of the three-bit root register. It is not the observed maximum root on the restricted domain (5), and it is not obtained by rescaling the source's reported NMED.
5. Relative error is absolute output error divided by the exact integer root, averaged over positive inputs only. A=0 is excluded from relative-error statistics and its absolute error is separately reported as zero for both designs.
6. TT198 is additionally evaluated on all 64 inputs of its own unsigned domain. Those full-domain metrics are kept separate from the matched-domain comparison.

## Independent checks

The audit script has an integer-register model transcribed from Fig. 4. It uses modular addition/subtraction and XOR directly, rather than calling the quantum-circuit builder. On all 32 inputs, both the final roots and the complete A/B/Ctrl register values match the circuit emulator, and all temporary helpers are zero.

For this particular n=6 interpretation, the root transfer function simplifies to:

| A | Reimplemented output |
|---|---:|
| 0..3 | 0 |
| 4..15 | 3 |
| 16..19 | 5 |
| 20..31 | 4 |

This simplification is derived in this study. It is not presented as a formula quoted from the authors. The script verifies it against all 32 circuit outputs.

## Unresolved cross-width example

Applying the same first-QCAS-exact convention at nominal n=4 gives root output 2 for A=5; the publication's separate four-qubit hardware example expects approximate output 3. This discrepancy is retained rather than changing the protected block to fit the example. We cannot determine from the available source whether the difference is a special approximation choice, a width/encoding convention, or another implementation detail. Verification of the n=6 interpretation does not authenticate that separate experiment.

The publication also reports MED 1.300781 and NMED 0.086719 for a circuit described as a "10-qubit approximate SQR circuit". We do not silently identify that description with our nominal n=10 parameter, extrapolate it to n=6, or use it as validation of the current comparison. Its reported ratio implies an approximately 15-valued normalizer, which differs from our explicitly fixed denominator 7.

No original author QASM/QPY/Python netlist is included or claimed to have been recovered. The result being compared is the functional reimplementation under the block choices documented above.
