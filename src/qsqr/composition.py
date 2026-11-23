from qiskit import QuantumCircuit
from .boolean import apply_cubes


def threshold_oracle(design, threshold):
    """|A>|0_work>|0_flag> -> |A>|0_work>|[q(A)<=threshold]>."""
    if not design.preserves_input or not design.metadata["unitary"]:
        raise ValueError("Requires an input-preserving unitary oracle")
    q=QuantumCircuit(design.circuit.num_qubits+1)
    q.compose(design.circuit,inplace=True)
    m=len(design.outputs)
    cubes=[tuple((value>>(m-1-j))&1 for j in range(m))
           for value in range(1<<m) if value<=threshold]
    apply_cubes(q,list(reversed(design.outputs)),q.num_qubits-1,cubes)
    q.compose(design.circuit.inverse(),inplace=True)
    return q
