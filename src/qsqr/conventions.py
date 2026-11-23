from qiskit import QuantumCircuit
from qiskit.quantum_info import Statevector, state_fidelity
import numpy as np
from .artifacts import save_csv,save_json
from .circuits import boolean6,sajadimanesh,classical_basis
from .resources import logical
from .runtime import import_aer
from .reconstruction import mux9


def convention_study(out):
    rows=[]
    for convention in ["7t","4t-unitary","4t-dynamic"]:
        ds=[boolean6(and_convention=convention),mux9(convention=convention)]
        for n in [6,8]:
            ds += [sajadimanesh(n,True,allocation,convention)
                   for allocation in ["parallel","serial"]]
            ds.append(sajadimanesh(n,True,"parallel",convention,keep_final_carry=True))
        for d in ds:
            row=logical(d)
            row["AND_convention"]=convention
            rows.append(row)
    save_csv(out/"and_conventions.csv",rows)
    # Coherent phase-sensitive test for all input superpositions of the TT oracle.
    reference=boolean6(); tests=[]
    expected=np.zeros(1<<10,dtype=complex)
    for a in range(64):
        y,_=classical_basis(reference,a);expected[a+(y<<6)]=1/8
    for convention in ["7t","4t-unitary"]:
        d=boolean6(and_convention=convention)
        q=QuantumCircuit(10)
        q.h(range(6));q.compose(d.circuit,inplace=True)
        fidelity=float(state_fidelity(Statevector.from_instruction(q),expected))
        if fidelity<1-1e-10:raise AssertionError("Coherent AND convention changed phases")
        tests.append({"convention":convention,"coherent_uniform_state_fidelity":fidelity})
    # The dynamic circuit is tested with density-matrix averaging over measurement branches.
    aer=import_aer()
    d=boolean6(and_convention="4t-dynamic")
    # Compose with the actual classical register objects to preserve branch conditions.
    q=d.circuit.copy_empty_like();q.h(range(6));q.compose(d.circuit,inplace=True)
    q.save_density_matrix()
    sim=aer.AerSimulator(method="density_matrix",max_parallel_threads=1,max_memory_mb=2048)
    from qiskit import transpile
    compiled=transpile(q,sim,optimization_level=0)
    density=sim.run(compiled,shots=32,seed_simulator=42).result().data(0)["density_matrix"]
    fidelity=float(state_fidelity(density,expected))
    if fidelity<1-1e-9:raise AssertionError("Dynamic uncomputation lost coherence")
    tests.append({"convention":"4t-dynamic","coherent_uniform_state_fidelity":fidelity,
                  "validation":"density matrix averaged over measurement branches"})
    save_json(out/"and_convention_coherence.json",tests)
