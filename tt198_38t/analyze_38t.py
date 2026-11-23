#!/usr/bin/env python3
"""Verify and compile the supplied 38-T diagram; all branch counts are explicit."""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import csv
import hashlib
import importlib.metadata
import itertools
import json
import os
from pathlib import Path
import sys

os.environ.setdefault("QISKIT_PARALLEL", "FALSE")
os.environ.setdefault("RAYON_NUM_THREADS", "1")

import numpy as np
from qiskit import QuantumCircuit, transpile, qasm3, qpy
from qiskit.circuit import Clbit
from qiskit.quantum_info import Operator
from circuit_38t import build, verify_boolean, expected_output, TRANSCRIPTION

NATIVE = ["rz", "sx", "x", "cx"]
CT = ["x", "h", "s", "sdg", "t", "tdg", "cx", "reset", "measure"]


def save_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix+".tmp")
    temp.write_text(json.dumps(value, indent=2)+"\n", encoding="utf-8")
    temp.replace(path)


def save_csv(path, rows):
    rows = list(rows)
    keys = list(dict.fromkeys(key for row in rows for key in row))
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, keys)
        writer.writeheader()
        for row in rows:
            writer.writerow({key:json.dumps(v,separators=(",",":")) if isinstance(v,(list,dict)) else v
                             for key,v in row.items()})


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def condition_bit_indices(circuit, condition, cmap):
    operand, value = condition
    bits = [operand] if isinstance(operand, Clbit) else list(operand)
    return [cmap[circuit.find_bit(b).index] for b in bits], int(value)


def stats_for_branch(circuit, outcome):
    """Gate counts and dependency depths for one classical branch.

    Measurements/resets have unit gate-layer weight and zero T-layer weight.
    Classical feed-forward has zero duration, but its dependency is preserved.
    Therefore neither depth is a wall-clock hardware duration.
    """
    counts = Counter()
    depth, tdepth = {}, {}
    active = set()
    def walk(circ, qmap, cmap):
        for inst in circ.data:
            name = inst.operation.name
            qs = [qmap[circ.find_bit(q).index] for q in inst.qubits]
            cs = [cmap[circ.find_bit(c).index] for c in inst.clbits]
            if name == "if_else":
                control, expected = condition_bit_indices(circ, inst.operation.condition, cmap)
                actual = sum(((outcome >> b)&1) << j for j,b in enumerate(control))
                for levels in [depth, tdepth]:
                    floor = max((levels.get(("c",b),0) for b in control), default=0)
                    for q in qs:
                        levels[("q",q)] = max(levels.get(("q",q),0), floor)
                chosen = 0 if actual == expected else 1
                if chosen < len(inst.operation.blocks):
                    walk(inst.operation.blocks[chosen], qs, cs)
                continue
            if name == "barrier":
                continue
            counts[name] += 1
            active.update(qs)
            wires = [("q",q) for q in qs]+[("c",c) for c in cs]
            for levels,weight in [(depth,1),(tdepth,int(name in ("t","tdg")))]:
                current = max((levels.get(w,0) for w in wires), default=0)+weight
                for wire in wires:
                    levels[wire] = current
    walk(circuit, list(range(circuit.num_qubits)), list(range(circuit.num_clbits)))
    return {"counts":dict(counts), "depth":max(depth.values(),default=0),
            "T_depth_dependency":max(tdepth.values(),default=0), "active":sorted(active)}


def all_branch_stats(circuit):
    assert circuit.num_clbits <= 4
    return [stats_for_branch(circuit, outcome) for outcome in range(1 << circuit.num_clbits)]


def clifford_t_preserving_control_flow(circuit):
    """Use level-0 elementary gate decompositions inside every branch.

    Qiskit 2.5.2's whole-circuit finite-basis translator rejects this dynamic
    circuit. Recursively expanding its unitary instructions preserves the
    actual measurements, conditions and classical dependencies.
    """
    out=circuit.copy_empty_like()
    out.global_phase=circuit.global_phase
    for inst in circuit.data:
        if inst.operation.name=="if_else":
            blocks=[clifford_t_preserving_control_flow(block) for block in inst.operation.blocks]
            out.append(inst.operation.replace_blocks(blocks),inst.qubits,inst.clbits)
        elif inst.operation.name in CT:
            out.append(inst.operation,inst.qubits,inst.clbits)
        else:
            temporary=QuantumCircuit(len(inst.qubits))
            temporary.append(inst.operation,list(range(len(inst.qubits))))
            expanded=transpile(temporary,basis_gates=CT,optimization_level=0,qubits_initially_zero=False)
            out.compose(expanded,qubits=inst.qubits,inplace=True)
    return out


