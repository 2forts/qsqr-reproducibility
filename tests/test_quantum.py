from pathlib import Path
import numpy as np
import pytest
from qiskit import QuantumCircuit,transpile
from qiskit.quantum_info import Statevector,state_fidelity
from qsqr.circuits import boolean6,sajadimanesh,and_compute,and_uncompute,Design
from qsqr.resources import logical,mapped,ct_with_clean_mcx
from qsqr.runtime import import_aer


@pytest.mark.parametrize("convention",["7t","4t-unitary"])
def test_clean_and_phase_correct_for_all_inputs(convention):
    for a in range(4):
        q=QuantumCircuit(3)
        for j in range(2):
            if (a>>j)&1:q.x(j)
        and_compute(q,0,1,2,convention)
        v=Statevector.from_instruction(q).data
        expected=a+(4 if a==3 else 0)
        assert abs(v[expected]-1)<1e-12
        and_uncompute(q,0,1,2,convention)
        assert abs(Statevector.from_instruction(q).data[a]-1)<1e-12


@pytest.mark.parametrize("k",[3,4,5,6])
def test_clean_mcx_clifford_t_decomposition(k):
    source=QuantumCircuit(k+1);source.mcx(list(range(k)),k)
    q=ct_with_clean_mcx(source)
    q=transpile(q,basis_gates=["h","t","tdg","s","sdg","x","cx"],optimization_level=0)
    rng=np.random.default_rng(k)
    amplitudes=rng.normal(size=1<<(k+1))+1j*rng.normal(size=1<<(k+1))
    amplitudes/=np.linalg.norm(amplitudes)
    initial=np.zeros(1<<(k+2),dtype=complex);initial[:len(amplitudes)]=amplitudes
    reference=QuantumCircuit(k+2);reference.mcx(list(range(k)),k)
    state=Statevector(initial)
    assert state_fidelity(state.evolve(q),state.evolve(reference))>1-1e-10


def test_standard_and_four_t_counts_are_measured():
    assert logical(boolean6())["T_count"]==84
    assert logical(boolean6())["native_cx"]==87
    assert logical(boolean6(and_convention="4t-unitary"))["T_count"]==78
    assert logical(sajadimanesh(6,True,convention="4t-unitary"))["T_count"]==64
    assert logical(sajadimanesh(6,True,convention="4t-dynamic"))["T_count"]==32
    assert logical(sajadimanesh(6,True,convention="4t-unitary",
                              keep_final_carry=True))["T_count"]==72
    assert logical(sajadimanesh(6,True,convention="4t-dynamic",
                              keep_final_carry=True))["T_count"]==36


def test_existing_clean_workspace_is_reused_without_phase_errors():
    from qsqr.circuits import automatic,classical_basis
    for d in [boolean6(exact_lsb=True),automatic(),sajadimanesh(6,True,"serial")]:
        helper=d.metadata.get("mcx_clean_ancilla",9)
        ct=ct_with_clean_mcx(d.circuit,helper)
        assert ct.num_qubits==d.circuit.num_qubits
        source=QuantumCircuit(ct.num_qubits)
        source.h(d.inputs[:5] if len(d.domain)==32 else d.inputs)
        source.compose(ct,inplace=True)
        expected=np.zeros(1<<ct.num_qubits,dtype=complex)
        for a in d.domain:
            _,final=classical_basis(d,a)
            expected[final]=1/np.sqrt(len(d.domain))
        assert state_fidelity(Statevector.from_instruction(source),expected)>1-1e-9
        assert logical(d)["ct_additional_clean_ancillas"]==0


def test_compiled_published_oracles_keep_unknown_inputs_and_phases():
    from qsqr.circuits import munoz,classical_basis
    from qsqr.resources import NATIVE
    for d in [sajadimanesh(6,False),munoz(6)]:
        compiled=transpile(d.circuit,basis_gates=NATIVE,optimization_level=1,
                           qubits_initially_zero=False,seed_transpiler=42)
        prepared=QuantumCircuit(compiled.num_qubits);prepared.h(d.inputs[:5])
        prepared.compose(compiled,inplace=True)
        expected=np.zeros(1<<compiled.num_qubits,dtype=complex)
        for a in d.domain:
            _,state=classical_basis(d,a);expected[state]=1/np.sqrt(len(d.domain))
        assert state_fidelity(Statevector.from_instruction(prepared),expected)>1-1e-9


def test_routing_swap_audit_same_circuit():
    r=mapped(boolean6(),"line",1,42)
    assert r["mapped_cx"]>=87
    assert r["routed_swaps"]>0
    assert r["active_physical_qubits"]<=36


def test_noise_ideal_measurement_layout_and_distinct_arithmetic_success():
    from qsqr.noise import noisy_case
    d=boolean6()
    r=noisy_case(d,2,0,shots=16,ideal=True)
    assert r["counts_by_output"][0]==16
    assert r["probability_intended_output"]==1
    assert r["probability_exact_arithmetic"]==0


def test_noise_remapping_preserves_physical_errors():
    import_aer()
    from qiskit_aer.noise import NoiseModel,depolarizing_error,ReadoutError
    from qsqr.noise import remap_noise
    m=NoiseModel();m.add_quantum_error(depolarizing_error(.02,2),["cx"],[7,11])
    m.add_readout_error(ReadoutError([[.9,.1],[.2,.8]]),[11])
    compact=remap_noise(m,[7,11])
    errors=compact.to_dict()["errors"]
    assert any(e.get("gate_qubits")==[(0,1)] or e.get("gate_qubits")==[[0,1]] for e in errors)
    assert any(e.get("gate_qubits")==[(1,)] or e.get("gate_qubits")==[[1]] for e in errors)


def test_dynamic_uncomputation_preserves_coherence(tmp_path):
    from qsqr.conventions import convention_study
    convention_study(tmp_path)
    import json
    r=json.loads((tmp_path/"and_convention_coherence.json").read_text())
    assert all(v["coherent_uniform_state_fidelity"]>1-1e-9 for v in r)
