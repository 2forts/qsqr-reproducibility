"""Optional actual-hardware submission. Dry-run is the default; no jobs run here."""
import argparse
import json
from pathlib import Path
from qiskit import ClassicalRegister,transpile,qasm3
from qsqr.circuits import boolean6


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--backend",required=True)
    p.add_argument("--inputs",type=int,nargs="+",default=[0,2,5,17,31,63])
    p.add_argument("--shots",type=int,default=4096)
    p.add_argument("--output",default="results/hardware")
    p.add_argument("--submit",action="store_true",
                   help="Explicitly authorizes remote job submission and associated account use")
    args=p.parse_args()
    if any(a<0 or a>63 for a in args.inputs):p.error("Inputs must lie in 0..63")
    out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    if not args.submit:
        plan={"backend":args.backend,"inputs":args.inputs,"shots":args.shots,
              "submitted":False,"circuits":"TT198 computational-basis cases",
              "next_step":"Set up IBM credentials locally and explicitly add --submit"}
        (out/"submission_plan.json").write_text(json.dumps(plan,indent=2))
        print(json.dumps(plan,indent=2));return
    from qsqr.runtime import import_aer
    import_aer()
    from qiskit_ibm_runtime import QiskitRuntimeService,SamplerV2
    service=QiskitRuntimeService()
    backend=service.backend(args.backend)
    circuits=[]
    for a in args.inputs:
        d=boolean6();q=d.circuit.copy_empty_like()
        for j in d.inputs:
            if (a>>j)&1:q.x(j)
        q.compose(d.circuit,inplace=True)
        c=ClassicalRegister(3,"result");q.add_register(c)
        for bit,target in zip(d.outputs,c):q.measure(bit,target)
        circuits.append(transpile(q,backend=backend,optimization_level=1,seed_transpiler=42))
    sampler=SamplerV2(mode=backend)
    job=sampler.run(circuits,shots=args.shots)
    (out/"job.json").write_text(json.dumps({"job_id":job.job_id(),"backend":args.backend,
                                           "inputs":args.inputs,"shots":args.shots},indent=2))
    result=job.result()
    rows=[{"A":a,"counts":r.data.result.get_counts()} for a,r in zip(args.inputs,result)]
    (out/"counts.json").write_text(json.dumps(rows,indent=2))


if __name__=="__main__":main()
