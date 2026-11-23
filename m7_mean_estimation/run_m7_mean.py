#!/usr/bin/env python3
"""Run the fixed-six-bit coherent mean-encoding comparison offline."""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import importlib.metadata
import json
import math
import platform
import sys
import time
import zipfile
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path

import numpy as np
from qiskit import qasm3, qpy
from qiskit import ClassicalRegister

from experiment import (
    MODELS, NAMES, REFERENCE_MEAN, build_application, dense_native_checks,
    project_circuits, quantum_checks, resource_row, result_row,
    sampling_prediction, verify_isometry,
)

HERE = Path(__file__).resolve().parent


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")
    temporary.replace(path)


def save_csv(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        raise ValueError("An expected results table is empty.")
    fields = list(dict.fromkeys(k for row in rows for k in row))
    opener = gzip.open if path.suffix == ".gz" else open
    mode = "wt" if path.suffix == ".gz" else "w"
    with opener(path, mode, newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def run_identity(protocol):
    source_directory = Path(project_circuits.__file__).resolve().parent
    project_files = {name: sha256(source_directory / name)
                     for name in ("circuits.py", "boolean.py")}
    package_files = {name: sha256(HERE / name) for name in
                     ("experiment.py", "run_m7_mean.py", "protocol.json")}
    versions = {name: importlib.metadata.version(name)
                for name in ("qiskit", "numpy", "sympy", "matplotlib")}
    identity = {
        "package_source_sha256": package_files,
        "project_source_sha256": project_files,
        "packages": versions,
        "protocol": protocol,
    }
    identity["fingerprint"] = hashlib.sha256(
        json.dumps(identity, sort_keys=True).encode()
    ).hexdigest()
    return identity


def prepare_output(out, fingerprint):
    manifest_path = out / "run_manifest.json"
    if out.exists() and not manifest_path.exists() and any(out.iterdir()):
        raise RuntimeError("La salida contiene otros archivos. Usa una carpeta nueva con --output.")
    if manifest_path.exists():
        previous = json.loads(manifest_path.read_text())
        if previous.get("fingerprint") != fingerprint:
            raise RuntimeError("Codigo, fuentes o versiones distintos. Usa otra carpeta --output.")
    out.mkdir(parents=True, exist_ok=True)


def export_circuits(app, out):
    directory = out / "circuits" / app.name
    directory.mkdir(parents=True, exist_ok=True)
    measured = app.native_preparation.copy(name="mean_flag_readout")
    readout = ClassicalRegister(1, "mean_readout")
    measured.add_register(readout)
    measured.measure(app.flag, readout[0])
    circuits = {
        "arithmetic_source": app.core.circuit,
        "preparation_source": app.source_preparation,
        "preparation_native": app.native_preparation,
        "grover_source": app.source_grover,
        "flag_readout_native": measured,
    }
    for name, circuit in circuits.items():
        path = directory / (name + ".qpy")
        with path.open("wb") as stream:
            qpy.dump(circuit, stream)
        with path.open("rb") as stream:
            loaded = qpy.load(stream)[0]
        if loaded != circuit:
            raise AssertionError(f"QPY round-trip failed: {app.name}/{name}")
    with (directory / "preparation_native.qasm3").open("w") as stream:
        qasm3.dump(app.native_preparation, stream)
    with (directory / "flag_readout_native.qasm3").open("w") as stream:
        qasm3.dump(measured, stream)
    save_json(directory / "wire_layout.json", {
        "model": app.name, "core_inputs": list(app.core.inputs),
        "uniform_data_wires": list(app.data_wires),
        "fixed_zero_high_input_wires": list(app.core.inputs[6:]),
        "root_output_wires": list(app.core.outputs),
        "selector_wires_little_endian": list(app.selector_wires),
        "flag_wire": app.flag, "clean_work_wires": list(app.work_wires),
        "source_metadata": app.core.metadata,
        "grover_reflection_domain": "the ten active wires in the certified clean subspace",
        "resource_counts_apply_to": "preparation_native only",
    })
    return {"status": "PASS", "qpy_files_round_trip_checked": len(circuits)}


def make_figures(results, resources, amplification, sampling, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 10, "pdf.fonttype": 42, "ps.fonttype": 42})
    directory = out / "figures"
    directory.mkdir(exist_ok=True)
    labels = ["TT198", "Exact FPRM", "Sajadimanesh\nreimplementation"]
    colors = ["#1764ab", "#747474", "#da8b18"]
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4), layout="constrained")
    axes[0].bar(labels, [r["arithmetic_mean"] for r in results], color=colors)
    axes[0].axhline(float(REFERENCE_MEAN), color="#a22b31", linestyle="--",
                   label="Exact target = 4.8125")
    axes[0].set(ylabel="Uniform mean of integer-root outputs", ylim=(0, 6))
    axes[0].legend(loc="upper left", fontsize=9)
    for i, row in enumerate(results):
        axes[0].text(i, row["arithmetic_mean"] + .06,
                     f'{row["arithmetic_mean"]:.4f}', ha="center")
    axes[1].bar(labels, [r["preparation_native_CNOT"] for r in resources], color=colors)
    axes[1].set(ylabel="CNOT gates in mean-encoding preparation", ylim=(0, 540))
    for i, row in enumerate(resources):
        axes[1].text(i, row["preparation_native_CNOT"] + 7,
                     str(row["preparation_native_CNOT"]), ha="center")
    for ax in axes:
        ax.grid(axis="y", alpha=.2)
        ax.set_axisbelow(True)
    for extension in ("png", "pdf"):
        fig.savefig(directory / ("mean_and_resources." + extension), dpi=220)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(6.8, 4.2), layout="constrained")
    for name, color, marker, linestyle in zip(MODELS, colors, ("o", "s", "^"), ("-", "--", ":")):
        rows = [r for r in amplification if r["model"] == name]
        ax.plot([r["iteration"] for r in rows],
                [r["flag_probability_simulated"] for r in rows],
                label=NAMES[name], color=color, marker=marker, linestyle=linestyle,
                markerfacecolor="none" if name == "exact_fprm_6" else color,
                markersize=8)
    ax.set(xlabel="Amplitude-amplification iterations", ylabel="P(flag = 1)",
           xticks=[0, 1, 2], ylim=(0, 1.04))
    ax.grid(alpha=.2)
    ax.legend(loc="upper left", fontsize=8)
    for extension in ("png", "pdf"):
        fig.savefig(directory / ("amplification_check." + extension), dpi=220)
    plt.close(fig)


    fig, ax = plt.subplots(figsize=(6.8, 4.2), layout="constrained")
    for name, color, marker, linestyle in zip(MODELS, colors, ("o", "s", "^"), ("-", "--", ":")):
        rows = [r for r in sampling if r["model"] == name]
        ax.loglog([r["shots"] for r in rows],
                  [r["RMSE_to_exact_mean"] for r in rows],
                  label=NAMES[name], color=color, marker=marker, linestyle=linestyle,
                  markerfacecolor="none" if name == "exact_fprm_6" else color)
    ax.set(xlabel="Independent ideal flag readouts", ylabel="RMSE of estimated mean")
    ax.grid(alpha=.2, which="both")
    ax.legend(fontsize=8)
    for extension in ("png", "pdf"):
        fig.savefig(directory / ("ideal_sampling_rmse." + extension), dpi=220)
    plt.close(fig)


