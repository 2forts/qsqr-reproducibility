#!/usr/bin/env python3
"""Validate and summarize the saved calibrated-noise dataset; no simulation."""
import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import statistics
import zipfile

DESIGNS = {
    "tt198": 64,
    "boolean_exact_q0": 64,
    "exact_fprm_6": 64,
    "sajad_approx_6_parallel_7t": 32,
}
LABELS = {
    "tt198": "TT198",
    "boolean_exact_q0": "Same upper bits, exact $Q_0$",
    "exact_fprm_6": "Exact FPRM",
    "sajad_approx_6_parallel_7t": "Non-restoring reimplementation",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()


def ideal_output(design, a):
    if design in ("boolean_exact_q0", "exact_fprm_6"):
        return math.isqrt(a)
    if design == "tt198":
        q2 = int(bool((a >> 5) & 1 or (a >> 4) & 1))
        q1 = (math.isqrt(a) >> 1) & 1
        q0 = q1 ^ ((a & 1) & (1 - q2))
        return (q2 << 2) | (q1 << 1) | q0
    # Audited n=6, first-QCAS-exact functional reimplementation, not author QASM.
    if a < 4:
        return 0
    if a < 16:
        return 3
    if a < 20:
        return 5
    return 4


def wilson(k, n):
    z = 1.959963984540054
    p = k / n
    middle = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, middle - half), min(1.0, middle + half)


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow({k: json.dumps(v) if isinstance(v, (list, dict)) else v for k, v in row.items()})


