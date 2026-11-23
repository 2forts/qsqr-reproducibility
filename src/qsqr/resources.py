import copy
import numpy as np
from qiskit import QuantumCircuit, transpile
from qiskit.synthesis.multi_controlled import synth_mcx_1_clean_kg24
from .topology import coupling

NATIVE = ["rz","sx","x","cx"]
CLIFFORD_T = ["x","h","s","sdg","t","tdg","cx","reset","measure"]


def worst_path_dynamic(circuit):
    """For resource accounting only; never use this circuit for simulation."""
    if not any(i.operation.name=="if_else" for i in circuit.data):
        return circuit,False
    out=QuantumCircuit(circuit.num_qubits,circuit.num_clbits)
    for inst in circuit.data:
        qs=[circuit.find_bit(q).index for q in inst.qubits]
        cs=[circuit.find_bit(c).index for c in inst.clbits]
        if inst.operation.name=="if_else":
            block=inst.operation.blocks[0]
            flattened,_=worst_path_dynamic(block)
            out.compose(flattened,qs,cs,inplace=True)
        else:
            out.append(inst.operation,qs,cs)
    return out,True


def ct_with_clean_mcx(circuit, clean_ancilla=None):
    needs = any(len(inst.qubits)>3 and inst.operation.name.startswith("mcx")
                for inst in circuit.data)
    if not needs:
        return circuit
    extra=clean_ancilla is None
    helper=circuit.num_qubits if extra else clean_ancilla
    out = QuantumCircuit(circuit.num_qubits+int(extra), circuit.num_clbits)
    out.global_phase=circuit.global_phase
    for inst in circuit.data:
        qs = [circuit.find_bit(q).index for q in inst.qubits]
        cs = [circuit.find_bit(c).index for c in inst.clbits]
        if len(qs)>3 and inst.operation.name.startswith("mcx"):
            if helper in qs:raise ValueError("Certified clean helper is also a live MCX operand")
            block = synth_mcx_1_clean_kg24(len(qs)-1)
            out.compose(block, qs+[helper], inplace=True)
        else:
            out.append(inst.operation,qs,cs)
    return out


def t_depth(circuit):
    """Weighted dependency depth, without Clifford/T circuit resynthesis."""
    levels = {q: 0 for q in circuit.qubits}
    levels.update({c: 0 for c in circuit.clbits})
    for inst in circuit.data:
        wires = list(inst.qubits)+list(inst.clbits)
        if not wires: continue
        current = max(levels[w] for w in wires)
        current += inst.operation.name in ("t","tdg")
        for w in wires: levels[w] = current
    return int(max(levels.values(),default=0))


def logical(design, level=0):
    original = design.circuit
    q,dynamic = worst_path_dynamic(original)
    native = transpile(q,basis_gates=NATIVE,optimization_level=level,seed_transpiler=42,
                       qubits_initially_zero=False)
    helper=design.metadata.get("mcx_clean_ancilla")
    if helper is None:
        active={q.find_bit(w).index for inst in q.data for w in inst.qubits}
        unused=[w for w in design.clean if w not in active]
        helper=unused[0] if unused else None
    ct_source = ct_with_clean_mcx(q,helper)
    ct = transpile(ct_source,basis_gates=CLIFFORD_T,optimization_level=0,
                   qubits_initially_zero=False)
    ops = ct.count_ops()
    return {"design": design.name, "optimization_level": level,
            "source_width": q.num_qubits, "source_ops": dict(q.count_ops()),
            "native_cx": int(native.count_ops().get("cx",0)),
            "native_depth": native.depth(),
            "ct_width": ct.num_qubits,
            "ct_additional_clean_ancillas": ct.num_qubits-q.num_qubits,
            "T_count": int(ops.get("t",0)+ops.get("tdg",0)),
            "T_depth_dependency": t_depth(ct),
            "ct_ops": dict(ops),
            "dynamic_accounting": ("static worst correction path, not expected shot cost"
                                   if dynamic else "not applicable"),
            "measurement_count":int(original.count_ops().get("measure",0)),
            "metadata": design.metadata}


