"""Construction and exact clean-subspace verification of the M7 application."""
from __future__ import annotations

import math
import sys
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

import numpy as np
from qiskit import QuantumCircuit, transpile
from qiskit.quantum_info import Statevector

_src = Path(__file__).resolve().parent.parent / "src"
if (_src / "qsqr" / "circuits.py").is_file():
    sys.path.insert(0, str(_src))
try:
    import qsqr.circuits as project_circuits
except ImportError as exc:
    raise ImportError(
        "Ejecuta con el entorno del repositorio: "
        ".venv/bin/python m7_mean_estimation/run_m7_mean.py"
    ) from exc

NATIVE = ["rz", "sx", "x", "cx"]
TOL = 1e-10
REFERENCE_MEAN = Fraction(sum(math.isqrt(a) for a in range(64)), 64)
MODELS = ("tt198", "exact_fprm_6", "sajad_approx_8_parallel_7t")
NAMES = {
    "tt198": "TT198",
    "exact_fprm_6": "Exact FPRM",
    "sajad_approx_8_parallel_7t": "Sajadimanesh reimplementation (n=8)",
}


@dataclass
class Application:
    name: str
    core: object
    values: np.ndarray
    data_wires: tuple
    selector_wires: tuple
    flag: int
    work_wires: tuple
    source_block: QuantumCircuit
    source_preparation: QuantumCircuit
    source_grover: QuantumCircuit
    native_root: QuantumCircuit
    native_marker: QuantumCircuit
    native_preparation: QuantumCircuit
    permutation: np.ndarray | None = None

    @property
    def active_wires(self):
        # Compact bit positions 0..5: A; 6..8: selector; 9: flag.
        return (*self.data_wires, *self.selector_wires, self.flag)

    @property
    def width(self):
        return self.source_preparation.num_qubits


def model_factory(name):
    if name == "tt198":
        return project_circuits.boolean6()
    if name == "exact_fprm_6":
        return project_circuits.automatic()
    if name == "sajad_approx_8_parallel_7t":
        return project_circuits.sajadimanesh(
            n=8, approximate=True, allocation="parallel", convention="7t"
        )
    raise ValueError(f"Unknown model: {name}")


def marker_value(root, selector):
    """Disjoint selector branches have weights 4/8, 2/8 and 1/8."""
    if selector & 4:
        return (root >> 2) & 1
    if selector & 2:
        return (root >> 1) & 1
    if selector & 1:
        return root & 1
    return 0


def native(circuit):
    return transpile(
        circuit, basis_gates=NATIVE, optimization_level=0,
        seed_transpiler=42, qubits_initially_zero=False,
    )


def make_marker(width, outputs, selector, flag):
    marker = QuantumCircuit(width, name="mean_flag")
    c0, c1, c2 = selector
    q0, q1, q2 = outputs[:3]
    marker.ccx(c2, q2, flag)
    marker.x(c2)
    marker.mcx([c2, c1, q1], flag)
    marker.x(c1)
    marker.mcx([c2, c1, c0, q0], flag)
    marker.x(c1)
    marker.x(c2)
    return marker


def make_grover(preparation, active_wires, flag):
    """Physical source iterate, using the proved invariant clean subspace."""
    q = QuantumCircuit(preparation.num_qubits, name="grover_mean")
    q.z(flag)
    q.compose(preparation.inverse(), inplace=True)
    # On the clean subspace, active=0 iff every physical qubit is zero.
    q.x(list(active_wires))
    q.h(flag)
    q.mcx([wire for wire in active_wires if wire != flag], flag)
    q.h(flag)
    q.x(list(active_wires))
    q.compose(preparation, inplace=True)
    q.global_phase += math.pi
    return q


