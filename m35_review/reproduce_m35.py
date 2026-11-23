#!/usr/bin/env python3
"""Reproduce M3.5 ideal arithmetic comparisons without a noise simulation.

Uses the existing qsqr package, plus an independent integer-register reading
of the nominal six-bit circuit in Figs. 4--6 of DOI 10.1109/ACCESS.2024.3455997.
This verifies the stated functional interpretation, not author-code identity.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.metadata
import json
import math
from fractions import Fraction
from pathlib import Path
import sys


DOI = "10.1109/ACCESS.2024.3455997"


def bit(value, index):
    return (value >> index) & 1


def swap_bits(value, first, second):
    if bit(value, first) != bit(value, second):
        value ^= (1 << first) | (1 << second)
    return value


def figure4_n6(radicand):
    """Literal external gates of Fig. 4 and declared arithmetic block maps.

    A has six bits, B has five, and c is Ctrl. The exact QCAS_1 acts on
    A[2:6], B[0:4]; approximate QCAS_0 and QCA act on A[0:5], B[0:5].
    The no-carry QCAS of Fig. 5 is A XOR B for either control value.
    The no-carry QCA of Fig. 6 is A XOR (c AND B), bit by bit.
    """
    if not 0 <= radicand < 32:
        raise ValueError("The nominal n=6 source-domain has A5=0: 0..31.")
    a, b, c = radicand, 0, 0
    trace = []

    def record(stage):
        trace.append({"A_input": radicand, "stage": stage,
                      "A_register": a, "B_register": b, "Ctrl": c})

    record("initial")
    # k=1: N1, N2, C1, I1.
    a ^= 1 << 4
    b ^= 1
    a ^= bit(a, 4) << 5
    b ^= (1 - bit(a, 5)) << 2
    record("after_k1")

    # k=2: C2, I2, exact QCAS_1, I3, I4, C3.
    b ^= bit(a, 5) << 1
    c ^= 1 - bit(a, 5)
    operand_a, operand_b = (a >> 2) & 15, b & 15
    result = ((operand_a - operand_b) if c else
              (operand_a + operand_b)) & 15
    a = (a & 3) | (result << 2)
    b ^= (1 - bit(a, 5)) << 3
    b ^= (1 - c) << 1
    c ^= bit(b, 2)
    record("after_k2_exact_QCAS1")

    # k=3: C4, I5, S1, C5, no-carry QCAS_0, I6, I7, C6.
    b ^= bit(a, 5) << 1
    c ^= 1 - bit(a, 5)
    b = swap_bits(b, 2, 3)
    a ^= bit(b, 1) << 5
    a = (a & 32) | ((a & 31) ^ (b & 31))
    b ^= (1 - bit(a, 4)) << 4
    b ^= (1 - c) << 1
    c ^= bit(b, 2)
    record("after_k3_approx_QCAS0")

    # Final adjustment: I8, N3, no-carry QCA, N4, N5, S2, S3, C7.
    c ^= 1 - bit(a, 4)
    c ^= 1
    if c:
        a = (a & 32) | ((a & 31) ^ (b & 31))
    c ^= 1
    b ^= 1
    b = swap_bits(b, 3, 4)
    b = swap_bits(b, 2, 3)
    c ^= bit(b, 2)
    record("final")
    assert c == 0 and (b & 3) == 0
    return {"root": (b >> 2) & 7, "A_register": a,
            "B_register": b, "Ctrl": c, "trace": trace}


def derived_n6_root(a):
    """Simplification of our Fig. 4 interpretation, not a quoted source formula."""
    if not 0 <= a < 32:
        raise ValueError("Supported domain: 0..31")
    return 0 if a <= 3 else 3 if a <= 15 else 5 if a <= 19 else 4


def tt198_from_equation(a):
    if not 0 <= a < 64:
        raise ValueError("Supported domain: 0..63")
    return (a & 1) if a <= 3 else 3 - (a & 1) if a <= 15 else 4 if a <= 35 else 7


def exact_metrics(predictions, normalization_max=7):
    """Uniform MED and conditional mean relative error, with exact fractions."""
    absolute, relative, signed, zero_cases = [], [], [], []
    for a, output in sorted(predictions.items()):
        reference = math.isqrt(a)
        error = output - reference
        absolute.append(abs(error))
        signed.append(error)
        if reference:
            relative.append(Fraction(abs(error), reference))
        else:
            zero_cases.append({"A": a, "absolute_error": abs(error)})
    med = Fraction(sum(absolute), len(absolute))
    mre = sum(relative, Fraction()) / len(relative)
    bias = Fraction(sum(signed), len(signed))
    return {"inputs": len(absolute), "MAE": float(med), "MED": float(med),
            "NMED": float(med / normalization_max), "normalization_MAX": normalization_max,
            "MED_fraction": str(med), "NMED_fraction": str(med / normalization_max),
            "exact_outputs": sum(e == 0 for e in absolute),
            "exact_rate": sum(e == 0 for e in absolute) / len(absolute),
            "max_abs_error": max(absolute), "signed_bias": float(bias),
            "mean_relative_error": float(mre), "mean_relative_error_fraction": str(mre),
            "mean_relative_error_percent": float(100 * mre),
            "max_relative_error": float(max(relative)),
            "max_relative_error_percent": float(100 * max(relative)),
            "relative_error_inputs": len(relative),
            "zero_root_cases": zero_cases}


def write_csv(path, rows):
    rows = list(rows)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_primitive_maps(api):
    """Check block contracts on arbitrary A, B and control, not just trials."""
    QuantumCircuit, Design = api["QuantumCircuit"], api["Design"]
    emulate = api["classical_basis"]
    results = []
    for kind, width in [("exact_QCAS", 4), ("no_carry_QCAS", 5), ("no_carry_QCA", 5)]:
        a = list(range(width))
        b = list(range(width, 2 * width))
        control = 2 * width
        helpers = (list(range(control + 1, control + width)) if kind == "exact_QCAS"
                   else list(range(control + 1, control + width + 1)) if kind == "no_carry_QCA"
                   else [])
        q = QuantumCircuit(control + 1 + len(helpers))
        if kind == "exact_QCAS":
            for wire in a:
                q.cx(control, wire)
            api["ripple_and_add"](q, a, b, helpers, "7t")
            for wire in a:
                q.cx(control, wire)
        elif kind == "no_carry_QCAS":
            for wire in a:
                q.cx(control, wire)
            for target, source in zip(a, b):
                q.cx(source, target)
            for wire in a:
                q.cx(control, wire)
        else:
            api["approximate_qca"](q, a, b, control, helpers, "7t")
        inputs = list(range(control + 1))
        design = Design(kind, q, inputs, a, list(range(1 << len(inputs))), helpers,
                        preserves_input=False, metadata={"unitary": True})
        mask = (1 << width) - 1
        for packed in design.domain:
            av, bv, cv = packed & mask, (packed >> width) & mask, bit(packed, control)
            expected = (((av - bv) if cv else (av + bv)) & mask if kind == "exact_QCAS"
                        else av ^ bv if kind == "no_carry_QCAS"
                        else av ^ (bv if cv else 0))
            observed, state = emulate(design, packed)
            assert observed == expected, (kind, av, bv, cv, observed, expected)
            assert ((state >> width) & mask) == bv
            assert bit(state, control) == cv
            assert all(bit(state, h) == 0 for h in helpers)
        results.append({"block": kind, "width": width, "verified_basis_inputs": len(design.domain),
                        "output_map_and_workspace_checks": "PASS"})
    return results


def check_uploaded_profiles(path, tt_values, prior_values):
    checked, groups = 0, {}
    with path.open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            name = row["design"]
            if name not in {"tt198", "sajad_approx_6_parallel_7t", "sajad_approx_6_serial_7t"}:
                continue
            a, limit = int(row["A"]), int(row["domain_limit"])
            expected = (tt_values if name == "tt198" else prior_values)[a]
            assert int(row["output"]) == expected, (name, a, row["output"], expected)
            assert int(row["reference"]) == math.isqrt(a)
            assert int(row["error"]) == expected - math.isqrt(a)
            key = (name, limit)
            assert a not in groups.setdefault(key, set()), ("duplicate", key, a)
            groups[key].add(a)
            checked += 1
    required = [("tt198", 64), ("sajad_approx_6_parallel_7t", 32)]
    for key in required:
        assert groups.get(key) == set(range(key[1])), ("missing inputs", key)
    return {"source_sha256": file_hash(path), "verified_rows": checked,
            "groups": {f"{n}:0..{limit-1}": len(v) for (n, limit), v in groups.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("results/m35-validated"))
    parser.add_argument("--profiles", type=Path, help="Optional existing error_profiles.csv to cross-check")
    parser.add_argument("--source-pdf", type=Path, help="Optional copy of the cited source paper; records its hash")
    args = parser.parse_args()
    root = args.repo_root.resolve()
    if not (root / "src/qsqr/circuits.py").is_file():
        parser.error("--repo-root must be the existing qsqr-reproducibility directory")
    sys.path.insert(0, str(root / "src"))
    from qiskit import QuantumCircuit, qasm3
    from qsqr.circuits import (Design, boolean6, sajadimanesh, classical_basis,
                               ripple_and_add, approximate_qca)
    api = dict(QuantumCircuit=QuantumCircuit, Design=Design, classical_basis=classical_basis,
               ripple_and_add=ripple_and_add, approximate_qca=approximate_qca)
    block_checks = verify_primitive_maps(api)
    tt, prior = boolean6(), sajadimanesh(6, True, "parallel", "7t")
    tt_values, prior_values, traces = {}, {}, []
    for a in range(64):
        output, state = classical_basis(tt, a)
        assert output == tt198_from_equation(a)
        assert state & 63 == a and state >> 9 == 0
        tt_values[a] = output
    for a in range(32):
        expected = figure4_n6(a)
        output, state = classical_basis(prior, a)
        assert output == expected["root"] == derived_n6_root(a)
        assert (state & 63) == expected["A_register"]
        assert ((state >> 6) & 31) == expected["B_register"]
        assert bit(state, 11) == expected["Ctrl"] == 0 and state >> 12 == 0
        prior_values[a] = output
        traces.extend(expected["trace"])
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    summary = []
    for name, domain, predictions in [
        ("tt198", "0..31", {a: tt_values[a] for a in range(32)}),
        ("sajad_n6_figures4to6_functional_reimplementation", "0..31", prior_values),
        ("tt198", "0..63", tt_values),
    ]:
        metrics = exact_metrics(predictions)
        metrics["zero_root_cases"] = json.dumps(metrics["zero_root_cases"], separators=(",", ":"))
        summary.append({"design": name, "evaluation_domain": domain, **metrics})
    expected_metrics = [(Fraction(15, 32), Fraction(157, 930)),
                        (Fraction(19, 32), Fraction(79, 310)),
                        (Fraction(1, 2), Fraction(41, 315))]
    for row, (med, relative_mean) in zip(summary, expected_metrics):
        assert row["MED_fraction"] == str(med)
        assert row["NMED_fraction"] == str(med / 7)
        assert row["mean_relative_error_fraction"] == str(relative_mean)
        assert row["max_relative_error"] == 1
        assert row["zero_root_cases"] == '[{"A":0,"absolute_error":0}]'
    write_csv(out / "m35_accuracy.csv", summary)
    common_rows = []
    for a in range(32):
        q = math.isqrt(a)
        row = {"A": a, "exact_root": q, "TT198": tt_values[a], "source_model": prior_values[a]}
        for name, value in [("TT198", tt_values[a]), ("source_model", prior_values[a])]:
            row[name + "_error"] = value - q
            row[name + "_relative_error"] = float(Fraction(abs(value-q), q)) if q else ""
        common_rows.append(row)
    write_csv(out / "n6_common_truth_table.csv", common_rows)
    write_csv(out / "tt198_full_truth_table.csv",
              [{"A": a, "exact_root": math.isqrt(a), "TT198": v,
                "error": v-math.isqrt(a),
                "relative_error": float(Fraction(abs(v-math.isqrt(a)), math.isqrt(a))) if a else ""}
               for a, v in tt_values.items()])
    write_csv(out / "n6_register_trace.csv", traces)
    for design, filename in [(tt, "tt198_6.qasm"), (prior, "source_n6_reimplementation_7t.qasm")]:
        with (out / filename).open("w", encoding="utf-8") as stream:
            qasm3.dump(design.circuit, stream)
    four = sajadimanesh(4, True, "parallel", "7t")
    audit = {
        "source_doi": DOI,
        "scope": "Ideal functional interpretation of nominal n=6 Figs.4--6, source domain A5=0.",
        "author_original_gate_file_supplied": False,
        "author_hardware_experiment_reproduced": False,
        "common_domain": list(range(32)), "normalization_MAX": 7,
        "relative_error_definition": "abs(output-isqrt(A))/isqrt(A), conditional on isqrt(A)>0",
        "primitive_checks": block_checks,
        "n6_independent_word_model_root_and_register_matches": 32,
        "tt198_equation_and_circuit_matches": 64,
        "derived_n6_transfer_function": [
            {"inputs": [0, 3], "output": 0}, {"inputs": [4, 15], "output": 3},
            {"inputs": [16, 19], "output": 5}, {"inputs": [20, 31], "output": 4}],
        "separate_n4_hardware_example": {
            "A": 5, "nominal_width4_model_output": classical_basis(four, 5)[0],
            "paper_reported_approximate_output": 3,
            "status": "UNRESOLVED; the n=6 verification does not authenticate this other-width experiment."},
        "published_table3": {
            "description": "Source calls this a 10-qubit approximate SQR circuit.",
            "MED": 1.300781, "NMED": 0.086719,
            "status": "Not treated as a nominal n=6 benchmark and not rescaled to obtain the present results."},
        "environment": {name: importlib.metadata.version(name) for name in ["qiskit", "numpy"]},
        "source_hashes": {str(p.relative_to(root)): file_hash(p) for p in
                          [root / "src/qsqr/circuits.py", root / "src/qsqr/metrics.py", root / "uv.lock"]},
        "audit_script_sha256": file_hash(Path(__file__)),
        "source_pdf_sha256": file_hash(args.source_pdf) if args.source_pdf else None,
    }
    if args.profiles:
        audit["uploaded_profiles_crosscheck"] = check_uploaded_profiles(args.profiles, tt_values, prior_values)
    (out / "m35_audit.json").write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
    print("PASS: exact QCAS: 512 inputs; approximate QCAS: 2048 inputs; approximate QCA: 2048 inputs.")
    print("PASS: all 32 n=6 source-model roots and registers match; all 64 TT198 outputs match.")
    for row in summary:
        print(f"{row['design']} [{row['evaluation_domain']}]: MED={row['MED']:.5f}, "
              f"NMED={row['NMED']:.9f}, mean relative error={row['mean_relative_error_percent']:.4f}%, "
              f"max relative error={row['max_relative_error_percent']:.1f}%")
    print("The separate n=4 example discrepancy remains explicitly recorded.")
    print(out)


if __name__ == "__main__":
    main()
