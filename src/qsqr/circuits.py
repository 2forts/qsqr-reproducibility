"""Executable circuits. Architecture reconstructions are labelled as such."""
from dataclasses import dataclass, field
from functools import lru_cache
import json
from qiskit import QuantumCircuit
from qiskit.circuit.library import RCCXGate
from .boolean import exact, apply_cubes, esop, optimal_esop3_all, majority_table


@dataclass
class Design:
    name: str
    circuit: QuantumCircuit
    inputs: list[int]
    outputs: list[int]
    domain: list[int]
    clean: list[int] = field(default_factory=list)
    preserves_input: bool = True
    metadata: dict = field(default_factory=dict)


def nxc(q, control, target):
    q.x(control); q.cx(control, target); q.x(control)


def or2(q, a, b, target, inverse=False):
    block = QuantumCircuit(3)
    block.cx(0, 2); block.cx(1, 2); block.ccx(0, 1, 2)
    if inverse:
        block = block.inverse()
    q.compose(block, [a, b, target], inplace=True)


def and_compute(q, a, b, t, convention="7t"):
    if convention == "7t":
        q.ccx(a, b, t)
    else:
        q.append(RCCXGate(), [a, b, t]); q.sdg(t)


def and_uncompute(q, a, b, t, convention="7t"):
    if convention == "7t":
        q.ccx(a, b, t)
    elif convention == "4t-unitary":
        q.s(t); q.append(RCCXGate().inverse(), [a, b, t])
    elif convention == "4t-dynamic":
        from qiskit import ClassicalRegister
        bit = ClassicalRegister(1, f"and_measure_{q.num_clbits}")
        q.add_register(bit)
        q.h(t); q.measure(t, bit[0])
        with q.if_test((bit[0], 1)):
            q.cz(a, b)
        q.reset(t)
    else:
        raise ValueError(convention)


def upper_network(q, and_convention="7t", legacy_order=False):
    """Manuscript construction: 11 CCX, 14 CX, 8 X before the LSB."""
    or2(q, 5, 4, 8)
    q.x(5); q.x(4); and_compute(q, 5, 4, 6, and_convention); q.x(4); q.x(5)
    or2(q, 3, 2, 9)
    q.ccx(6, 9, 7)
    q.x(5); q.x(4); and_uncompute(q, 5, 4, 6, and_convention); q.x(4); q.x(5)
    or2(q, 3, 2, 9, inverse=True)
    inner,outer=(6,9) if legacy_order else (9,6)
    or2(q, 4, 3, inner)
    or2(q, inner, 2, outer)
    q.ccx(5, outer, 7)
    or2(q, inner, 2, outer, inverse=True)
    or2(q, 4, 3, inner, inverse=True)


def boolean6(tt=198, exact_lsb=False, and_convention="7t", legacy_order=False):
    q = QuantumCircuit(10)
    upper_network(q, and_convention,legacy_order)
    if exact_lsb:
        cubes = esop([exact(a) & 1 for a in range(64)])
        apply_cubes(q, list(reversed(range(6))), 6, cubes)
        name = "boolean_exact_q0"
    elif tt == 198:
        q.cx(7, 6); q.x(8); q.ccx(0, 8, 6); q.x(8)
        name = "tt198"
    else:
        cubes = optimal_esop3_all()[0][tt]
        apply_cubes(q, [8, 7, 0], 6, cubes)
        name = f"tt{tt:03d}"
    if and_convention != "7t":
        name += "_" + and_convention
    if legacy_order:name+="_legacy139"
    q.name = name
    return Design(name, q, list(range(6)), [6, 7, 8], list(range(64)), [9],
                  metadata={"kind": "manuscript_boolean_reconstruction",
                            "lsb": "exact" if exact_lsb else tt,
                            "mcx_clean_ancilla":9,
                            "unitary": and_convention != "4t-dynamic",
                            "and_convention": and_convention, "remainder": False,
                            "schedule":"legacy139" if legacy_order else "manuscript-compatible125",
                            "author_original_file":False,
                            "semantic_reference":({"family":"boolean6","tt":tt,
                                                   "exact_lsb":exact_lsb,"legacy_order":legacy_order}
                                                  if and_convention!="7t" else None)})