def make_latex(results, resources, out):
    directory = out / "tables"
    directory.mkdir(exist_ok=True)
    names = {
        "tt198": "TT198",
        "exact_fprm_6": "Exact FPRM",
        "sajad_approx_8_parallel_7t": r"\shortstack[l]{Sajadimanesh et al.\\reimplementation, $n=8$}",
    }
    lines = [
        r"\begin{table}[htbp]", r"\centering", r"\color{blue}",
        r"\captionsetup{labelfont={bf,color=blue}}",
        r"\caption{\textcolor{blue}{Coherent mean encoding for uniformly distributed six-bit inputs $A=0,\ldots,63$. The exact target is $77/16=4.8125$. Resources refer to the complete state-preparation block, including compute--flag--uncompute, under the common level-0 compilation settings, before routing. FPRM retains the ten-wire benchmark interface. The prior model uses its nominal eight-bit instance with the two highest input bits fixed to zero.}}",
        r"\label{tab:m7_mean_encoding}", r"\small",
        r"\setlength{\tabcolsep}{3pt}", r"\begin{tabular}{lrrrrr}", r"\toprule",
        r"Implementation & Mean & \shortstack{Absolute\\arithmetic bias} & \shortstack{Block\\qubits} & \shortstack{Block\\CNOT} & \shortstack{Block\\depth} \\",
        r"\midrule",
    ]
    for result, resource in zip(results, resources):
        lines.append(
            names[result["model"]] + f' & {result["arithmetic_mean"]:.4f}'
            + f' & {result["absolute_arithmetic_mean_error"]:.4f}'
            + f' & {resource["preparation_qubits"]}'
            + f' & {resource["preparation_native_CNOT"]}'
            + f' & {resource["preparation_native_depth"]}' + r" \\"
        )
    lines.extend([r"\bottomrule", r"\end{tabular}", r"\end{table}", ""])
    (directory / "m7_mean_encoding.tex").write_text("\n".join(lines))
    methods = r"""\begingroup
\color{blue}
The application uses a coherent preparation block for estimating the mean integer root under a uniform six-bit input. Three independent selector qubits choose root bits with probabilities $4/8$, $2/8$, and $1/8$, leaving the remaining probability $1/8$ unmarked. After compute--flag--uncompute, the flag satisfies
\[
\Pr(F=1)=\frac{\mathbb E[g(A)]}{8},
\qquad A\sim\mathrm{Uniform}\{0,\ldots,63\}.
\]
The arithmetic reference has mean $77/16=4.8125$. The input register is restored and all arithmetic workspace is returned to zero. The complete source isometry is checked on all 1024 combinations of data, selector, and flag basis inputs, and coherent amplification is verified for zero, one, and two iterations. The reported CNOT counts and depths describe the preparation block, rather than a complete finite-precision amplitude-estimation algorithm. The input distribution is part of the application specification; no extension of TT198 to another operand width is used.

For $N$ independent ideal flag readouts, $K\sim\mathrm{Binomial}(N,p_g)$ with $p_g=\mathbb E[g(A)]/8$, and $\widehat\mu=8K/N$. Its mean-squared error relative to the exact arithmetic target $\mu$ is
\[
\mathbb E[(\widehat\mu-\mu)^2]
=(\mathbb E[g(A)]-\mu)^2+\frac{64p_g(1-p_g)}{N}.
\]
These sampling predictions separate arithmetic bias from finite-readout uncertainty and do not model hardware noise.
\par
\endgroup
"""
    (directory / "methods_m7_mean.tex").write_text(methods)