def analyze(input_zip, output):
    raw = input_zip.read_bytes()
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        bad = archive.testzip()
        require(bad is None, f"ZIP CRC failure: {bad}")
        manifest_paths = [n for n in archive.namelist() if n.endswith("manifest.json")]
        require(len(manifest_paths) == 1, "Expected exactly one manifest")
        manifest = json.loads(archive.read(manifest_paths[0]))
        records = [(n, json.loads(archive.read(n))) for n in archive.namelist()
                   if n.endswith(".json") and "noise" in Path(n).parts]
    fingerprint = digest([manifest["config"], manifest["packages"],
                          manifest["source_sha256"], manifest["parallelism_environment"]])
    require(fingerprint == manifest["fingerprint"], "Manifest fingerprint mismatch")
    require(manifest["hardware_execution"] is False, "Expected simulator records")
    require(manifest["config"]["noise_shots"] == 4096, "Unexpected shots")
    seeds = sorted(manifest["config"]["noise_seeds"])
    require(seeds == [42, 2026], "Unexpected simulator seeds")
    seen = set()
    rows = []
    for filename, record in records:
        d, a, seed = (record[k] for k in ("design", "A", "seed_simulator"))
        require(d in DESIGNS, f"Unexpected model {d}; this analysis supports the four published circuit models")
        require(type(a) is int and 0 <= a < DESIGNS[d], f"Invalid input {d}, {a}")
        key = (d, a, seed)
        require(key not in seen, f"Duplicate record {key}")
        seen.add(key)
        require(Path(filename).stem == digest([fingerprint, d, a, seed, 4096]), f"Cache key mismatch: {key}")
        counts, shots = record["counts_by_output"], record["shots"]
        require(shots == 4096 and len(counts) == 8, f"Unexpected histogram shape: {key}")
        require(all(type(v) is int and v >= 0 for v in counts) and sum(counts) == shots,
                f"Invalid counts: {key}")
        intended, exact = ideal_output(d, a), math.isqrt(a)
        require(record["expected_approximate"] == intended and record["exact_root"] == exact,
                f"Incorrect ideal output: {key}")
        require(record["backend"] == "brisbane" and record["noise"] == "historical_backend_snapshot",
                f"Unexpected noise model: {key}")
        require(record["state_preparation_noise_included"] is True, f"Unexpected preparation: {key}")
        require(record["simulation_method"] == "statevector", f"Unexpected simulator method: {key}")
        p = counts[intended] / shots
        metrics = {
            "probability_intended_output": p,
            "probability_exact_arithmetic": counts[exact] / shots,
            "total_variation_to_intended_delta": 1 - p,
            "hellinger_fidelity_to_intended_delta": p,
            "hellinger_distance_to_intended_delta": math.sqrt(1 - math.sqrt(p)),
            "noisy_MAE_to_exact_root": sum(c * abs(y - exact) for y, c in enumerate(counts)) / shots,
        }
        for name, value in metrics.items():
            require(abs(value - record[name]) < 1e-12, f"Metric mismatch {key}: {name}")
        require(all(abs(x - y) < 1e-12 for x, y in zip(wilson(counts[intended], shots),
                    record["intended_output_wilson_ci95"])), f"Confidence interval mismatch: {key}")
        rows.append(record)
    expected = {(d, a, seed) for d, n in DESIGNS.items() for a in range(n) for seed in seeds}
    require(seen == expected, f"Coverage mismatch: missing={sorted(expected-seen)}, extra={sorted(seen-expected)}")
    rows.sort(key=lambda r: (list(DESIGNS).index(r["design"]), r["A"], r["seed_simulator"]))
    pooled = []
    for d, size in DESIGNS.items():
        for a in range(size):
            rr = [r for r in rows if r["design"] == d and r["A"] == a]
            require(all(r["native_program_operations"] == rr[0]["native_program_operations"] and
                        r["native_program_depth"] == rr[0]["native_program_depth"] and
                        r["compact_to_physical"] == rr[0]["compact_to_physical"] for r in rr),
                    f"Simulator seeds changed the compiled circuit: {d}, {a}")
            counts = [sum(r["counts_by_output"][y] for r in rr) for y in range(8)]
            shots = sum(counts)
            ideal, exact = ideal_output(d, a), math.isqrt(a)
            p = counts[ideal] / shots
            lo, hi = wilson(counts[ideal], shots)
            pooled.append({
                "design": d, "A": a, "intended_output": ideal, "exact_root": exact,
                "shots": shots, "p_intended": p, "p_exact": counts[exact] / shots,
                "TVD_intended": 1 - p, "hellinger_fidelity_intended": p,
                "hellinger_distance_intended": math.sqrt(1 - math.sqrt(p)),
                "noisy_MAE": sum(c * abs(y - exact) for y, c in enumerate(counts)) / shots,
                "p_intended_CI95_low": lo, "p_intended_CI95_high": hi,
                "intended_is_unique_mode": counts[ideal] > max(c for y, c in enumerate(counts) if y != ideal),
                "modal_margin": p - max(c for y, c in enumerate(counts) if y != ideal) / shots,
                **{f"count_{y}": counts[y] for y in range(8)},
            })
    summaries = []
    for domain, size in (("common_0_31", 32), ("full_0_63", 64)):
        for d, n in DESIGNS.items():
            if n < size:
                continue
            rr = [r for r in pooled if r["design"] == d and r["A"] < size]
            ps = [r["p_intended"] for r in rr]
            summaries.append({
                "domain": domain, "design": d, "inputs": size, "shots_per_input": 8192,
                "p_intended_mean": statistics.mean(ps),
                "p_intended_sd_across_inputs": statistics.stdev(ps),
                "p_intended_min": min(ps), "p_intended_max": max(ps),
                "p_exact_mean": statistics.mean(r["p_exact"] for r in rr),
                "TVD_mean": statistics.mean(r["TVD_intended"] for r in rr),
                "noisy_MAE_mean": statistics.mean(r["noisy_MAE"] for r in rr),
                "intended_mode_inputs": sum(r["intended_is_unique_mode"] for r in rr),
                "minimum_modal_margin": min(r["modal_margin"] for r in rr),
            })
    native = []
    for d in DESIGNS:
        rr = [r for r in rows if r["design"] == d]
        require(len({json.dumps(r["native_program_operations"], sort_keys=True) for r in rr}) == 1,
                f"Native operation counts differ across inputs: {d}")
        native.append({"design": d, "transpiler_level": 1, "transpiler_seed": 42,
                       "native_depth": rr[0]["native_program_depth"],
                       "native_operations": rr[0]["native_program_operations"],
                       "compact_to_physical": rr[0]["compact_to_physical"]})
    output.mkdir(parents=True, exist_ok=True)
    write_csv(output / "noise_cases.csv", rows)
    write_csv(output / "noise_by_input.csv", pooled)
    write_csv(output / "noise_summary.csv", summaries)
    write_csv(output / "native_resources.csv", native)
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    audit = {"input_zip_sha256": hashlib.sha256(raw).hexdigest(), "records": len(rows),
             "inputs_by_design": DESIGNS, "shots_per_case": 4096, "shots_total": 1835008,
             "simulator_seeds": seeds, "transpiler_seed": 42, "transpiler_level": 1,
             "missing_cases": [], "metric_or_structure_errors": [], "fingerprint": fingerprint,
             "scope": "Complete four-circuit manuscript dataset; no claim is made about other configured models."}
    (output / "validation.json").write_text(json.dumps(audit, indent=2) + "\n")
    table = [r"\begin{table}[htbp]", r"\centering", r"\color{blue}",
             r"\captionsetup{labelfont={bf,color=blue}}",
             r"\caption{\textcolor{blue}{Noise-model results on the common domain $A=0,\ldots,31$. Each entry is a uniform mean over 32 inputs, with 8192 samples per input pooled from simulator seeds 42 and 2026. $p_{\mathrm{int}}$ refers to each circuit's ideal output, $p_{\mathrm{exact}}$ to $\lfloor\sqrt A\rfloor$, and TVD to the ideal point distribution.}}",
             r"\label{tab:m6_noise}", r"\small", r"\setlength{\tabcolsep}{3pt}",
             r"\begin{tabular}{@{}lrrrr@{}}", r"\toprule",
             r"Design & $\overline p_{\mathrm{int}}$ & $\overline p_{\mathrm{exact}}$ & Mean TVD & Noisy MAE \\", r"\midrule"]
    for r in summaries:
        if r["domain"] == "common_0_31":
            table.append(f"{LABELS[r['design']]} & {r['p_intended_mean']:.4f} & {r['p_exact_mean']:.4f} & {r['TVD_mean']:.4f} & {r['noisy_MAE_mean']:.4f} " + r"\\")
    table += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    (output / "table_m6.tex").write_text("\n".join(table) + "\n")
    print(json.dumps(audit, indent=2))
    for r in summaries:
        print(r["domain"], r["design"], "p_intended=", round(r["p_intended_mean"], 6),
              "p_exact=", round(r["p_exact_mean"], 6), "TVD=", round(r["TVD_mean"], 6))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path(__file__).parent / "data" / "resultados_M6.zip")
    parser.add_argument("--out", type=Path, default=Path("results/m6-noise-analysis"))
    args = parser.parse_args()
    analyze(args.input, args.out)