def automatic(n=6, method="fprm", pad_interface=True):
    m = (n + 1) // 2
    q = QuantumCircuit(n + m + (1 if n == 6 and pad_interface else 0))
    for j in range(m):
        values = [(exact(a) >> j) & 1 for a in range(1 << n)]
        cubes = (esop(values, optimise=n <= 6) if method == "fprm" else
                 [tuple((a >> (n - 1 - j)) & 1 for j in range(n))
                  for a, value in enumerate(values) if value])
        apply_cubes(q, list(reversed(range(n))), n + j, cubes)
    name = f"exact_{method}_{n}"
    if n==6 and not pad_interface:name+="_width9"
    q.name = name
    return Design(name, q, list(range(n)), list(range(n, n + m)),
                  list(range(1 << n)), list(range(n + m, q.num_qubits)),
                  metadata={"kind": "automatic_exact_boolean",
                            "synthesis": method, "unitary": True, "remainder": False})


def extended(names, tie=0):
    table, ceiling, totals = majority_table(tuple(names), tie=tie)
    q = QuantumCircuit(10); upper_network(q)
    controls = [8 if s == "Q2" else 7 if s == "Q1" else int(s[1:]) for s in names]
    apply_cubes(q, controls, 6, esop(table))
    name = "extended_" + "_".join(names) + f"_tie{tie}"
    return Design(name, q, list(range(6)), [6, 7, 8], list(range(64)), [9],
                  metadata={"kind": "feature_majority", "features": list(names),
                            "mcx_clean_ancilla":9,
                            "table": table, "optimal_exact_results": ceiling,
                            "cell_counts": totals, "unitary": True, "remainder": False})


def add_mod(q, a, b, control=None, inverse=False):
    """Ancilla-free modular addition through controlled increments.

    B is preserved; this is a transparent common arithmetic implementation,
    NOT the published paper's specialised Gidney/Cuccaro gate schedule.
    """
    block = QuantumCircuit(q.num_qubits)
    for i, source in enumerate(b):
        for j in range(len(a) - 1, i - 1, -1):
            controls = ([control] if control is not None else []) + [source] + a[i:j]
            block.mcx(controls, a[j])
    q.compose(block.inverse() if inverse else block, inplace=True)


def cas(q, a, b, control):
    # ~(~A + B) = A - B, with additions modulo 2**len(A).
    for x in a:
        q.cx(control, x)
    add_mod(q, a, b)
    for x in a:
        q.cx(control, x)


def approximate_qca(q, a, b, control, temps, convention):
    if len(temps) == 1:
        for x, y in zip(a, b):
            and_compute(q, control, y, temps[0], convention)
            q.cx(temps[0], x)
            and_uncompute(q, control, y, temps[0], convention)
    else:
        for y, t in zip(b, temps):
            and_compute(q, control, y, t, convention)
        for x, t in zip(a, temps):
            q.cx(t, x)
        for y, t in zip(b, temps):
            and_uncompute(q, control, y, t, convention)


def ripple_and_add(q, a, b, carries, convention, keep_final_carry=False):
    """Temporary-AND carry recurrence with optional literal carry-out accounting.

    c[i+1] = ((A[i] xor c[i]) AND (B[i] xor c[i])) xor c[i].
    Four T per clean AND compute; reverse or measurement/feed-forward cleanup.
    The benchmark default removes the unused carry-out. The literal variant
    is retained only to audit the paper's 4*n AND-compute accounting.
    """
    count=len(a) if keep_final_carry else len(a)-1
    carries = carries[:count]
    for i, (x, y, t) in enumerate(zip(a[:count], b[:count], carries)):
        if i:
            p = carries[i-1]
            q.cx(p, x); q.cx(p, y)
        and_compute(q, x, y, t, convention)
        if i:
            q.cx(carries[i-1], t)
    if not keep_final_carry:
        q.cx(b[-1],a[-1])
        if carries:q.cx(carries[-1],a[-1])
    for i in reversed(range(count)):
        x, y, t = a[i], b[i], carries[i]
        if i:
            q.cx(carries[i-1], t)
        and_uncompute(q, x, y, t, convention)
        q.cx(y, x)
        if i:
            q.cx(carries[i-1], x); q.cx(carries[i-1], y)


