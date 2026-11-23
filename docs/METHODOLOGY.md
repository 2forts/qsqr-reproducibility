# Scientific conventions and interpretation

## What is reconstructed

The manuscript supplies equations and an algorithm but no executable original
circuit files. The ten-qubit reconstruction implements those equations, using
exactly 15 CX, 12 CCX and 10 X gates. Its level-zero native depth is measured,
not set equal to the reported 125. The completed ordering measures exactly
125; the previous 139-depth ordering is retained as a separately named model.
Gate ordering is not uniquely specified by the manuscript. Matching numbers
do not establish historical source identity. See COMPLETION_ES.md and the
completion-stage audit for both independent and same-program routing flows.

The exact-Q0 control uses the identical upper-bit network and replaces only
the final LSB stage. The independent exact flows use (1) fixed-polarity
Reed--Muller/ESOP synthesis and (2) direct minterm lookup synthesis. Both
preserve all six inputs and use the common ten-wire source interface. FPRM
enumerates all 64 input polarities at n=6; it is not asserted globally optimal.

## Published architectures

Two executable implementations follow the stage/register organization in:

- Muñoz-Coreas and Thapliyal, arXiv:1712.08254v3, Sections 3.1--3.3.
- Sajadimanesh et al., DOI 10.1109/ACCESS.2024.3455997, Figures 4--6.

Both are architectural reimplementations, not author-supplied gate-level
circuits. The common exact modular add/subtract implementation uses controlled
increments. The parallel approximate design uses a temporary-AND ripple adder
for its protected exact QCAS, and Figure-5/6 no-carry blocks thereafter. The
serial one-ancilla variant uses the ancilla-free arithmetic realization for the
first QCAS. Therefore serialisation changes more than the final QCA schedule.
This difference is recorded and must be retained when interpreting its costs.

Native widths and the compute-copy-uncompute wrappers are reported separately.
The wrapper preserves the input, copies the root to a dedicated output and
uncomputes all workspace. Its extra qubits and gates are included in resources.
An optional remainder-copy wrapper is implemented in preserving_wrapper().

The source's positive two's-complement domain is respected: native n=6 is
evaluated on 0..31; native n=8 supports evaluation on all unsigned six-bit
inputs through zero extension. Tables contain both common domains, 0..31 and
0..63. A source without support for 0..63 is never silently extended to it.

The four-bit A=5 hardware example in the 2024 paper reports approximate output
3. Keeping the first QCAS exact, as described in its text, gives 2 in our
four-bit reconstruction. The audit exposes this unresolved discrepancy. It
must be checked against the authors' circuit before calling the implementation
a reproduction of their hardware circuit. No reported 202-SWAP result is used
as a measured comparator in the new routing runs.

## Exact Boolean search

Truth-table address = 4*Q2 + 2*Q1 + A0. The least significant integer bit is
the output at address zero. TT198 therefore represents Q1 XOR (A0 AND NOT Q2).

All 256 functions are enumerated on all 64 inputs. For each, a shortest-path
search over 256 XOR signatures and 27 three-literal cubes gives the globally
minimum ESOP cost under the stated additive cube proxy. This is a restricted
three-input search, not unrestricted synthesis over the six radicand bits.

Cube cost is the Qiskit level-zero CNOT decomposition count of its controlled-X,
plus 0.01 per explicit X gate. Negative controls introduce two X operations.
This is a declared engineering proxy, not a hardware duration or error model.

The Pareto front minimizes MAE, summed absolute signed bias over the four
configured distributions, and this proxy. All objectives and all rows are
saved. The lexicographic selection among that front minimizes summed bias,
then proxy, then truth-table number. The result is computed even if TT198 does
not win.

The original three nonuniform distributions are unavailable. The supplied
uniform/low/high/mixed distributions are NEW sensitivity-study definitions;
they are NOT represented as recovered original experiment settings. Entries
are independent P(A_j=1), in little-endian input order j=0..5. Config files
state their exact values and provenance. The original selection is marked
unreproduced in every selection audit.

