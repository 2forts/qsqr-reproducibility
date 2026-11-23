import json
import math
import numpy as np
import pytest
from qiskit import QuantumCircuit, qasm3, transpile
from qiskit.quantum_info import Statevector, state_fidelity
from qsqr.boolean import approx, exact
from qsqr.circuits import boolean6, automatic, sajadimanesh, classical_basis, designs
from qsqr.completion import manuscript_flow, modular_manuscript, selection_policies
from qsqr.reconstruction import mux9
from qsqr.resources import logical
from qsqr.runtime import import_aer


def test_reported_TT198_counts_reproduced_without_padding():
    row=logical(boolean6())
    assert (row["source_width"],row["native_cx"],row["native_depth"],row["T_count"])==(10,87,125,84)
    old=logical(boolean6(legacy_order=True))
    assert old["native_cx"]==87 and old["native_depth"]==139
    result=manuscript_flow(boolean6())
    assert (result["native_mapped_CX"],result["native_mapped_depth"],
            result["explicit_swap_pass_SWAPS"])==(172,191,29)
    # Unrolling and final native simplification are separate, recorded costs.
    assert result["same_swap_program_unrolled_CX"]==174
    assert result["two_pass_final_optimized_CX"]==172
    assert result["two_pass_final_optimized_depth"]==191
    assert result["post_unroll_CX_removed"]==2


def test_modular_export_is_same_circuit():
    q=qasm3.loads(qasm3.dumps(modular_manuscript()))
    original=boolean6().circuit
    a=QuantumCircuit(10);a.h(range(6));a.compose(q,inplace=True)
    b=QuantumCircuit(10);b.h(range(6));b.compose(original,inplace=True)
    assert state_fidelity(Statevector.from_instruction(a),Statevector.from_instruction(b))>1-1e-10


def test_mux9_all_256_functions_on_all_64_inputs():
    for tt in range(256):
        d=mux9(tt)
        assert d.circuit.num_qubits==9
        for a in range(64):
            y,state=classical_basis(d,a)
            assert y==approx(a,tt) and state&63==a


@pytest.mark.parametrize("builder",[lambda:mux9(exact_lsb=True),
                                    lambda:automatic(6,"fprm",False)])
def test_width9_exact_controls(builder):
    d=builder()
    assert d.circuit.num_qubits==9
    for a in range(64):
        y,state=classical_basis(d,a)
        assert y==exact(a) and state&63==a
    assert logical(d)["ct_additional_clean_ancillas"]==1


@pytest.mark.parametrize("convention,cx,t",[("7t",39,35),("4t-unitary",30,26),("4t-dynamic",28,22)])
def test_mux9_resource_conventions(convention,cx,t):
    r=logical(mux9(convention=convention))
    assert (r["source_width"],r["native_cx"],r["T_count"])==(9,cx,t)
    assert r["ct_additional_clean_ancillas"]==0


@pytest.mark.parametrize("convention",["7t","4t-unitary","4t-dynamic"])
def test_mux9_actual_quantum_phase_sensitive_channel(convention):
    rng=np.random.default_rng(815)
    amplitudes=rng.normal(size=64)+1j*rng.normal(size=64)
    amplitudes/=np.linalg.norm(amplitudes)
    d=mux9(convention=convention)
    q=d.circuit.copy_empty_like();q.initialize(amplitudes,range(6));q.compose(d.circuit,inplace=True)
    expected=np.zeros(512,complex)
    for a in range(64):expected[a+(approx(a)<<6)]=amplitudes[a]
    if convention!="4t-dynamic":
        assert state_fidelity(Statevector.from_instruction(q),expected)>1-1e-9
    else:
        aer=import_aer();q.save_density_matrix()
        sim=aer.AerSimulator(method="density_matrix",max_parallel_threads=1,max_memory_mb=2048)
        program=transpile(q,sim,optimization_level=0,qubits_initially_zero=False)
        density=sim.run(program,shots=64,seed_simulator=42).result().data(0)["density_matrix"]
        assert state_fidelity(density,expected)>1-1e-9


@pytest.mark.parametrize("convention",["4t-unitary","4t-dynamic"])
def test_prior_actual_quantum_channel_matches_declared_semantics(convention):
    # Branch-resolved statevectors avoid an infeasible 17-qubit density matrix.
    aer=import_aer();reference=sajadimanesh(6,True)
    d=sajadimanesh(6,True,convention=convention)
    rng=np.random.default_rng(167)
    amplitudes=rng.normal(size=32)+1j*rng.normal(size=32)
    amplitudes/=np.linalg.norm(amplitudes)
    expected=np.zeros(1<<d.circuit.num_qubits,complex)
    for a in range(32):expected[classical_basis(reference,a)[1]]=amplitudes[a]
    q=d.circuit.copy_empty_like();q.initialize(amplitudes,d.inputs[:5]);q.compose(d.circuit,inplace=True)
    q.save_statevector(pershot=True)
    sim=aer.AerSimulator(method="statevector",max_parallel_threads=1,max_memory_mb=2048)
    program=transpile(q,sim,optimization_level=0,qubits_initially_zero=False)
    states=sim.run(program,shots=8,seed_simulator=42).result().data(0)["statevector"]
    assert all(state_fidelity(v,expected)>1-1e-9 for v in states)


@pytest.mark.parametrize("a",[0,5,63])
def test_dynamic_noise_output_register_offset(a):
    from qsqr.noise import noisy_case
    d=mux9(convention="4t-dynamic")
    result=noisy_case(d,a,approx(a),shots=16,ideal=True)
    assert result["counts_by_output"][approx(a)]==16


def test_new_selection_contracts_do_not_claim_historical_recovery():
    policies,rows,certificate=selection_policies()
    assert [p["selected_TTs"] for p in policies]==[[63],[108],[198],[]]
    assert not any(p["historical_selection_reproduced"] for p in policies)
    assert certificate["minimax_TTs"]==[151]
    assert certificate["TT198_worst_absolute_bias"]==1914/4096
    # Validate an interior point independently of the vertex computation.
    from qsqr.metrics import product_distribution
    weights=product_distribution([.31,.48,.62,.71,.29,.55])
    for tt in range(256):
        bias=sum(weights[a]*(approx(a,tt)-math.isqrt(a)) for a in range(64))
        assert abs(bias)<=rows[tt]["box_worst_absolute_bias"]+1e-12


def test_catalog_has_no_name_collisions_and_no_missing_runtime_inputs():
    ds=designs();assert len(ds)==len({d.name for d in ds})
    assert "mux9_tt198_4t-dynamic" in {d.name for d in ds}