def verify_quantum_channel(circuit):
    """Exact restricted Kraus operators on all 64 input basis columns.

    Verifies K_s = c_s U_TT198 for every measurement/reset branch, with c_s
    independent of the input and sum_s |c_s|^2=1. This verifies arbitrary
    superpositions and reference entanglement on the stated initialized space.
    """
    size = 1 << circuit.num_qubits
    indices = np.arange(size)
    initial = np.zeros((size,64),dtype=complex)
    initial[np.arange(64),np.arange(64)] = 1
    monomial_cache = {}
    def apply(matrix, gate, qs):
        key = (gate.name, tuple(qs))
        if key not in monomial_cache:
            unitary = Operator(gate).data
            selected = np.argmax(abs(unitary),axis=1)
            assert np.allclose(abs(unitary[np.arange(len(unitary)),selected]),1) or gate.name=="h"
            if gate.name=="h":
                monomial_cache[key] = None
            else:
                local = sum(((indices >> q)&1) << j for j,q in enumerate(qs))
                source = indices.copy()
                for j,q in enumerate(qs):
                    source = (source & ~(1 << q)) | (((selected[local] >> j)&1) << q)
                phase = unitary[local,selected[local]]
                monomial_cache[key] = source,phase
        cached = monomial_cache[key]
        if cached is None:
            bit = (indices >> qs[0])&1
            return (((1-2*bit)[:,None]*matrix)+matrix[indices^(1<<qs[0])])/np.sqrt(2)
        source,phase = cached
        return phase[:,None]*matrix[source]
    def project(matrix,q,value):
        result = matrix.copy()
        result[((indices >> q)&1)!=value] = 0
        return result
    def walk(circ, branches, qmap, cmap):
        for inst in circ.data:
            name = inst.operation.name
            qs = [qmap[circ.find_bit(q).index] for q in inst.qubits]
            cs = [cmap[circ.find_bit(c).index] for c in inst.clbits]
            if name in ("measure","reset"):
                new = []
                for history,matrix in branches:
                    for value in [0,1]:
                        result = project(matrix,qs[0],value)
                        if np.max(abs(result)) < 1e-13:
                            continue
                        updated = dict(history)
                        if name=="measure":
                            updated[cs[0]] = value
                        elif value:
                            result = result[indices^(1<<qs[0])]
                        new.append((updated,result))
                branches = new
            elif name=="if_else":
                control, expected = condition_bit_indices(circ,inst.operation.condition,cmap)
                new=[]
                for history,matrix in branches:
                    actual=sum(history[b]<<j for j,b in enumerate(control))
                    chosen=0 if actual==expected else 1
                    if chosen<len(inst.operation.blocks):
                        new.extend(walk(inst.operation.blocks[chosen],[(history,matrix)],qs,cs))
                    else:
                        new.append((history,matrix))
                branches=new
            elif name!="barrier":
                branches=[(history,apply(matrix,inst.operation,qs)) for history,matrix in branches]
        return branches
    branches=walk(circuit,[({},initial)],list(range(circuit.num_qubits)),list(range(circuit.num_clbits)))
    expected=np.zeros_like(initial)
    rows=np.array([a+(expected_output(a)<<6) for a in range(64)])
    expected[rows,np.arange(64)]=1
    report=[]
    for history,matrix in branches:
        coefficient=matrix[rows[0],0]
        residual=float(np.max(abs(matrix-coefficient*expected)))
        assert residual<1e-11
        report.append({"outcomes":history,"probability_for_any_input":float(abs(coefficient)**2),
                       "max_operator_residual":residual})
    assert len(branches)==16
    assert abs(sum(r["probability_for_any_input"] for r in report)-1)<1e-11
    return {"input_subspace_dimension":64,"quantum_wires":10,"measurement_branches":16,
            "verification":"Every restricted Kraus operator is an input-independent scalar times the TT198 isometry.",
            "covers_arbitrary_input_superpositions":True,"branches":report}