For wider feature bases, a majority classifier is an exact optimum for
uniform classification accuracy in that basis. This avoids enumerating every
Boolean function but does not optimize resource cost over all tied
classifiers. Result tables state the information ceiling and the chosen
classifier. The implemented wider circuits and exact-Q0 control quantify
cost/accuracy without claiming exhaustive wider Pareto synthesis.

Additional NEW selection contracts enforce zero uniform bias and optionally
preserve zero or zero and one, before minimizing the same additive proxy.
These select TT63, TT108 and TT198 respectively. No historical motivation is
inferred from those new assumptions. Preserving all perfect squares is
infeasible together with zero uniform bias in the restricted feature basis.

The independent-bit probability box [1/4,3/4]^6 is also studied. Signed mean
error is multi-affine, so the worst absolute bias over this continuous box is
attained at a vertex. Integer weights with denominator 4096 certify each
candidate's maximum exactly. TT151 is the minimax candidate for this NEW
criterion. No claim of original TT198 selection is attached to this result.

The NEW nine-wire MUX simplification computes identical upper bits and reuses
Q0 as temporary workspace. It is an additional implementation, not a change
to the identity of the reconstructed ten-wire manuscript circuit. Its
four-T replacements occur only on explicitly clean AND targets. Actual
quantum-channel tests validate complex amplitudes and phases independently
of the seven-T mathematical counterparts used for fast expected-value tables.

## Accuracy metrics

MED equals MAE. NMED is MED/7 for comparisons on six-bit radicands; 7 is a
shared full-scale reference, not the prior circuit's larger native root
register maximum. Domain and normalization are saved for every row.
Relative error is abs(approx-exact)/exact. A=0 is excluded from relative
statistics and its absolute error is reported separately. Exact-result rate,
signed bias, RMSE and worst-case error are also exported. Random-LSB metrics
are analytical expected probabilities, not a random clean reversible oracle.

## Clifford+T and dynamic circuits

The seven-T convention uses ordinary CCX. Clean temporary AND compute uses
RCCX followed by S-dagger on its known-zero target, cancelling the relative
phase. Its inverse costs four T; its measurement-assisted uncompute uses an
X-basis measurement, conditional CZ and reset. The tests compare phases in a
uniform superposition, including the averaged dynamic channel.

Four-T replacements are applied only to identified clean compute/uncompute
regions. Arbitrary CCX targets are not assumed clean. The TT198 lower-branch
temporary AND is one such region, so optimized unitary and dynamic variants
are implemented for the proposed circuit as well.

The default ripple adder removes its unused final carry-out. A separately
labelled literal-carry-out variant audits the paper's 4*n AND cost convention;
it is not used to make the benchmark opponent more expensive.

Ancilla-free native decompositions of larger MCX may contain rotations outside
Clifford+T. For exact Clifford+T accounting only, the code uses the Qiskit
one-clean-ancilla KG24 decomposition. Globally unused clean wires and helpers
certified clean at every large-MCX site are reused. The Boolean exact-Q0
stage can reuse its restored auxiliary; the serial approximate prior circuit
can reuse the final-QCA temporary before that QCA starts. Phase-sensitive tests
check these borrowing invariants. Otherwise an additional qubit is explicit in
ct_width and ct_additional_clean_ancillas. Source/native and CT widths must not
be mixed. T-depth is weighted dependency depth of the stated decomposition,
not a globally optimized phase-polynomial T-depth.

Dynamic resource accounting takes the worst correction branch for static gate
counts; it is not an expected per-shot cost. Actual dynamic circuits are used
for channel/coherence validation. Classical feed-forward latency is not
modelled.

T metrics describe a fault-tolerant cost model. Native two-qubit gates, depth,
SWAPs and calibration-noise outputs describe different, near-term questions.
Virtual RZ rotations do not have the same NISQ cost as fault-tolerant T states.

