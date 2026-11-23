"""Reconstruction checks and new, explicitly defined selection experiments.

Nothing in this module infers an author's historical implementation or missing
parameters from a numerical match. Revised experiments are fully specified.
"""
import math
import numpy as np
from qiskit import QuantumCircuit, qasm3, transpile
from .artifacts import save_csv, save_json
from .boolean import approx, exact, optimal_esop3_all
from .circuits import boolean6, classical_basis
from .reconstruction import mux9
from .resources import NATIVE, logical, mapped
from .topology import coupling


def manuscript_flow(design):
    """Reproduce both passes, including the final level-1 native cleanup.

    The explicit-SWAP pass has 87 CX and 29 SWAP; unrolling gives 174 CX.
    Final level-1 optimization removes two CX, giving the reported 172.
    A separate direct-native compile is a numerical cross-check.
    New comparisons use resources.mapped with level-zero unrolling so that
    every routing CX is auditable separately from final cleanup.
    """
    common=dict(coupling_map=coupling("brisbane"),optimization_level=1,
                seed_transpiler=42,qubits_initially_zero=False)
    native=transpile(design.circuit,basis_gates=NATIVE,**common)
    explicit=transpile(design.circuit,basis_gates=NATIVE+["swap"],**common)
    unrolled=transpile(explicit,basis_gates=NATIVE,optimization_level=0,
                       qubits_initially_zero=False)
    optimized=transpile(explicit,basis_gates=NATIVE,optimization_level=1,
                         seed_transpiler=42,qubits_initially_zero=False)
    return {"design":design.name,"native_mapped_CX":int(native.count_ops().get("cx",0)),
            "native_mapped_depth":native.depth(),
            "explicit_swap_pass_CX":int(explicit.count_ops().get("cx",0)),
            "explicit_swap_pass_SWAPS":int(explicit.count_ops().get("swap",0)),
            "same_swap_program_unrolled_CX":int(unrolled.count_ops().get("cx",0)),
            "same_swap_program_unrolled_depth":unrolled.depth(),
            "two_pass_final_optimized_CX":int(optimized.count_ops().get("cx",0)),
            "two_pass_final_optimized_depth":optimized.depth(),
            "post_unroll_CX_removed":int(unrolled.count_ops().get("cx",0)-optimized.count_ops().get("cx",0)),
            "flow":"explicit-SWAP level 1, then native level 1 without further routing; direct-native cross-check",
            "evidence_scope":"numerical compatibility; original source identity unverified"}


def selection_policies():
    """Exhaust all candidates under several NEW, transparent contracts."""
    predictions=np.array([[approx(a,tt) for a in range(64)] for tt in range(256)],dtype=int)
    errors=predictions-np.array([exact(a) for a in range(64)],dtype=int)
    _,costs=optimal_esop3_all()
    policies=[]
    squares=[a for a in range(64) if math.isqrt(a)**2==a]
    for name,anchors in [("uniform_unbiased",[]),("uniform_unbiased_zero_fixed",[0]),
                         ("uniform_unbiased_zero_one_fixed",[0,1]),
                         ("uniform_unbiased_all_perfect_squares_fixed",squares)]:
        eligible=[tt for tt in range(256) if errors[tt].sum()==0
                  and all(errors[tt,a]==0 for a in anchors)]
        minimum=min((costs[tt] for tt in eligible),default=None)
        winners=[tt for tt in eligible if abs(costs[tt]-minimum)<1e-9]
        policies.append({"policy":name,"anchors":anchors,"eligible_count":len(eligible),
                         "min_proxy":minimum,"selected_TTs":winners,
                         "historical_selection_reproduced":False,
                         "scope":"NEW contracts; zero/one anchoring is an additional assumption"})
    # E[e] is multi-affine in independent bit probabilities. Max |E[e]| over
    # [1/4,3/4]^6 is attained at a vertex. All weights below are exact integers
    # with a common denominator 4**6, so the bound is not a sampling estimate.
    weights=np.array([[math.prod(3 if ((a>>j)&1)==((corner>>j)&1) else 1
                                 for j in range(6))
                       for a in range(64)] for corner in range(64)],dtype=np.int64)
    assert np.all(weights.sum(axis=1)==4096)
    numerators=errors@weights.T
    worst=np.max(np.abs(numerators),axis=1)
    best=int(worst.min())
    robust=[]
    for tt in range(256):
        corner=int(np.argmax(np.abs(numerators[tt])))
        robust.append({"TT":tt,"uniform_MAE":float(np.abs(errors[tt]).mean()),
                       "uniform_bias":float(errors[tt].mean()),"proxy":costs[tt],
                       "box_worst_absolute_bias_numerator":int(worst[tt]),
                       "box_denominator":4096,"box_worst_absolute_bias":float(worst[tt]/4096),
                       "witness_probabilities_A0_to_A5":[.75 if corner>>j&1 else .25 for j in range(6)],
                       "minimax_selected":bool(worst[tt]==best),
                       "exact_outputs":int(np.sum(errors[tt]==0))})
    return policies,robust,{"family":"independent P(A_j=1) in [1/4,3/4], j=0..5",
                            "denominator":4096,"vertices":64,
                            "certification":"multi-affine expectation; absolute maximum at a box vertex",
                            "minimax_TTs":[tt for tt in range(256) if worst[tt]==best],
                            "TT198_worst_absolute_bias":float(worst[198]/4096),
                            "historical_parameters_recovered":False}