def sajadimanesh(n=6, approximate=True, allocation="parallel", convention="7t",
                keep_final_carry=False):
    if n < 4 or n % 2:
        raise ValueError("Published architecture requires even n >= 4")
    m = n // 2
    a = list(range(n)); b = list(range(n, n + m + 2)); ctrl = n + m + 2
    nt = (m + 2 if allocation == "parallel" else 1) if approximate else 0
    temps = list(range(ctrl + 1, ctrl + 1 + nt))
    q = QuantumCircuit(ctrl + 1 + nt)
    q.x(a[n-2]); q.x(b[0]); q.cx(a[n-2], a[n-1]); nxc(q, a[n-1], b[2])
    for k in range(2, m + 1):
        previous = a[n-1] if k == 2 else a[n-k+2]
        q.cx(previous, b[1]); nxc(q, previous, ctrl)
        if k >= 3:
            for j in range(k, 2, -1):
                q.swap(b[j], b[j-1])
            q.cx(b[1], previous)
        aa = a[n-2*k:n-k+2]; bb = b[:k+2]
        if approximate and k >= 3:
            # Fig. 5: control-CX layers cancel algebraically; retain them.
            for x in aa: q.cx(ctrl, x)
            for x, y in zip(aa, bb): q.cx(y, x)
            for x in aa: q.cx(ctrl, x)
        else:
            if approximate and allocation == "parallel":
                for x in aa: q.cx(ctrl, x)
                ripple_and_add(q, aa, bb, temps, convention,keep_final_carry)
                for x in aa: q.cx(ctrl, x)
            else:
                cas(q, aa, bb, ctrl)
        nxc(q, aa[-1], b[k+1]); nxc(q, ctrl, b[1]); q.cx(b[2], ctrl)
    nxc(q, a[m+1], ctrl); q.x(ctrl)
    if approximate:
        approximate_qca(q, a[:m+2], b[:m+2], ctrl, temps, convention)
    else:
        add_mod(q, a[:m+2], b[:m+2], ctrl)
    q.x(ctrl); q.x(b[0])
    for j in range(m+1, 2, -1):
        q.swap(b[j], b[j-1])
    q.cx(b[2], ctrl)
    name = f"sajad_{'approx' if approximate else 'exact'}_{n}_{allocation}_{convention}"
    if keep_final_carry:name+="_literal_carryout"
    q.name = name
    return Design(name, q, a, b[2:m+2], list(range(1 << (n-1))),
                  [ctrl, b[0], b[1], *temps], False,
                  {"kind": "published_architecture_reimplementation",
                   "source": "10.1109/ACCESS.2024.3455997, Fig.4--6",
                   "gate_level_reproduction": False,
                   "arithmetic": "ancilla-free controlled increments",
                   "first_cas": ("temporary-AND ripple" if approximate and allocation == "parallel"
                                 else "controlled increments"),
                   "unused_carry_out_retained": keep_final_carry,
                   "mcx_clean_ancilla":temps[0] if approximate else None,
                   "unitary": convention != "4t-dynamic", "remainder": True,
                   "remainder_bits": a, "allocation": allocation,
                   "and_convention": convention,
                   "semantic_reference":({"family":"sajad","n":n,"approximate":approximate,
                                          "allocation":allocation,"keep_final_carry":keep_final_carry}
                                         if convention!="7t" else None)})


def munoz(n=6):
    if n < 4 or n % 2:
        raise ValueError("Even n >= 4 required")
    m = n // 2
    r = list(range(n)); f = list(range(n, 2*n)); z = 2*n
    q = QuantumCircuit(2*n+1)
    q.x(f[0]); q.x(r[-2]); q.cx(r[-2], r[-1])
    q.cx(r[-1], f[1]); nxc(q, r[-1], z); nxc(q, r[-1], f[2])
    cas(q, r[-4:], f[:4], z)
    for i in range(2, m):
        nxc(q, z, f[1]); q.cx(f[2], z)
        q.cx(r[-1], f[1]); nxc(q, r[-1], z); nxc(q, r[-1], f[i+1])
        for j in range(i+1, 2, -1):
            q.swap(f[j], f[j-1])
        cas(q, r[-(2*i+2):], f[:2*i+2], z)
    nxc(q, z, f[1]); q.cx(f[2], z)
    nxc(q, r[-1], z); nxc(q, r[-1], f[m+1]); q.x(z)
    add_mod(q, r, f, z)
    q.x(z)
    for j in range(m+1, 2, -1):
        q.swap(f[j], f[j-1])
    q.cx(f[2], z); q.x(f[0])
    q.name = f"munoz_exact_{n}"
    return Design(q.name, q, r, f[2:m+2], list(range(1 << (n-1))),
                  [z, f[0], f[1], *f[m+2:]], False,
                  {"kind": "published_architecture_reimplementation",
                   "source": "arXiv:1712.08254v3, Sections 3.1--3.3",
                   "gate_level_reproduction": False, "unitary": True,
                   "arithmetic": "ancilla-free controlled increments",
                   "remainder": True, "remainder_bits": r})


