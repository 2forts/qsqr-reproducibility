"""Truth-table indexing, exact Boolean synthesis and fully stated cost models."""
from functools import lru_cache
import heapq
import itertools
import math
import numpy as np
from qiskit import QuantumCircuit, transpile


def exact(a):
    return math.isqrt(int(a))


def upper(a):
    return ((exact(a) >> 2) & 1, (exact(a) >> 1) & 1)


def features(a, names):
    q2, q1 = upper(a)
    return tuple(q2 if n == "Q2" else q1 if n == "Q1"
                 else (a >> int(n[1:])) & 1 for n in names)


def index(bits):
    """First listed feature is the MOST significant address bit."""
    value = 0
    for bit in bits:
        value = 2 * value + int(bit)
    return value


def tt_bit(tt, bits):
    return (int(tt) >> index(bits)) & 1


def approx(a, tt=198):
    q2, q1 = upper(a)
    return 4 * q2 + 2 * q1 + tt_bit(tt, (q2, q1, a & 1))


@lru_cache(None)
def mcx_cx_weight(k):
    if k == 0:
        return 0
    q = QuantumCircuit(k + 1)
    q.mcx(list(range(k)), k)
    return int(transpile(q, basis_gates=["rz", "sx", "x", "cx"],
                         optimization_level=0,qubits_initially_zero=False).count_ops().get("cx", 0))


def cube_cost(cube):
    """CNOT-equivalent proxy plus 0.01 per explicit X; no physical cost claim."""
    literals = sum(v != -1 for v in cube)
    return mcx_cx_weight(literals) + .01 * (2 * sum(v == 0 for v in cube)
                                             + (literals == 0))


def cube_signature(cube):
    k = len(cube)
    return sum(1 << address for address in range(1 << k)
               if all(v == -1 or v == ((address >> (k - 1 - j)) & 1)
                      for j, v in enumerate(cube)))


@lru_cache(None)
def optimal_esop3_all():
    """Exact shortest paths on all 256 three-input truth tables using 27 cubes."""
    cubes = list(itertools.product((-1, 0, 1), repeat=3))
    distance = [float("inf")] * 256
    paths = [None] * 256
    distance[0], paths[0] = 0., ()
    queue = [(0., 0)]
    while queue:
        cost, tt = heapq.heappop(queue)
        if cost > distance[tt] + 1e-9:
            continue
        for cube in cubes:
            nxt = tt ^ cube_signature(cube)
            value = cost + cube_cost(cube)
            if value < distance[nxt] - 1e-9:
                distance[nxt] = value
                paths[nxt] = paths[tt] + (cube,)
                heapq.heappush(queue, (value, nxt))
    return tuple(paths), tuple(distance)


def anf(values):
    coefficients = list(map(int, values))
    k = (len(coefficients) - 1).bit_length()
    for j in range(k):
        for mask in range(len(coefficients)):
            if mask & (1 << j):
                coefficients[mask] ^= coefficients[mask ^ (1 << j)]
    return [mask for mask, value in enumerate(coefficients) if value]


def esop(values, optimise=True):
    """Fixed-polarity Reed--Muller enumeration; exact function, heuristic cost."""
    values = list(map(int, values))
    k = (len(values) - 1).bit_length()
    polarities = range(1 << k) if optimise else (0,)
    best = None
    for polarity in polarities:
        masks = anf([values[a ^ polarity] for a in range(1 << k)])
        cubes = [tuple((-1 if not mask & (1 << (k - 1 - j))
                         else 0 if polarity & (1 << (k - 1 - j)) else 1)
                       for j in range(k)) for mask in masks]
        cost = sum(cube_cost(c) for c in cubes)
        key = (cost, len(cubes), polarity)
        if best is None or key < best[0]:
            best = (key, cubes)
    return best[1]


def apply_cubes(qc, controls, target, cubes):
    for cube in cubes:
        negative = [q for q, v in zip(controls, cube) if v == 0]
        selected = [q for q, v in zip(controls, cube) if v != -1]
        for q in negative:
            qc.x(q)
        if selected:
            qc.mcx(selected, target)
        else:
            qc.x(target)
        for q in reversed(negative):
            qc.x(q)


def majority_table(names, n=6, tie=0):
    """Bayes-optimal uniform LSB classifier in this feature basis."""
    totals = np.zeros((1 << len(names), 2), dtype=int)
    for a in range(1 << n):
        totals[index(features(a, names)), exact(a) & 1] += 1
    table = [int(row[1] > row[0]) if row[0] != row[1] else tie for row in totals]
    return table, int(totals.max(axis=1).sum()), totals.tolist()