def build_application(name):
    core = model_factory(name)
    if not set(range(64)).issubset(core.domain):
        raise AssertionError("The selected core does not admit A=0..63.")
    values = np.array([
        project_circuits.classical_basis(core, a)[0] for a in range(64)
    ], dtype=np.int64)
    # In particular, verify that the n=8 prior model's fourth root bit is zero.
    if np.any((values < 0) | (values > 7)):
        raise AssertionError("The shared three-bit mean encoding would truncate an output.")
    exact = np.array([math.isqrt(a) for a in range(64)])
    if name == "exact_fprm_6" and not np.array_equal(values, exact):
        raise AssertionError("The FPRM reference is not exact.")
    if name == "tt198":
        independently_defined = np.array([
            a % 2 if a <= 3 else 3 - a % 2 if a <= 15
            else 4 if a <= 35 else 7 for a in range(64)
        ])
        if not np.array_equal(values, independently_defined):
            raise AssertionError("TT198 differs from its manuscript transfer function.")
        if Fraction(int(values.sum()), 64) != REFERENCE_MEAN:
            raise AssertionError("TT198 does not preserve the stated uniform mean.")
    w = core.circuit.num_qubits
    data = tuple(core.inputs[:6])
    selector = (w, w + 1, w + 2)
    flag = w + 3
    work = tuple(i for i in range(w) if i not in data)
    marker = make_marker(w + 4, core.outputs, selector, flag)
    block = QuantumCircuit(w + 4, name=name + "_compute_flag_uncompute")
    block.compose(core.circuit, range(w), inplace=True)
    block.compose(marker, inplace=True)
    block.compose(core.circuit.inverse(), range(w), inplace=True)
    source = QuantumCircuit(w + 4, name=name + "_mean_preparation")
    source.h([*data, *selector])
    source.compose(block, inplace=True)
    root_native = native(core.circuit)
    marker_native = native(marker)
    prepared = QuantumCircuit(w + 4, name=name + "_native_mean")
    prepared.h([*data, *selector])
    prepared.compose(root_native, range(w), inplace=True)
    prepared.compose(marker_native, inplace=True)
    prepared.compose(root_native.inverse(), range(w), inplace=True)
    prepared = native(prepared)
    active = (*data, *selector, flag)
    return Application(
        name, core, values, data, selector, flag, work, block, source,
        make_grover(source, active, flag),
        root_native, marker_native, prepared,
    )


def phase_free_plan(circuit):
    """Accept only standard, positive-controlled, phase-free permutations."""
    plan = []
    for instruction in circuit.data:
        op = instruction.operation
        name = op.name
        if name == "barrier":
            continue
        if name not in ("x", "cx", "ccx", "mcx", "swap"):
            raise AssertionError(f"Uncertified phase semantics: {name}")
        if not op.base_class.__module__.startswith("qiskit.circuit.library."):
            raise AssertionError("A custom gate cannot inherit a phase-free certificate by name.")
        if name in ("cx", "ccx", "mcx"):
            if op.ctrl_state != (1 << op.num_ctrl_qubits) - 1:
                raise AssertionError("Unexpected negative-controlled primitive.")
        bits = [circuit.find_bit(q).index for q in instruction.qubits]
        if name == "swap":
            plan.append(("swap", 1 << bits[0], 1 << bits[1]))
        else:
            plan.append(("toggle", sum(1 << b for b in bits[:-1]), 1 << bits[-1]))
    if abs(float(circuit.global_phase)) > 1e-12:
        raise AssertionError("Unexpected source-block global phase.")
    return plan


def run_basis_plan(plan, state):
    for kind, controls, target in plan:
        if kind == "swap":
            if bool(state & controls) != bool(state & target):
                state ^= controls | target
        elif state & controls == controls:
            state ^= target
    return state


def lift_index(active_wires, packed):
    return sum(((packed >> bit) & 1) << wire
               for bit, wire in enumerate(active_wires))


def verify_isometry(app):
    plan = phase_free_plan(app.source_block)
    permutation = np.empty(1024, dtype=np.int64)
    records = []
    for packed in range(1024):
        a = packed & 63
        selector = (packed >> 6) & 7
        incoming = (packed >> 9) & 1
        expected_flag = incoming ^ marker_value(int(app.values[a]), selector)
        expected_packed = (packed & 511) | (expected_flag << 9)
        initial = lift_index(app.active_wires, packed)
        observed = run_basis_plan(plan, initial)
        expected = lift_index(app.active_wires, expected_packed)
        if observed != expected:
            raise AssertionError(
                f"{app.name}: full physical compute/flag/uncompute failed at {packed}"
            )
        permutation[packed] = expected_packed
        records.append({
            "model": app.name, "packed_logical_input": packed, "A": a,
            "selector": selector, "flag_in": incoming, "flag_out": expected_flag,
            "physical_final_state": observed, "all_work_restored": True,
            "input_and_selector_preserved": True,
        })
    if not np.array_equal(permutation[permutation], np.arange(1024)):
        raise AssertionError("The flag isometry is not the expected involution.")
    app.permutation = permutation
    return {
        "status": "PASS", "physical_qubits": app.width,
        "basis_states_checked": 1024, "source_phase_free": True,
        "workspace_restored_for_every_active_basis_state": True,
        "coherence_certificate": (
            "Every source gate is a standard phase-free permutation. The complete "
            "1024-state map therefore extends linearly to arbitrary active "
            "superpositions, including inputs entangled with an external reference."
        ),
        "prior_high_input_bits_fixed_to_zero": len(app.core.inputs) - 6,
        "all_outputs_fit_three_bits_on_common_domain": True,
    }, records


