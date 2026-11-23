"""Complete executable definitions, with historical provenance kept explicit."""
from qiskit import QuantumCircuit
from .boolean import apply_cubes,esop,exact,optimal_esop3_all
from .circuits import Design,and_compute,and_uncompute,boolean6,sajadimanesh,automatic


def mux9(tt=198, exact_lsb=False, convention="7t"):
    """Ancilla-free six-bit oracle; Q1 = mux(A4, A5, A3 OR A2).

    A4=0 selects A3 OR A2; A4=1 selects A5. Q0 is temporary workspace
    and is restored to zero before the selected LSB is computed.
    """
    q=QuantumCircuit(9)
    # Q2 = A5 XOR ((NOT A5) AND A4). The AND target is clean.
    q.x(5);and_compute(q,5,4,8,convention);q.x(5);q.cx(5,8)
    # Clean temporary C = A3 OR A2, using Q0.
    and_compute(q,3,2,6,convention);q.cx(3,6);q.cx(2,6)
    # Q1 = C XOR (A4 AND (A5 XOR C)).
    q.cx(6,7);q.cx(5,6);q.ccx(4,6,7);q.cx(5,6)
    # Restore temporary Q0. This region also permits measurement cleanup.
    q.cx(2,6);q.cx(3,6);and_uncompute(q,3,2,6,convention)
    if exact_lsb:
        apply_cubes(q,list(reversed(range(6))),6,
                    esop([exact(a)&1 for a in range(64)]))
        name="mux9_exact_q0"
    elif tt==198:
        q.cx(7,6);q.x(8);q.ccx(0,8,6);q.x(8)
        name="mux9_tt198"
    else:
        apply_cubes(q,[8,7,0],6,optimal_esop3_all()[0][tt])
        name=f"mux9_tt{tt:03d}"
    if convention!="7t":name+="_"+convention
    q.name=name
    return Design(name,q,list(range(6)),[6,7,8],list(range(64)),[],True,
                  {"kind":"new_mux_boolean_optimization",
                   "unitary":convention!="4t-dynamic","remainder":False,
                   "lsb":"exact" if exact_lsb else tt,
                   "and_convention":convention,
                   "author_original_file":False,
                   "workspace":"output Q0 reused; no external ancilla",
                   "upper_identity":"Q1=(NOT A4 AND (A3 OR A2)) OR (A4 AND A5)",
                   "semantic_reference":({"family":"mux9","tt":tt,"exact_lsb":exact_lsb}
                                          if convention!="7t" else None)})


def completion_designs():
    result=[boolean6(legacy_order=True),automatic(6,"fprm",False),
            automatic(6,"lut",False),mux9(exact_lsb=True)]
    for tt in [0,63,108,150,151,170,198,201,255]:
        result.append(mux9(tt))
    for convention in ["4t-unitary","4t-dynamic"]:
        result.append(mux9(convention=convention))
        for n in [6,8]:
            result.append(sajadimanesh(n,True,"parallel",convention))
    return result
