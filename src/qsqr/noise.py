from copy import deepcopy
import math
import os
import numpy as np
from qiskit import QuantumCircuit, ClassicalRegister, transpile
from .runtime import import_aer, fake_backend
from .metrics import wilson


def compact(circuit):
    active=sorted({circuit.find_bit(q).index for inst in circuit.data for q in inst.qubits})
    lookup={old:new for new,old in enumerate(active)}
    out=QuantumCircuit(len(active))
    for register in circuit.cregs:out.add_register(register)
    out.global_phase=circuit.global_phase
    for inst in circuit.data:
        out.append(inst.operation,[lookup[circuit.find_bit(q).index] for q in inst.qubits],
                   list(inst.clbits))
    return out,active


def remap_noise(model, active):
    from qiskit_aer.noise import NoiseModel
    lookup={physical:local for local,physical in enumerate(active)}
    payload=deepcopy(model.to_dict())
    errors=[]
    for error in payload.get("errors",[]):
        locations=error.get("gate_qubits")
        if locations is None:
            errors.append(error);continue
        selected=[[lookup[q] for q in qs] for qs in locations if all(q in lookup for q in qs)]
        if selected:
            error["gate_qubits"]=selected;errors.append(error)
    payload["errors"]=errors
    return NoiseModel.from_dict(payload)


def prepared_native(design, backend, seed=42, level=1):
    q=design.circuit.copy()
    output=ClassicalRegister(len(design.outputs),"result")
    offset=q.num_clbits;q.add_register(output)
    for bit,c in zip(design.outputs,output):q.measure(bit,c)
    native=transpile(q,backend=backend,optimization_level=level,seed_transpiler=seed,
                     qubits_initially_zero=False)
    initial=native.layout.initial_index_layout(filter_ancillas=True)
    return native,initial,offset


def noisy_case(design, a, expected, shots=4096, seed=42, backend_name="brisbane",
               prepared=None, ideal=False):
    if a not in design.domain:
        raise ValueError(f"Input {a} outside supported domain of {design.name}")
    aer=import_aer()
    from qiskit_aer.noise import NoiseModel
    backend=fake_backend(backend_name)
    native,initial,output_offset=prepared or prepared_native(design,backend,seed)
    q=native.copy_empty_like()
    for j,logical in enumerate(design.inputs):
        if (a>>j)&1:q.x(initial[logical])
    q.compose(native,inplace=True)
    small,active=compact(q)
    noise=None if ideal else remap_noise(NoiseModel.from_backend(backend),active)
    memory_mb=int(os.environ.get("QSQR_SIMULATOR_MEMORY_MB","2048"))
    sv_limit=int(os.environ.get("QSQR_STATEVECTOR_MAX_QUBITS","25"))
    sv_limit=min(sv_limit,int(math.log2(memory_mb*1024**2/64)))
    method="statevector" if small.num_qubits<=sv_limit else "matrix_product_state"
    sim=aer.AerSimulator(method=method,noise_model=noise,
                         max_parallel_threads=1,max_parallel_experiments=1,
                         max_memory_mb=memory_mb)
    counts=sim.run(small,shots=shots,seed_simulator=seed).result().get_counts()
    width=len(design.outputs);hist=np.zeros(1<<width,dtype=int)
    for key,value in counts.items():
        hist[(int(key.replace(" ",""),2)>>output_offset)&((1<<width)-1)]+=value
    exact_root=math.isqrt(a)
    p=hist/shots
    success=int(hist[expected])
    return {"design":design.name,"A":a,"backend":backend_name,
            "noise":"ideal" if ideal else "historical_backend_snapshot",
            "seed_simulator":seed,"shots":shots,"expected_approximate":expected,
            "exact_root":exact_root,"probability_intended_output":success/shots,
            "probability_exact_arithmetic":int(hist[exact_root])/shots,
            "intended_output_wilson_ci95":wilson(success,shots),
            "total_variation_to_intended_delta":1-success/shots,
            "hellinger_fidelity_to_intended_delta":success/shots,
            "hellinger_distance_to_intended_delta":math.sqrt(max(0.,1-math.sqrt(success/shots))),
            "noisy_MAE_to_exact_root":float(np.dot(p,abs(np.arange(len(p))-exact_root))),
            "counts_by_output":hist.tolist(),"compact_to_physical":active,
            "simulation_method":method,"simulator_memory_cap_mb":memory_mb,
            "state_preparation_noise_included":True,
            "native_program_depth":native.depth(),
            "native_program_operations":dict(native.count_ops()),
            "note":"No hardware execution; no simulated SWAP-to-fidelity inference."}
