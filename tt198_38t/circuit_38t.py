"""Transcription of 3-module_decomposed_temp.png.

logical_and = RCCX followed by S-dagger on a clean target (four T).
uncompute_prep is completed with the standard H/measure/conditional-CZ/reset
erasure. These block definitions are explicit implementation choices because
the supplied image shows their wiring but not their internal gate sequences.
Wire a[1] is idle in the image and is retained in the ten-wire interface.
"""
from qiskit import QuantumCircuit, ClassicalRegister
from qiskit.circuit.library import RCCXGate


# Gate order is left to right in the supplied drawing. Simultaneous independent
# gates are listed top to bottom. Drawing barriers and the final identity are
# omitted for resource compilation, matching the original TT198 convention.
TRANSCRIPTION = [
    ("and4", (4, 5, 8), 118),
    ("cx", (5, 8), 178),
    ("cx", (4, 8), 210),
    ("and4", (2, 3, 9), 302),
    ("x", (4,), 363),
    ("x", (5,), 363),
    ("cx", (3, 9), 395),
    ("and4", (4, 5, 6), 455),
    ("cx", (2, 9), 516),
    ("and4", (6, 9, 7), 576),
    ("cx", (2, 9), 636),
    ("erase", (4, 5, 6), 713),
    ("cx", (3, 9), 790),
    ("x", (4,), 823),
    ("x", (5,), 823),
    ("erase", (2, 3, 9), 900),
    ("and4", (3, 4, 9), 1006),
    ("cx", (4, 9), 1066),
    ("cx", (3, 9), 1098),
    ("and4", (2, 9, 6), 1158),
    ("cx", (9, 6), 1219),
    ("cx", (2, 6), 1251),
    ("ccx", (5, 6, 7), 1283),
    ("cx", (2, 6), 1315),
    ("cx", (9, 6), 1347),
    ("erase", (2, 9, 6), 1424),
    ("cx", (3, 9), 1502),
    ("cx", (4, 9), 1534),
    ("erase", (3, 4, 9), 1611),
    ("cx", (7, 6), 1719),
    ("x", (8,), 1719),
    ("ccx", (0, 8, 6), 1751),
    ("x", (8,), 1783),
]


def build():
    q = QuantumCircuit(10, name="tt198_38t_image")
    for op, wires, _ in TRANSCRIPTION:
        if op == "and4":
            q.append(RCCXGate(), list(wires))
            q.sdg(wires[2])
        elif op == "erase":
            a, b, target = wires
            register = ClassicalRegister(1, f"erase_{q.num_clbits}")
            q.add_register(register)
            q.h(target)
            q.measure(target, register[0])
            with q.if_test((register[0], 1)):
                q.cz(a, b)
            q.reset(target)
        else:
            getattr(q, op)(*wires)
    return q


def expected_output(a):
    return (a & 1) if a < 4 else 3-(a & 1) if a < 16 else 4 if a < 36 else 7


def verify_boolean():
    traces = []
    for a in range(64):
        state = a
        for op, wires, _ in TRANSCRIPTION:
            if op == "x":
                state ^= 1 << wires[0]
            elif op in ("cx", "ccx"):
                if all((state >> wire) & 1 for wire in wires[:-1]):
                    state ^= 1 << wires[-1]
            elif op == "and4":
                assert (state >> wires[2]) & 1 == 0, (a, op, wires)
                if all((state >> wire) & 1 for wire in wires[:2]):
                    state ^= 1 << wires[2]
            elif op == "erase":
                assert ((state >> wires[2]) & 1) == (((state >> wires[0]) & 1) & ((state >> wires[1]) & 1)), (a, op, wires)
                state &= ~(1 << wires[2])
        output = (state >> 6) & 7
        assert state & 63 == a and state >> 9 == 0 and output == expected_output(a)
        traces.append({"A": a, "output": output, "final_basis_state": state})
    return traces