## Placement, routing and noise

Topology-only comparisons use official historical backend graphs, symmetrised
for a common CX basis. Both logical and routed comparisons use the same
optimization level and seed. Algorithmic SWAPs are decomposed before routing.
Routing SWAPs remain explicit, and the SAME routed circuit is unrolled at
level zero, with no second placement/routing run. Its final CX count must equal
pre-unrolling CX + 3*routing_SWAP. Levels 1,2,3 and 100 paired seeds are in the
full profile. Summaries include distributions and bootstrap intervals of
paired seed differences. These intervals describe compiler seed variability.

Brisbane and Torino are different hardware graph sizes; line and grid add
different connectivity families. Sherbrooke is also supported, but its
heavy-hex geometry should not be counted as an independent connectivity family.

Noise uses the historical FakeBrisbane native Target, including ECR rather
than a fictitious native CX calibration. A NoiseModel is built from that
backend's gate and readout parameters. The mapped algorithm and layout are
fixed before basis-state preparation. Idle physical wires are removed for
simulation, and each noise location is remapped from the physical calibration
index to its compact simulation index. The correspondence is saved.

Input-preparation X-gate noise and readout noise are included. Registers start
in ideal zero states; an additional imperfect initialization/reset model is not
assumed. Gate-local thermal relaxation
is included through Aer backend modelling; extra idle-time decoherence and
classical feed-forward delays are not. No calibrated snapshot is claimed to
describe the current live processor. No hardware jobs are submitted by the
experiment runner.

Probability of the intended approximate output is distinct from probability
of the exact arithmetic output. Both are recorded. TVD and Hellinger metrics
are evaluated against the ideal deterministic output distribution, alongside
raw output counts, Wilson intervals and noise-inclusive arithmetic MAE.

## Application and scaling scope

Applications are explicit synthetic experiments: quantized nearest-prototype
classification; square-root image tone mapping; threshold decisions; two-call
composition; and analytical error propagation in an IID mean-root estimator.
They illustrate accuracy effects, not a demonstrated quantum speedup or
performance on external image/medical datasets. Tie-breaking and input
distributions are stated. A coherent compute-compare-uncompute threshold
oracle is implemented and tested separately.

The scaling experiment synthesizes exact functions at 4,6,8,10 bits. It records
observed resource growth and the double-exponential size of unrestricted
Boolean-function enumeration. The input width remains exponentially expensive
for direct truth-table synthesis. No scalable efficiency theorem is asserted.

## Runtime determinism and resources

Run identities hash the delivered Python modules and scripts, configuration,
backend data and dependency lock. Generated Python caches and editable-build
egg-info metadata are excluded so a clean installation does not change
scientific run identity.

Arithmetic-oracle compilation sets qubits_initially_zero=False. Inputs are
unknown quantum data, not spare clean ancillas. Known-zero workspace borrowing
is lowered explicitly through certified helper sites before Clifford+T
compilation. Noise input preparation is appended through the initial physical
layout after compiling the reusable oracle. Phase-sensitive tests also check
the compiled non-restoring exact oracles on coherent input superpositions.

The package defaults QISKIT_NUM_PROCS, RAYON_NUM_THREADS, OMP_NUM_THREADS,
OPENBLAS_NUM_THREADS and MKL_NUM_THREADS to one. SABRE trial defaults therefore
do not silently depend on the host CPU count. Explicit user overrides are
included in the run fingerprint and must match across shards.

Simulation uses exact statevector trajectories when the compact register fits
the memory budget, and matrix-product-state trajectories otherwise. The method
and memory limit are saved per job. QSQR_SIMULATOR_MEMORY_MB defaults to 2048;
QSQR_STATEVECTOR_MAX_QUBITS defaults to 25. A four-statevector memory reserve
further bounds that threshold. These choices are in the run fingerprint.