def preserving_wrapper(core, n_input=6, return_remainder=False):
    if not core.metadata["unitary"]:
        raise ValueError("Coherent wrapper requires the unitary core variant")
    m = (n_input+1)//2
    extra = n_input if return_remainder else 0
    offset = n_input + m + extra
    q = QuantumCircuit(offset + core.circuit.num_qubits)
    for j in range(n_input):
        q.cx(j, offset + core.inputs[j])
    q.compose(core.circuit, list(range(offset, q.num_qubits)), inplace=True)
    for j in range(m):
        q.cx(offset + core.outputs[j], n_input+j)
    if return_remainder:
        for j in range(n_input):
            q.cx(offset+core.inputs[j], n_input+m+j)
    q.compose(core.circuit.inverse(), list(range(offset, q.num_qubits)), inplace=True)
    for j in range(n_input):
        q.cx(j, offset + core.inputs[j])
    q.name = core.name + ("_preserved_remainder" if return_remainder else "_preserved")
    domain = list(range(min(1 << n_input, max(core.domain)+1)))
    return Design(q.name, q, list(range(n_input)), list(range(n_input,n_input+m)),
                  domain, list(range(offset,q.num_qubits)), True,
                  {**core.metadata,
                   "mcx_clean_ancilla":(offset+core.metadata["mcx_clean_ancilla"]
                                        if core.metadata.get("mcx_clean_ancilla") is not None else None),
                   "interface": "compute-copy-uncompute",
                   "remainder": return_remainder})


def classical_basis(design, a):
    """Exact reversible-basis emulator: independent of amplitude simulators."""
    reference=design.metadata.get("semantic_reference")
    if reference:
        return classical_basis(_semantic_design(json.dumps(reference,sort_keys=True)),a)
    state = sum(((a >> j) & 1) << q for j, q in enumerate(design.inputs))
    for inst in design.circuit.data:
        name = inst.operation.name
        bits = [design.circuit.find_bit(q).index for q in inst.qubits]
        if name == "x":
            state ^= 1 << bits[0]
        elif name in ("cx", "ccx", "mcx") or name.startswith("mcx"):
            if all((state >> b) & 1 for b in bits[:-1]):
                state ^= 1 << bits[-1]
        elif name == "swap":
            if ((state >> bits[0]) ^ (state >> bits[1])) & 1:
                state ^= (1 << bits[0]) | (1 << bits[1])
        elif name == "barrier":
            pass
        else:
            if not design.metadata.get("unitary",True):
                raise ValueError("Dynamic circuits require a declared classical counterpart, not the basis emulator")
            if design.circuit.num_qubits>24:
                raise ValueError("Amplitude fallback limited to 24 qubits; provide a Toffoli-level author circuit")
            from qiskit.quantum_info import Statevector
            prepared=QuantumCircuit(design.circuit.num_qubits)
            for j,q in enumerate(design.inputs):
                if (a>>j)&1:prepared.x(q)
            prepared.compose(design.circuit,inplace=True)
            vector=Statevector.from_instruction(prepared).data
            import numpy as np
            state=int(np.argmax(abs(vector)))
            if abs(vector[state])**2<1-1e-8:
                raise ValueError("Circuit is not a deterministic basis-state arithmetic oracle")
            break
    value = sum(((state >> q) & 1) << j for j, q in enumerate(design.outputs))
    return value, state


@lru_cache(None)
def _semantic_design(key):
    """Validated seven-T mathematical counterpart for four-T/dynamic models."""
    reference=json.loads(key)
    family=reference.pop("family")
    if family=="boolean6":return boolean6(**reference)
    if family=="sajad":return sajadimanesh(**reference)
    if family=="mux9":
        from .reconstruction import mux9
        return mux9(**reference)
    raise ValueError(f"Unknown declared semantic reference: {family}")


def designs(include_wrappers=True):
    ds = [boolean6(), boolean6(exact_lsb=True), automatic(method="fprm"),
          automatic(method="lut"), boolean6(0), boolean6(255), boolean6(170)]
    for extra in [("A1",), ("A1","A2"), ("A1","A2","A3")]:
        ds.append(extended(("Q2","Q1","A0",*extra)))
    for n in [6, 8]:
        for approx in [False, True]:
            allocations = ["parallel", "serial"] if approx else ["parallel"]
            for allocation in allocations:
                core = sajadimanesh(n, approx, allocation)
                ds.append(core)
                if include_wrappers:
                    ds.append(preserving_wrapper(core))
        ds.append(munoz(n))
    from .reconstruction import completion_designs
    return ds+completion_designs()
