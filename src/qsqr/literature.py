"""Offline table of explicitly attributed, reported formulae."""
from .artifacts import save_csv
from .circuits import boolean6
from .resources import logical


def reported_table(out):
    rows=[]
    for n in [6,8]:
        rows.extend([
            {"design":"Munoz-Coreas and Thapliyal 2018","n":n,
             "reported_qubits":2*n+1,"reported_T_count":7*n*n/2+21*n-28,
             "reported_T_depth":5*n+3,"approximation":"exact",
             "validation_in_source":"analytical circuit resource analysis",
             "source":"https://doi.org/10.1145/3264816",
             "scope":"reported formula, not measured reimplementation"},
            {"design":"Sajadimanesh et al. 2024 enhanced exact","n":n,
             "reported_qubits":3*n/2+3,"reported_T_count":n*n/2+9*n+4,
             "reported_T_depth":n/2+1,"approximation":"exact",
             "validation_in_source":"4-bit IBM execution reported",
             "source":"https://doi.org/10.1109/ACCESS.2024.3455997",
             "scope":"reported width excludes temporary AND ancillas"},
            {"design":"Sajadimanesh et al. 2024 approximate","n":n,
             "reported_qubits":3*n/2+3,"reported_T_count":2*n+24,
             "reported_T_depth":2,"approximation":"carry-free blocks",
             "validation_in_source":"4-bit IBM execution; application studies reported",
             "source":"https://doi.org/10.1109/ACCESS.2024.3455997",
             "scope":"reported formula; measurement-assisted uncomputation; excluded AND workspace"}
        ])
    measured=logical(boolean6())
    rows.append({"design":"TT198 manuscript-equation reconstruction","n":6,
                 "measured_source_qubits":measured["source_width"],
                 "measured_T_count":measured["T_count"],
                 "measured_T_depth":measured["T_depth_dependency"],
                 "approximation":"LSB-only TT198",
                 "validation_in_source":"this repository: exhaustive tests and local simulation",
                 "scope":"new measured circuit; standard seven-T CCX"})
    save_csv(out/"related_work_reported.csv",rows)