def modular_manuscript():
    d=boolean6();source=d.circuit
    q=QuantumCircuit(10,name="TT198_modular")
    for name,items in [("FIRST_STEP",source.data[:3]),
                       ("CAS_2",source.data[3:-4]),("CAS_3",source.data[-4:])]:
        block=QuantumCircuit(10,name=name)
        for item in items:
            block.append(item.operation,[source.find_bit(w).index for w in item.qubits])
        q.append(block.to_gate(),range(10))
    return q


def completion_study(out):
    d=boolean6();resources=logical(d);flow=manuscript_flow(d)
    checks={"source_CX":d.circuit.count_ops().get("cx",0)==15,
            "source_CCX":d.circuit.count_ops().get("ccx",0)==12,
            "source_X":d.circuit.count_ops().get("x",0)==10,
            "logical_CX":resources["native_cx"]==87,
            "logical_depth":resources["native_depth"]==125,
            "T_count":resources["T_count"]==84,
            "mapped_CX":flow["native_mapped_CX"]==172,
            "mapped_depth":flow["native_mapped_depth"]==191,
            "two_pass_mapped_CX":flow["two_pass_final_optimized_CX"]==172,
            "two_pass_mapped_depth":flow["two_pass_final_optimized_depth"]==191,
            "routing_SWAPS":flow["explicit_swap_pass_SWAPS"]==29}
    truth=[]
    for a in range(64):
        value,state=classical_basis(d,a)
        if value!=approx(a) or state&63!=a or state>>9:
            raise AssertionError("Reconstructed circuit failed truth/input/workspace check")
        new,newstate=classical_basis(mux9(),a)
        if new!=value or newstate&63!=a:raise AssertionError("MUX simplification changed semantics")
        truth.append({"A":a,"exact_root":exact(a),"TT198":value,"error":value-exact(a),
                      "input_preserved":True,"auxiliary_zero":True,"mux9_same_function":True})
    save_csv(out/"reconstructed_truth_table.csv",truth)
    save_json(out/"manuscript_reconstruction.json",{
        "reported_TT198_resource_checks":checks,"all_numerical_checks_pass":all(checks.values()),
        "full_64_input_verification":True,"author_original_source_recovered":False,
        "logical":resources,"manuscript_two_pass_flow_and_crosscheck":flow,
        "new_audited_same_routed_program":mapped(d,"brisbane",1,42),
        "interpretation":"Compatible executable reconstruction, not authentication of the historical file.",
        "exact_373_CNOT_reference_recovered":False})
    rows=[]
    for design in [boolean6(legacy_order=True),d,mux9(),mux9(convention="4t-unitary"),
                   mux9(convention="4t-dynamic"),mux9(exact_lsb=True)]:
        rows.append(logical(design))
    save_csv(out/"reconstruction_resources.csv",rows)
    policies,robust,certificate=selection_policies()
    save_json(out/"new_selection_contracts.json",policies)
    save_csv(out/"product_box_bias_all_256.csv",robust)
    save_json(out/"product_box_certificate.json",certificate)
    directory=out/"circuits";directory.mkdir(parents=True,exist_ok=True)
    (directory/"06_qsqr_tt198_full_modular.qasm").write_text(qasm3.dumps(modular_manuscript()))
    (directory/"06_qsqr_tt198_decomposed.qasm").write_text(qasm3.dumps(d.circuit))
    save_json(out/"completion_status.json",{
        "runtime_missing_inputs":[],"all_experimental_circuits_supplied":True,
        "historical_unknowns":["original author source files and exact 373-CNOT reference",
                               "three original nonuniform product distributions and selection details",
                               "original manually encoded graph file"],
        "replacement_protocol":"Fully specified new references, selection studies and frozen official topology",
        "TT198_reported_resource_matches":checks,
        "hardware_execution":False,"full_profile_execution_asserted":False})