def write_report(results, resources, sampling, out):
    lines = [
        "# M7: estimacion coherente de la media", "",
        "Estado: COMPLETE", "",
        "Dominio comun: A uniforme en 0..63. El circuito TT198 sigue siendo de seis bits.",
        "Objetivo exacto: E[floor(sqrt(A))] = 77/16 = 4.8125.",
        "Lectura: P(F=1) = E[g(A)]/8. El error aritmetico se calcula con fracciones exactas.",
        "", "| Implementacion | Media | Error absoluto | Qubits del bloque | CNOT del bloque | Profundidad |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row, resource in zip(results, resources):
        lines.append(
            f'| {NAMES[row["model"]]} | {row["arithmetic_mean"]:.4f} '
            f'| {row["absolute_arithmetic_mean_error"]:.4f} '
            f'| {resource["preparation_qubits"]} '
            f'| {resource["preparation_native_CNOT"]} '
            f'| {resource["preparation_native_depth"]} |'
        )
    lines.extend([
        "", "## Interpretacion de los recuentos", "",
        "El bloque contiene la preparacion de las entradas y selectores, el circuito aritmetico,",
        "la operacion de lectura y el inverso del circuito aritmetico.",
        "Se cuentan dos llamadas aritmeticas. Las tres compilaciones usan el mismo flujo de nivel 0",
        "y la base rz, sx, x, cx, sin placement ni routing.",
        "Estos recuentos no son el coste total de un algoritmo completo de estimacion de amplitudes.",
        "", "## Estimacion mediante lecturas ideales", "",
        "Para N lecturas independientes y K resultados F=1, el estimador es 8*K/N.",
        "sampling_predictions.csv proporciona sus momentos binomiales exactos para N=64,256,1024,4096.",
        "El sesgo aritmetico nulo no elimina la incertidumbre de medicion con un numero finito de lecturas.",
        "Las predicciones son analiticas; no son mediciones de hardware ni simulaciones de ruido.",
        "", "## Validacion", "",
        "- Las 64 entradas se contrastan con los circuitos existentes.",
        "- Se verifica la isometria fisica completa en sus 1024 entradas logicas activas.",
        "- Los auxiliares aritmeticos y los bits de extension por ceros quedan restaurados.",
        "- La simulacion compacta es exacta en el subespacio certificado, no una aproximacion de memoria.",
        "- TT198 y FPRM se contrastan tambien con statevectors completos de 14 qubits.",
        "- Se ensayan superposiciones complejas y se conserva la fase canonica del iterador de Grover.",
        "- Los QPY exportados se vuelven a cargar y contrastar.",
        "", "## Alcance", "",
        "TT198 conserva esta media bajo la distribucion uniforme especificada.",
        "Sus salidas individuales siguen siendo aproximadas y los estados completos de las",
        "distintas implementaciones no se declaran identicos.",
        "No se incluyen ruido, ejecucion fisica ni una demostracion de ventaja cuantica.",
        "Los datos del diseno previo pertenecen a nuestra reimplementacion funcional documentada.",
        "",
    ])
    (out / "LEEME_RESULTADOS.md").write_text("\n".join(lines))


def result_archive(out):
    hashes = {p.relative_to(out).as_posix(): sha256(p)
              for p in sorted(out.rglob("*"))
              if p.is_file() and p.name != "checksums.json"
              and p.suffix not in (".zip", ".tmp")}
    save_json(out / "checksums.json", hashes)
    target = out / "resultados_m7_media.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p in sorted(out.rglob("*")):
            if p.is_file() and p != target and p.suffix != ".tmp":
                z.write(p, "resultados_m7_media/" + p.relative_to(out).as_posix())
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("results/m7-mean-estimation"))
    args = parser.parse_args()
    started = time.perf_counter()
    protocol = json.loads((HERE / "protocol.json").read_text())
    if protocol["data_bits"] != 6 or protocol["models"] != list(MODELS):
        raise ValueError("This experiment fixes six data bits and the three documented models.")
    if protocol["amplification_iterations"] != [0, 1, 2]:
        raise ValueError("Unexpected amplification protocol.")
    identity = run_identity(protocol)
    out = args.output.resolve()
    prepare_output(out, identity["fingerprint"])
    manifest = {
        **identity, "status": "RUNNING", "python": platform.python_version(),
        "platform": platform.platform(), "hardware_noise": False,
        "started_utc": datetime.now(timezone.utc).isoformat(),
    }
    save_json(out / "run_manifest.json", manifest)
    save_json(out / "protocol.json", protocol)
    snapshot = out / "code_snapshot"
    snapshot.mkdir(exist_ok=True)
    for name in ("experiment.py", "run_m7_mean.py", "protocol.json"):
        (snapshot / name).write_bytes((HERE / name).read_bytes())
    results, resources, amplification, basis_records = [], [], [], []
    checks, states, truth = {}, {}, []
    print("M7: estimacion coherente de la media, A uniforme en 0..63", flush=True)
    for name in MODELS:
        print(f"  {NAMES[name]}: construccion y 1024 comprobaciones coherentes...", flush=True)
        app = build_application(name)
        basis_audit, records = verify_isometry(app)
        quantum_rows, compact_states = quantum_checks(app, protocol["amplification_iterations"])
        dense_audit = dense_native_checks(app, compact_states)
        export_audit = export_circuits(app, out)
        result = result_row(app, quantum_rows[0]["flag_probability_simulated"])
        resource = resource_row(app)
        results.append(result)
        resources.append(resource)
        amplification.extend(quantum_rows)
        basis_records.extend(records)
        checks[name] = {
            "isometry": basis_audit, "independent_native_validation": dense_audit,
            "circuit_exports": export_audit,
            "core_source_metadata": app.core.metadata,
        }
        for k, state in compact_states.items():
            states[name + f"_k{k}"] = state
        for a, value in enumerate(app.values):
            truth.append({"model": name, "A": a, "root_output": int(value),
                          "reference_isqrt": math.isqrt(a)})
        print(
            f'    PASS: media={result["arithmetic_mean"]:.4f}, '
            f'CNOT={resource["preparation_native_CNOT"]}, '
            f'qubits={resource["preparation_qubits"]}', flush=True,
        )
    if len(basis_records) != 3072:
        raise AssertionError("Incomplete clean-subspace coverage.")
    if len({r["flag_native_CNOT"] for r in resources}) != 1:
        raise AssertionError("The common flag compilation has unequal CNOT costs.")
    exact_amplification = {r["iteration"]: r["flag_probability_simulated"]
                           for r in amplification if r["model"] == "exact_fprm_6"}
    for row in amplification:
        row["probability_difference_from_exact_pipeline"] = (
            row["flag_probability_simulated"] - exact_amplification[row["iteration"]]
        )
    sampling = [
        sampling_prediction(row["model"], Fraction(row["arithmetic_mean_fraction"]), shots)
        for row in results for shots in protocol["independent_readout_shots"]
    ]
    save_csv(out / "mean_results.csv", results)
    save_csv(out / "application_resources.csv", resources)
    save_csv(out / "amplification_results.csv", amplification)
    save_csv(out / "sampling_predictions.csv", sampling)
    save_csv(out / "truth_tables.csv", truth)
    save_csv(out / "coherent_basis_checks.csv.gz", basis_records)
    np.savez_compressed(out / "compact_states.npz", **states)
    save_json(out / "verification.json", {"status": "PASS", "models": checks,
                                         "total_clean_basis_states_checked": 3072})
    print("  Generando tablas y figuras...", flush=True)
    make_latex(results, resources, out)
    make_figures(results, resources, amplification, sampling, out)
    write_report(results, resources, sampling, out)
    summary = {
        "status": "COMPLETE", "common_domain": "uniform A=0..63",
        "reference_mean": float(REFERENCE_MEAN),
        "results": results, "resources": resources,
        "amplification": amplification,
        "sampling_predictions": sampling,
        "all_checks_passed": True,
        "physical_basis_states_checked": len(basis_records),
    }
    save_json(out / "summary.json", summary)
    manifest.update(
        status="COMPLETE", elapsed_seconds=round(time.perf_counter() - started, 6),
        completed_utc=datetime.now(timezone.utc).isoformat(),
    )
    save_json(out / "run_manifest.json", manifest)
    archive = result_archive(out)
    print(f'  COMPLETE en {manifest["elapsed_seconds"]:.1f} segundos.', flush=True)
    print("  Adjunta este archivo:", flush=True)
    print(f"  {archive}", flush=True)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (AssertionError, ValueError, RuntimeError, OSError, ImportError) as exc:
        print(f"ERROR M7: {exc}", file=sys.stderr)
        raise SystemExit(1)