def hadamards_on_nine(state):
    out = np.asarray(state, dtype=np.complex128).copy()
    if out.shape != (1024,):
        raise ValueError("Expected ten active logical qubits.")
    for wire in range(9):
        view = out.reshape(-1, 2, 1 << wire)
        first = view[:, 0, :].copy()
        second = view[:, 1, :].copy()
        view[:, 0, :] = (first + second) / math.sqrt(2)
        view[:, 1, :] = (first - second) / math.sqrt(2)
    return out


def apply_compact(app, state, inverse=False):
    if app.permutation is None:
        raise RuntimeError("Verify the physical source isometry before compact simulation.")
    def permute(vector):
        out = np.empty(1024, dtype=np.complex128)
        out[app.permutation] = vector
        return out
    if inverse:
        return hadamards_on_nine(permute(state))
    return permute(hadamards_on_nine(state))


def grover_step(app, state):
    marked = np.asarray(state, dtype=np.complex128).copy()
    marked[512:] *= -1
    rotated = apply_compact(app, marked, inverse=True)
    rotated[0] *= -1
    # Required for the canonical Q, even though its omission leaves P(flag) unchanged.
    return -apply_compact(app, rotated)


def quantum_checks(app, iterations=(0, 1, 2)):
    zero = np.zeros(1024, dtype=np.complex128)
    zero[0] = 1
    prepared = apply_compact(app, zero)
    mean = Fraction(int(app.values.sum()), 64)
    p = float(mean / 8)
    theta = math.asin(math.sqrt(p))
    bad = prepared.copy()
    bad[512:] = 0
    bad /= math.sqrt(1 - p)
    good = prepared.copy()
    good[:512] = 0
    good /= math.sqrt(p)
    state = prepared
    rows, states = [], {}
    for k in range(max(iterations) + 1):
        if k in iterations:
            expected = math.cos((2 * k + 1) * theta) * bad + math.sin((2 * k + 1) * theta) * good
            vector_error = float(np.max(abs(state - expected)))
            probability = float(np.sum(abs(state[512:])**2))
            theory = math.sin((2 * k + 1) * theta)**2
            if vector_error > TOL or abs(probability - theory) > TOL:
                raise AssertionError("Coherent amplification, including its phase, failed.")
            rows.append({
                "model": app.name, "iteration": k,
                "flag_probability_simulated": probability,
                "flag_probability_theory": theory,
                "probability_absolute_difference": abs(probability - theory),
                "statevector_max_absolute_difference": vector_error,
                "state_norm": float(np.linalg.norm(state)),
                "arithmetic_calls": 2 + 4 * k,
            })
            states[k] = state.copy()
        if k < max(iterations):
            state = grover_step(app, state)
    if abs(8 * rows[0]["flag_probability_simulated"] - float(mean)) > TOL:
        raise AssertionError("The flag does not encode the arithmetic mean.")
    return rows, states


def physical_indices(app):
    return np.array([lift_index(app.active_wires, x) for x in range(1024)],
                    dtype=np.int64)


def lifted_state(app, logical):
    if app.width > 14:
        raise ValueError("Dense checks are intentionally bounded to 14 physical qubits.")
    data = np.zeros(1 << app.width, dtype=np.complex128)
    data[physical_indices(app)] = logical
    return Statevector(data)


