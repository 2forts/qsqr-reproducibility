#!/usr/bin/env python3
"""Make the paper row and a compact report from the verified compilation data."""
import argparse
import csv
import json
from pathlib import Path
from qiskit import qpy, transpile
from analyze_38t import (build, NATIVE, all_branch_stats, clifford_t_preserving_control_flow,
                        verify_quantum_channel, save_json, save_csv)


def read_csv(path):
    with path.open(newline="",encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    out=args.output;out.mkdir(parents=True,exist_ok=True)
    with (args.results/"tt198_38t.qpy").open("rb") as stream:
        restored=qpy.load(stream)[0]
    save_json(args.results/"QPY_channel_verification.json",verify_quantum_channel(restored))
    ct=clifford_t_preserving_control_flow(restored)
    save_json(args.results/"Clifford_T_channel_verification.json",verify_quantum_channel(ct))
    native=transpile(restored,basis_gates=NATIVE,optimization_level=0,qubits_initially_zero=False)
    branches=[]
    for index,(n,c) in enumerate(zip(all_branch_stats(native),all_branch_stats(ct))):
        branches.append({"outcome_integer":index,"native_CNOT":n["counts"].get("cx",0),
                         "native_gate_depth":n["depth"],"T_count":c["counts"].get("t",0)+c["counts"].get("tdg",0),
                         "T_depth_dependency":c["T_depth_dependency"],"native_ops":n["counts"],"CT_ops":c["counts"]})
    save_csv(args.results/"logical_branches.csv",branches)
    logical={r["design"]:r for r in read_csv(args.results/"logical_resources.csv")}
    routing={r["design"]:r for r in read_csv(args.results/"routing_summary.csv")}
    old,new=logical["tt198"],logical["tt198_38t_image"]
    r=routing["tt198_38t_image"]
    assert new["T_count"]=="38" and new["native_cx"]=="49" and new["T_depth_dependency"]=="23"
    assert float(routing["tt198"]["routed_swaps_mean"])==29.55
    assert float(routing["tt198"]["mapped_cx_mean"])==175.65
    assert all(row["n_seeds"]=="100" for row in routing.values())
    row=(r"\shortstack[l]{TT198 with\\temporary ANDs} & 10 & $49^{*}$ & 38 & No & $"
         +f"{float(r['routed_swaps_mean']):.2f}\\pm{float(r['routed_swaps_std']):.2f}"
         +r"$ & \shortstack[l]{Fixed 6-bit\\specialization} \\"+"\n")
    note=r"$^{*}$For the measurement-assisted TT198 row, resource counts include the worst-case conditional corrections. The SWAP entry is the mean $\pm$ sample standard deviation of these counts over seeds $0,\ldots,99$."+"\n"
    depth=r"\textcolor{blue}{Under the stated Clifford+$T$ decompositions, the dependency-based $T$-depth is 35 for the original 84-$T$ implementation and 23 for the measurement-assisted 38-$T$ implementation. These layer counts do not include physical measurement or classical feed-forward latency.}"+"\n"
    (out/"table_row.tex").write_text(row,encoding="utf-8")
    (out/"caption_note.tex").write_text(note,encoding="utf-8")
    (out/"T_depth_text.tex").write_text(depth,encoding="utf-8")
    text=["# Recursos del TT198 de 38 T de la figura", "",
          "Interpretación de las cajas: logical_and = RCCX seguido de S-dagger sobre target limpio; uncompute_prep = H, medida, CZ condicionado al resultado 1, reset. La figura aporta el cableado; estas definiciones internas quedan explícitas en el código.","",
          "| Métrica | TT198 original | TT198 de la figura |","|---|---:|---:|"]
    for label,key in [("Qubits","qubits"),("CNOT, peor rama","native_cx"),("T-count","T_count"),
                      ("T-depth por dependencias","T_depth_dependency"),("Profundidad nativa por dependencias","native_depth"),
                      ("Medidas intermedias explícitas","measurements"),("Resets","resets")]:
        text.append(f"| {label} | {old[key]} | {new[key]} |")
    for label,key in [("CNOT mapeados","mapped_cx"),("Profundidad mapeada","mapped_depth"),("SWAP de routing","routed_swaps")]:
        a,b=routing["tt198"],routing["tt198_38t_image"]
        text.append(f"| {label}, media ± s | {float(a[key+'_mean']):.2f} ± {float(a[key+'_std']):.2f} | {float(b[key+'_mean']):.2f} ± {float(b[key+'_std']):.2f} |")
    text.extend(["", "Las dos medias se obtienen con las mismas 100 semillas 0..99, nivel 1 y grafo Brisbane histórico de 127 qubits. Los CNOT lógicos usan nivel 0. No se incluye latencia real de medida/control clásico y no se ejecutó hardware ni ruido.","",
                 "Los CNOT de la nueva versión varían entre 45 y 49 según las cuatro correcciones CZ. Se reporta 49 como máximo; la media ideal es 47. Cada resultado de medida tiene probabilidad 1/2, independiente del estado de entrada, y las 16 ramas conjuntas tienen probabilidad 1/16. Los datos brutos incluyen tanto extremos como medias sobre los resultados ideales.","",
                 "Desglose: 15 CNOT explícitos + 6 AND × 3 CNOT + 2 Toffoli × 6 CNOT + 4 CZ condicionales × 1 CNOT = 49. T-count: 6 × 4 + 2 × 7 = 38.","",
                 "La verificación exacta de los 16 operadores de Kraus sobre las 64 columnas de entrada demuestra la misma isometría lógica de TT198, incluyendo fases y limpieza de auxiliares, para cualquier superposición de las seis entradas. Se repite sobre el QPY cargado y la expansión Clifford+T.","",
                 "Los SWAP de las ramas de if_else también se cuentan. Un count_ops() únicamente del nivel exterior los omite y no debe usarse para completar la tabla de esta versión.","",
                 "Las barreras de dibujo y la identidad final se omiten en la compilación, como en el benchmark original. A1, oculto como hilo inactivo en la figura, se conserva para mantener la interfaz de diez qubits.",""])
    (out/"RESULTS.md").write_text("\n".join(text),encoding="utf-8")
    print("PASS: QPY and Clifford+T channel checks; original routing reproduced; paper snippets written.")


if __name__=="__main__":
    main()
