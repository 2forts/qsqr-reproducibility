# Incorporating original circuits without changing their identity

The original manuscript circuit files, exact 373-CNOT reference, distribution
definitions and hand-reconstructed graph were not attached. The code does not
invent them or infer their provenance from matching counts.

The external manifest is a JSON array. Each object has:

- name: unique experiment identifier.
- file: path relative to the manifest, ending in .qasm or .qpy.
- sha256: exact SHA-256 of the input bytes.
- inputs: physical/logical wire indices, least significant first.
- outputs: root wire indices, least significant first.
- clean: auxiliary wire indices required to end in zero.
- domain: explicit list of supported input integers.
- preserves_input: Boolean.
- unitary: Boolean.
- remainder: Boolean.
- provenance: source/revision identifier and a description of the circuit.

Register with:

    qsqr run --profile CONFIG.json --external-manifest data/external/circuits.json

Add the registered names to routing_designs and noise_designs in the chosen
configuration. All registered unitary circuits are included in functional,
logical and application studies. The fast basis emulator accepts X, CX, CCX,
MCX, SWAP and barriers. For decomposed unitary circuits up to 24 qubits, it
falls back to a phase-correct statevector and requires a deterministic basis
output. Larger author circuits should be supplied at Toffoli level.

The external manifest and circuit hashes become part of the scientific run
fingerprint. A mismatch is an error. Dynamic circuits need an explicitly
validated classical counterpart for deterministic expected-output tables;
the implemented dynamic variants already have that counterpart in the
seven-T architectural implementation.

To restore the ORIGINAL selection experiment, also supply:

1. The six per-bit probabilities for each of the three product distributions.
2. The original proxy definition and its gate weights.
3. The original nondominance objectives and tie-breaking rule.
4. The source circuit ordering and transpiler settings.

The supplied configs intentionally use a new, fully defined sensitivity study.
Simply replacing probabilities does not prove that the original selection
procedure has been reproduced. Update provenance only after checking all four
items against the source experiment.

For the original manually reconstructed graph, store a JSON object with an
edges array of integer pairs. qsqr.topology.validate_custom(path) compares
undirected connections to the official Brisbane snapshot and reports missing
and extra edges.