def setup_repo(root):
    sys.path.insert(0,str(Path(root)/"src"))
    from qsqr.circuits import boolean6
    from qsqr.topology import coupling
    return boolean6,coupling


def routing_job(payload):
    root,name,seed=payload
    boolean6,coupling=setup_repo(root)
    source=build() if name=="tt198_38t_image" else boolean6().circuit
    pre=transpile(source,basis_gates=NATIVE,optimization_level=0,qubits_initially_zero=False)
    graph=coupling("brisbane")
    routed=transpile(pre,basis_gates=NATIVE+["swap"],coupling_map=graph,optimization_level=1,
                     seed_transpiler=seed,qubits_initially_zero=False)
    final=transpile(routed,basis_gates=NATIVE,optimization_level=0,qubits_initially_zero=False)
    before,after=all_branch_stats(routed),all_branch_stats(final)
    for a,b in zip(before,after):
        assert b["counts"].get("cx",0)==a["counts"].get("cx",0)+3*a["counts"].get("swap",0)
        assert b["counts"].get("swap",0)==0
    swaps=[r["counts"].get("swap",0) for r in before]
    cx=[r["counts"].get("cx",0) for r in after]
    depths=[r["depth"] for r in after]
    return {"design":name,"topology":"brisbane","optimization_level":1,"seed":seed,
            "topology_node_count":graph.size(),"source_width":source.num_qubits,
            "routed_swaps":max(swaps),"mapped_cx":max(cx),"mapped_depth":max(depths),
            "active_physical_qubits":len(set(q for row in after for q in row["active"])),
            "routed_swaps_min_branch":min(swaps),"routed_swaps_mean_over_ideal_outcomes":float(np.mean(swaps)),
            "mapped_cx_min_branch":min(cx),"mapped_cx_mean_over_ideal_outcomes":float(np.mean(cx)),
            "mapped_depth_mean_over_ideal_outcomes":float(np.mean(depths)),
            "branch_routing_swaps":swaps,"branch_mapped_cx":cx,"branch_mapped_depth":depths,
            "branch_count":len(after),"initial_layout":str(routed.layout.initial_layout),
            "final_layout":str(routed.layout.final_layout),
            "accounting":"Maximum over outcome branches for each metric; mean/std over compiler seeds. Classical latency not modeled."}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root",type=Path,required=True)
    parser.add_argument("--output",type=Path,default=Path("results/tt198-38t"))
    parser.add_argument("--source-image",type=Path)
    parser.add_argument("--seeds",type=int,default=100)
    parser.add_argument("--jobs",type=int,default=2)
    args=parser.parse_args()
    root,out=args.repo_root.resolve(),args.output.resolve()
    out.mkdir(parents=True,exist_ok=True)
    boolean6,coupling=setup_repo(root)
    save_csv(out/"truth_table.csv",verify_boolean())
    save_json(out/"figure_transcription.json",[{"operation":op,"wires":list(wires),"image_x":x} for op,wires,x in TRANSCRIPTION])
    circuit=build()
    channel=verify_quantum_channel(circuit)
    save_json(out/"coherent_channel_verification.json",channel)
    print("PASS: all 64 arithmetic cases; all 16 Kraus branches on the complete initialized input subspace.",flush=True)
    with (out/"tt198_38t.qasm").open("w",encoding="utf-8") as stream:
        qasm3.dump(circuit,stream)
    with (out/"tt198_38t.qpy").open("wb") as stream:
        qpy.dump(circuit,stream)
    logical_rows=[]
    for name,q in [("tt198",boolean6().circuit),("tt198_38t_image",circuit)]:
        native=transpile(q,basis_gates=NATIVE,optimization_level=0,seed_transpiler=42,qubits_initially_zero=False)
        ct=clifford_t_preserving_control_flow(q)
        ns,ts=all_branch_stats(native),all_branch_stats(ct)
        cx=[s["counts"].get("cx",0) for s in ns]
        t=[s["counts"].get("t",0)+s["counts"].get("tdg",0) for s in ts]
        row={"design":name,"qubits":q.num_qubits,"native_cx":max(cx),"native_cx_min_branch":min(cx),
             "native_cx_mean_over_ideal_outcomes":float(np.mean(cx)),
             "native_depth":max(s["depth"] for s in ns),"T_count":max(t),
             "T_depth_dependency":max(s["T_depth_dependency"] for s in ts),
             "measurements":int(q.count_ops().get("measure",0)),"resets":int(q.count_ops().get("reset",0)),
             "native_counts_worst_branch":ns[int(np.argmax(cx))]["counts"],
             "CT_counts_worst_branch":max(ts,key=lambda s:s["counts"].get("cx",0))["counts"]}
        logical_rows.append(row)
        print("LOGICAL",row,flush=True)
    save_csv(out/"logical_resources.csv",logical_rows)
    assert logical_rows[0]["native_cx"]==87 and logical_rows[0]["T_count"]==84
    assert logical_rows[1]["native_cx"]==49 and logical_rows[1]["T_count"]==38
    fingerprint=hashlib.sha256(json.dumps({"analysis":digest(__file__),"circuit":digest(Path(__file__).with_name("circuit_38t.py")),
                                         "resources":digest(root/"src/qsqr/resources.py"),
                                         "versions":{p:importlib.metadata.version(p) for p in ["qiskit","numpy","qiskit-ibm-runtime"]}},sort_keys=True).encode()).hexdigest()
    cache=out/"routing_cache";cache.mkdir(exist_ok=True)
    manifest=cache/"manifest.json"
    if manifest.exists():
        assert json.loads(manifest.read_text())["fingerprint"]==fingerprint,"Use a new output directory after changing code."
    else:
        save_json(manifest,{"fingerprint":fingerprint})
    pending=[];rows=[]
    for name in ["tt198","tt198_38t_image"]:
        for seed in range(args.seeds):
            path=cache/f"{name}_{seed:03d}.json"
            if path.exists():
                rows.append(json.loads(path.read_text()))
            else:
                pending.append((str(root),name,seed))
    if pending:
        with ProcessPoolExecutor(max_workers=args.jobs) as executor:
            for row in executor.map(routing_job,pending,chunksize=1):
                rows.append(row);save_json(cache/f"{row['design']}_{row['seed']:03d}.json",row)
                if len(rows)%25==0 or len(rows)==2*args.seeds:
                    print(f"Routing {len(rows)}/{2*args.seeds}",flush=True)
    rows.sort(key=lambda row:(row["design"],row["seed"]))
    save_csv(out/"routing_raw.csv",rows)
    from qsqr.resources import routing_summaries
    summaries=routing_summaries(rows)
    save_csv(out/"routing_summary.csv",summaries)
    graph=coupling("brisbane")
    save_json(out/"provenance.json",{
        "source_image_sha256":digest(args.source_image) if args.source_image else None,
        "source_image":"3-module_decomposed_temp.png","diagram_wire_a1":"idle, retained in ten-wire interface",
        "logical_and":"RCCX(a,b,t); Sdg(t), target t initially zero, 4 T",
        "uncompute_prep_interpretation":"H(t); measure t; CZ(a,b) if outcome=1; reset(t)",
        "macro_definitions_supplied_in_image":False,
        "measurement_count":4,"conditional_CZ_count":4,"AND_compute_count":6,"ordinary_Toffoli_count":2,
        "native_basis":NATIVE,"logical_optimization_level":0,"routing_optimization_level":1,
        "routing_seeds":list(range(args.seeds)),"graph_nodes":graph.size(),"directed_graph_edges":sorted(graph.get_edges()),
        "versions":{p:importlib.metadata.version(p) for p in ["qiskit","numpy","qiskit-ibm-runtime"]},
        "counting":"Full branch bodies counted recursively; worst outcome branch per seed. Ideal-outcome means also supplied.",
        "duration_scope":"Gate-layer dependency depth; measurement/feed-forward physical latency is not modeled.",
        "source_sha256":{"analysis":digest(__file__),"circuit":digest(Path(__file__).with_name("circuit_38t.py"))},
        "hardware_executed":False,"noise_simulation_executed":False})
    print("SUMMARY",summaries,flush=True)
    print(out,flush=True)


if __name__=="__main__":
    main()