def dense_native_checks(app, compact_states):
    if app.width > 14:
        return {
            "status": "PASS_BY_EXHAUSTIVE_PHASE_FREE_ISOMETRY",
            "dense_physical_simulation": False,
            "reason": "All 1024 active states and their clean workspace map are certified; no dense 25-qubit state is allocated.",
        }
    q = app.native_preparation
    dense = Statevector.from_instruction(q)
    ix = np.arange(1 << app.width, dtype=np.int64)
    flag_on = ((ix >> app.flag) & 1).astype(bool)
    work_mask = sum(1 << w for w in app.work_wires)
    dirty = (ix & work_mask) != 0
    rows = []
    for k in sorted(compact_states):
        expected = lifted_state(app, compact_states[k]).data
        error = float(np.max(abs(dense.data - expected)))
        leakage = float(np.sum(abs(dense.data[dirty])**2))
        if error > TOL or leakage > TOL:
            raise AssertionError("Full native statevector and certified compact model disagree.")
        rows.append({"iteration": k, "max_vector_difference": error,
                     "nonzero_workspace_probability": leakage})
        if k < max(compact_states):
            marked = dense.data.copy()
            marked[flag_on] *= -1
            dense = Statevector(marked).evolve(q.inverse())
            reflected = dense.data.copy()
            reflected[0] *= -1
            dense = Statevector(reflected).evolve(q)
            dense = Statevector(-dense.data)
    rng = np.random.default_rng(2026)
    probe = rng.normal(size=1024) + 1j * rng.normal(size=1024)
    probe /= np.linalg.norm(probe)
    observed = lifted_state(app, probe).evolve(q).data
    expected = lifted_state(app, apply_compact(app, probe)).data
    error = float(np.max(abs(observed - expected)))
    if error > TOL:
        raise AssertionError("Native preparation fails on a complex active superposition.")
    if 1 in compact_states:
        physical_iterate = Statevector.from_instruction(q).evolve(app.source_grover)
        target = lifted_state(app, compact_states[1]).data
        iterate_error = float(np.max(abs(physical_iterate.data - target)))
        if iterate_error > TOL:
            raise AssertionError("The exportable physical Grover iterate has incorrect phase or wiring.")
    else:
        iterate_error = None
    return {
        "status": "PASS", "dense_physical_simulation": True,
        "physical_qubits": app.width, "iterations": rows,
        "complex_superposition_seed": 2026,
        "complex_superposition_max_difference": error,
        "source_grover_vector_difference": iterate_error,
    }


def resource_row(app):
    root_cx = int(app.native_root.count_ops().get("cx", 0))
    marker_cx = int(app.native_marker.count_ops().get("cx", 0))
    total = int(app.native_preparation.count_ops().get("cx", 0))
    if total != 2 * root_cx + marker_cx:
        raise AssertionError("Module accounting does not match the compiled preparation.")
    return {
        "model": app.name, "label": NAMES[app.name],
        "common_data_bits": 6, "core_nominal_input_bits": len(app.core.inputs),
        "fixed_zero_input_bits": len(app.core.inputs) - 6,
        "core_qubits": app.core.circuit.num_qubits,
        "preparation_qubits": app.width,
        "arithmetic_calls_per_preparation": 2,
        "arithmetic_native_CNOT": root_cx, "flag_native_CNOT": marker_cx,
        "preparation_native_CNOT": total,
        "preparation_native_depth": app.native_preparation.depth(),
        "optimization_level": 0, "basis": "{rz,sx,x,cx}",
        "routing_included": False,
        "resource_scope": "Mean-encoding state-preparation block only",
    }


def result_row(app, probability):
    mean = Fraction(int(app.values.sum()), 64)
    signed_error = mean - REFERENCE_MEAN
    return {
        "model": app.name, "label": NAMES[app.name],
        "evaluation_domain": "uniform A=0..63",
        "number_of_radicands": 64,
        "reference_mean_fraction": str(REFERENCE_MEAN),
        "reference_mean": float(REFERENCE_MEAN),
        "arithmetic_mean_fraction": str(mean), "arithmetic_mean": float(mean),
        "signed_arithmetic_mean_error_fraction": str(signed_error),
        "absolute_arithmetic_mean_error": float(abs(signed_error)),
        "flag_probability_fraction": str(mean / 8),
        "flag_probability_simulated": probability,
        "mean_from_simulated_probability": 8 * probability,
        "simulation_roundoff": abs(8 * probability - float(mean)),
    }


def sampling_prediction(name, mean, shots):
    """Exact binomial moments of ideal flag readout, with no hardware noise."""
    mean = Fraction(mean)
    if shots <= 0:
        raise ValueError("Shot count must be positive.")
    probability = mean / 8
    bias = mean - REFERENCE_MEAN
    variance = 64 * probability * (1 - probability) / shots
    mse = bias**2 + variance
    return {
        "model": name, "shots": shots,
        "estimator": "8*K/N; K~Binomial(N,mean/8)",
        "expected_estimate": float(mean),
        "signed_arithmetic_bias": float(bias),
        "sampling_variance": float(variance),
        "sampling_standard_error": math.sqrt(float(variance)),
        "MSE_to_exact_mean_fraction": str(mse),
        "expected_MSE_to_exact_mean": float(mse),
        "RMSE_to_exact_mean": math.sqrt(float(mse)),
        "evaluation": "analytical ideal-measurement moments; no Monte Carlo or device noise",
    }