def mapped(design, topology, level, seed, synthetic_size=36):
    # Decompose algorithmic SWAPs first: every explicit SWAP below is ROUTING.
    pre = transpile(design.circuit,basis_gates=NATIVE,optimization_level=0,
                    qubits_initially_zero=False)
    graph = coupling(topology, synthetic_size)
    if design.circuit.num_qubits>graph.size():
        raise ValueError("Circuit exceeds the fixed target topology; use a larger common target for ALL designs")
    logical_peer = transpile(pre,basis_gates=NATIVE,optimization_level=level,
                             seed_transpiler=seed,qubits_initially_zero=False)
    routed = transpile(pre,basis_gates=NATIVE+["swap"],coupling_map=graph,
                       optimization_level=level,seed_transpiler=seed,qubits_initially_zero=False)
    final = transpile(routed,basis_gates=NATIVE,optimization_level=0,qubits_initially_zero=False)
    swaps = int(routed.count_ops().get("swap",0))
    assert final.count_ops().get("cx",0) == routed.count_ops().get("cx",0)+3*swaps
    return {"design": design.name,"topology":topology,
            "topology_node_count":graph.size(),
            "optimization_level":level,"seed":seed,
            "source_width":design.circuit.num_qubits,
            "logical_cx":int(logical_peer.count_ops().get("cx",0)),
            "logical_depth":logical_peer.depth(),
            "routed_swaps":swaps,
            "mapped_cx":int(final.count_ops().get("cx",0)),
            "mapped_depth":final.depth(),
            "active_physical_qubits":len({routed.find_bit(q).index
                                         for inst in routed.data for q in inst.qubits}),
            "initial_layout":str(routed.layout.initial_layout),
            "final_layout":str(routed.layout.final_layout),
            "routing_audit":"same routed circuit unrolled at level 0; no second routing"}


def routing_summaries(rows):
    from collections import defaultdict
    groups = defaultdict(list)
    for row in rows:
        groups[(row["design"],row["topology"],row["optimization_level"])].append(row)
    result = []
    for (design,topology,level), group in groups.items():
        row = {"design":design,"topology":topology,"optimization_level":level,
               "n_seeds":len(group)}
        for key in ["mapped_cx","mapped_depth","routed_swaps","active_physical_qubits"]:
            values = np.array([r[key] for r in group],dtype=float)
            for name,value in [("mean",values.mean()),("median",np.median(values)),
                               ("std",values.std(ddof=1) if len(values)>1 else None),
                               ("min",values.min()),("max",values.max()),
                               ("p05",np.quantile(values,.05)),("p95",np.quantile(values,.95))]:
                row[f"{key}_{name}"] = float(value) if value is not None else None
        result.append(row)
    return result


def paired_comparisons(rows, reference="tt198"):
    from collections import defaultdict
    groups = defaultdict(dict)
    for row in rows:
        groups[(row["topology"],row["optimization_level"],row["seed"])][row["design"]] = row
    pairs = defaultdict(list)
    for (topology,level,seed), values in groups.items():
        if reference not in values: continue
        for design,row in values.items():
            if design==reference: continue
            for metric in ["mapped_cx","mapped_depth","routed_swaps"]:
                pairs[(topology,level,design,metric)].append(
                    values[reference][metric]-row[metric])
    result=[]; rng=np.random.default_rng(20261108)
    for (topology,level,design,metric), differences in pairs.items():
        a=np.array(differences,dtype=float)
        boot=rng.choice(a,(2000,len(a)),replace=True).mean(axis=1) if len(a)>1 else None
        result.append({"reference":reference,"other":design,"topology":topology,
                       "optimization_level":level,"metric":metric,"n_pairs":len(a),
                       "mean_reference_minus_other":float(a.mean()),
                       "bootstrap_mean_ci95":(np.quantile(boot,[.025,.975]).tolist()
                                               if boot is not None else None),
                       "interval_status":"computed" if boot is not None else "insufficient seeds",
                       "reference_win_rate":float((a<0).mean()),
                       "ci_scope":"descriptive seed variability; configurations fixed"})
    return result
