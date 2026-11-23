"""Export the complete manuscript-compatible circuit; no external input needed."""
import argparse
from pathlib import Path
from qiskit import qasm3
from qsqr.artifacts import save_json
from qsqr.circuits import boolean6
from qsqr.completion import modular_manuscript
from qsqr.reconstruction import mux9


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",default="results/reconstructed-circuits")
    args=parser.parse_args();out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    original=boolean6()
    (out/"06_qsqr_tt198_full_modular.qasm").write_text(qasm3.dumps(modular_manuscript()))
    (out/"06_qsqr_tt198_decomposed.qasm").write_text(qasm3.dumps(original.circuit))
    (out/"new_mux9_tt198.qasm").write_text(qasm3.dumps(mux9().circuit))
    save_json(out/"interface.json",{
        "inputs_LSB_first":original.inputs,"outputs_LSB_first":original.outputs,
        "clean_ancilla":original.clean,"initial_state":"outputs and auxiliary zero",
        "domain":original.domain,"author_historical_source":False,
        "status":"complete executable reconstruction compatible with manuscript equations/counts",
        "new_mux9_status":"new algebraic optimization; not the manuscript's original circuit"})
    print(out)


if __name__=="__main__":main()
