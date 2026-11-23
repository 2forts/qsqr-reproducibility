"""Generate manuscript-ready small LaTeX tables from actual CSV results."""
import argparse
import csv
from pathlib import Path

NAMES={"tt198":"TT198","boolean_exact_q0":"Boolean exact Q0","exact_fprm_6":"Exact FPRM",
       "mux9_tt198":"MUX9 TT198","mux9_exact_q0":"MUX9 exact Q0",
       "mux9_tt198_4t-unitary":"MUX9 4T unitary",
       "mux9_tt198_4t-dynamic":"MUX9 4T dynamic",
       "exact_lut_6":"Exact LUT","tt000":"Constant 0","tt255":"Constant 1","tt170":"A0 rule",
       "sajad_approx_6_parallel_7t":"Prior architecture, n=6",
       "sajad_approx_8_parallel_7t":"Prior architecture, n=8"}


def table(path,headers,rows):
    lines=[r"\begin{tabular}{l"+"r"*(len(headers)-1)+"}",r"\toprule",
           " & ".join(headers)+r" \\",r"\midrule"]
    lines+=[" & ".join(str(v) for v in row)+r" \\" for row in rows]
    lines += [r"\bottomrule",r"\end{tabular}"]
    path.write_text("\n".join(lines)+"\n")


def main():
    p=argparse.ArgumentParser();p.add_argument("results");args=p.parse_args()
    root=Path(args.results);out=root/"tables";out.mkdir(exist_ok=True)
    source=root/"logical_resources.csv"
    if source.exists():
        rows=[r for r in csv.DictReader(source.open())
              if r["design"] in NAMES and r["optimization_level"]=="0"]
        table(out/"logical.tex",["Design","Qubits","CNOT","Depth"],
              [[NAMES[r["design"]],r["source_width"],r["native_cx"],r["native_depth"]] for r in rows])
    source=root/"accuracy.csv"
    if source.exists():
        rows=[r for r in csv.DictReader(source.open())
              if r["design"] in NAMES and r["evaluation_domain"]=="0..63"]
        table(out/"accuracy.tex",["Design","MED","NMED","Max. error"],
              [[NAMES[r["design"]],f'{float(r["MED"]):.4f}',f'{float(r["NMED"]):.4f}',
                r["max_abs_error"]] for r in rows])
    source=root/"related_work_reported.csv"
    if source.exists():
        rows=[r for r in csv.DictReader(source.open()) if r["n"]=="6"]
        aliases={"Munoz-Coreas and Thapliyal 2018":"Munoz-Coreas--Thapliyal",
                 "Sajadimanesh et al. 2024 enhanced exact":"Sajadimanesh exact",
                 "Sajadimanesh et al. 2024 approximate":"Sajadimanesh approximate",
                 "TT198 manuscript-equation reconstruction":"TT198 reconstruction"}
        table(out/"related_work.tex",["Design","Qubits","T-count","T-depth"],
              [[aliases[r["design"]],r["reported_qubits"] or r["measured_source_qubits"],
                r["reported_T_count"] or r["measured_T_count"],
                r["reported_T_depth"] or r["measured_T_depth"]] for r in rows])
    print(out)


if __name__=="__main__":main()
