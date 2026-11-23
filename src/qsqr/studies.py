import itertools
import math
from pathlib import Path
import numpy as np
from qiskit import qasm3
from .artifacts import save_csv, save_json
from .boolean import (approx, exact, features, index, cube_signature,
                      optimal_esop3_all, majority_table, esop, cube_cost)
from .circuits import (classical_basis, boolean6, automatic, extended,
                       sajadimanesh, munoz, preserving_wrapper)
from .metrics import error_metrics, product_distribution, nondominated
from .resources import logical


def pareto_candidate_ids(config):
    probabilities=[product_distribution(p) for p in config["design_distributions"].values()]
    reference=np.array([exact(a) for a in range(64)])
    costs=optimal_esop3_all()[1]
    rows=[]
    for tt in range(256):
        error=np.array([approx(a,tt) for a in range(64)])-reference
        rows.append({"MAE":float(np.mean(abs(error))),
                     "aggregate_absolute_bias":sum(abs(float(np.dot(p,error))) for p in probabilities),
                     "proxy":costs[tt]})
    keep=nondominated(rows,config["pareto_objectives"])
    return [i for i,v in enumerate(keep) if v]


def accuracy(designs, out):
    profiles=[]; rows=[]
    for d in designs:
        for upper_limit in [32,64]:
            domain=list(range(upper_limit))
            if not set(domain).issubset(d.domain):continue
            values=[classical_basis(d,a)[0] for a in domain]
            row={"design":d.name,"evaluation_domain":f"0..{upper_limit-1}",
                 "native_domain_max":max(d.domain),
                 **error_metrics(values,domain,full_scale=7)}
            maximum=exact(domain[-1])
            row["domain_MAX_exact_root"]=maximum
            row["NMED_domain_max_exact_root"]=row["MED"]/maximum
            rows.append(row)
            for a,y in zip(domain,values):
                ref=exact(a); error=y-ref
                profiles.append({"design":d.name,"domain_limit":upper_limit,
                                 "A":a,"reference":ref,"output":y,"error":error,
                                 "relative_error":abs(error)/ref if ref else None})
    for upper_limit in [32,64]:
        domain=list(range(upper_limit))
        pmf=np.zeros((len(domain),8))
        for i,a in enumerate(domain):
            q2,q1=features(a,("Q2","Q1"))
            base=4*q2+2*q1
            pmf[i,base:base+2]=.5
        rows.append({"design":"fair_random_lsb_analytic",
                     "evaluation_domain":f"0..{upper_limit-1}",
                     "semantics":"probabilistic comparator; not a clean unitary oracle",
                     **error_metrics(pmf,domain,full_scale=7)})
    save_csv(out/"accuracy.csv",rows)
    save_csv(out/"error_profiles.csv",profiles)
    return rows


def search(config, out, compile_all=True):
    domain=list(range(64))
    distributions=config["design_distributions"]
    probabilities={name:product_distribution(p) for name,p in distributions.items()}
    paths,costs=optimal_esop3_all()
    rows=[]
    for tt in range(256):
        values=[approx(a,tt) for a in domain]
        m=error_metrics(values,domain)
        biases={name:float(np.dot(p,np.array(values)-np.array([exact(a) for a in domain])))
                for name,p in probabilities.items()}
        row={"tt":tt,"truth_bits_address_0_to_7":"".join(str((tt>>i)&1) for i in range(8)),
             "cubes":paths[tt],"proxy":costs[tt],"MAE":m["MAE"],
             "exact_outputs":round(m["exact_rate"]*64),"uniform_bias":m["bias"],
             "aggregate_absolute_bias":sum(abs(v) for v in biases.values()),
             **{f"bias_{name}":v for name,v in biases.items()}}
        if compile_all:
            r=logical(boolean6(tt))
            row.update(logical_cx=r["native_cx"],logical_depth=r["native_depth"],
                       T_count=r["T_count"],T_depth=r["T_depth_dependency"])
        rows.append(row)
    objectives=config["pareto_objectives"]
    keep=nondominated(rows,objectives)
    for row,selected in zip(rows,keep):
        row["pareto"]=bool(selected)
    front=[row for row in rows if row["pareto"]]
    best=min(front,key=lambda r:(r["aggregate_absolute_bias"],r["proxy"],r["tt"]))
    save_csv(out/"all_256_candidates.csv",rows)
    save_csv(out/"pareto_front.csv",front)
    save_json(out/"selection_audit.json",{
        "distribution_provenance":config["distribution_provenance"],
        "original_distributions_known":False,
        "original_selection_reproduced":False,
        "stated_new_distributions":distributions,
        "feature_order_MSB_first":["Q2","Q1","A0"],
        "index":"4*Q2 + 2*Q1 + A0; bit i of integer TT is output at address i",
        "TT198_expression":"Q1 XOR (A0 AND NOT Q2)",
        "proxy":"sum Qiskit level-0 MCX CNOT counts + 0.01 per explicit X",
        "ESOP3_algorithm":"exact shortest path over 256 XOR signatures and 27 cubes",
        "pareto_minimization_objectives":objectives,
        "new_selection":best["tt"],"TT198_on_new_front":bool(keep[198]),
        "TT198":rows[198],"maximum_exact_outputs":max(r["exact_outputs"] for r in rows),
        "max_accuracy_candidate_count":sum(r["exact_outputs"]==36 for r in rows)})
    sensitivity=[]
    for p in [.1,.25,.5,.75,.9]:
        w=product_distribution([p]*6)
        for tt in range(256):
            sensitivity.append({"tt":tt,"all_input_bit_probabilities":p,
                                **error_metrics([approx(a,tt) for a in domain],domain,w)})
    save_csv(out/"distribution_sensitivity.csv",sensitivity)
    extended_rows=[]
    for extra in [(),("A1",),("A1","A2"),("A1","A2","A3"),("A1","A2","A3","A4")]:
        names=("Q2","Q1","A0",*extra)
        table,ceiling,counts=majority_table(names)
        extended_rows.append({"features":names,"uniform_accuracy_upper_bound":ceiling/64,
                              "optimal_exact_outputs":ceiling,"cell_counts":counts,
                              "majority_table":table,
                              "functions_in_basis":str(1 << (1 << len(names)))})
    save_csv(out/"feature_information_ceiling.csv",extended_rows)
    return rows


def applications(designs, out, config=None):
    # Fixed, fully enumerated geometric use case, not tuned to select TT198.
    points=np.array(list(itertools.product(range(6),repeat=2)),dtype=int)
    prototypes=np.array([[0,0],[0,5],[5,0],[5,5]],dtype=int)
    distances=((points[:,None,:]-prototypes[None,:,:])**2).sum(axis=2)
    truth=distances.argmin(axis=1)
    baseline=np.vectorize(exact)(distances).argmin(axis=1)
    rows=[]; decisions=[]; sequences=[]; batch_rows=[]
    for d in designs:
        domain=[a for a in d.domain if a<64]
        values={a:classical_basis(d,a)[0] for a in domain}
        distributions=(config or {}).get("design_distributions",{"uniform":[.5]*6})
        for name,probs in distributions.items():
            p=product_distribution(probs,domain)
            errors=np.array([values[a]-exact(a) for a in domain],dtype=float)
            bias=float(np.dot(p,errors))
            variance=float(np.dot(p,(errors-bias)**2))
            for batch_size in [1,4,16,64,256,1024]:
                batch_rows.append({"design":d.name,"distribution":name,
                                   "batch_size":batch_size,
                                   "mean_error_bias":bias,
                                   "mean_error_RMSE":math.sqrt(bias*bias+variance/batch_size),
                                   "model":"IID radicands; exact analytical moments of mean approximate-minus-exact root",
                                   "hardware_noise_included":False,
                                   "domain_max":max(domain)})
        for side in [4,6]:
            grid=np.array(list(itertools.product(range(side),repeat=2)),dtype=int)
            proto=np.array([[0,0],[0,side-1],[side-1,0],[side-1,side-1]],dtype=int)
            squared=((grid[:,None,:]-proto[None,:,:])**2).sum(axis=2)
            if all(a in values for a in np.unique(squared)):
                truth_class=squared.argmin(axis=1)
                reference_class=np.vectorize(exact)(squared).argmin(axis=1)
                distorted=np.vectorize(values.__getitem__)(squared)
                predicted=distorted.argmin(axis=1)
                rows.append({"design":d.name,"application":f"quantized_nearest_prototype_{side}x{side}",
                             "samples":len(grid),"max_radicand":int(squared.max()),
                             "agreement_with_squared_distance":float((predicted==truth_class).mean()),
                             "agreement_with_exact_isqrt":float((predicted==reference_class).mean()),
                             "tie_policy":"smallest prototype index",
                             "exact_isqrt_agreement_with_squared_distance":float((reference_class==truth_class).mean()),
                             "note":"synthetic complete integer grid; no claim of clinical or real-world validation"})
        for a in domain:
            for threshold in range(8):
                decisions.append({"design":d.name,"A":a,"threshold":threshold,
                                  "exact_decision":int(exact(a)<=threshold),
                                  "approx_decision":int(values[a]<=threshold),
                                  "decision_flip":int((exact(a)<=threshold)!=(values[a]<=threshold))})
        # Exhaustive two-call composition, with no unjustified unbiasedness assumption.
        if all(y in values for y in values.values()):
            for a in domain:
                y=values[a]
                sequences.append({"design":d.name,"A":a,"first_output":y,
                                  "second_output":values[y],
                                  "exact_composition":exact(exact(a)),
                                  "composition_error":values[y]-exact(exact(a))})
        # Square-root tone mapping: exact integer transform is the reference.
        image=np.tile(np.arange(64,dtype=int),(64,1))
        if max(domain)==63:
            expected=np.vectorize(exact)(image)/7
            generated=np.vectorize(values.__getitem__)(image)/7
            mse=float(np.mean((generated-expected)**2))
            from scipy.ndimage import gaussian_filter
            mu1=gaussian_filter(expected,1.5);mu2=gaussian_filter(generated,1.5)
            v1=gaussian_filter(expected**2,1.5)-mu1**2
            v2=gaussian_filter(generated**2,1.5)-mu2**2
            cov=gaussian_filter(expected*generated,1.5)-mu1*mu2
            ssim=((2*mu1*mu2+.01**2)*(2*cov+.03**2)/
                  ((mu1**2+mu2**2+.01**2)*(v1+v2+.03**2))).mean()
            rows.append({"design":d.name,"application":"synthetic_square_root_tone_map",
                         "MSE":mse,"PSNR_dB":10*math.log10(1/mse) if mse else "inf",
                         "SSIM":float(ssim),"SSIM_parameters":"Gaussian sigma=1.5, C1=.01^2 C2=.03^2; reflect boundaries",
                         "reference":"exact integer-isqrt transform; not perceptual ground truth"})
    save_csv(out/"application_metrics.csv",rows)
    save_csv(out/"threshold_decisions.csv",decisions)
    save_csv(out/"two_call_composition.csv",sequences)
    save_csv(out/"mean_root_estimation.csv",batch_rows)
    from .composition import threshold_oracle
    from .circuits import Design
    coherent=[]
    for d in designs:
        if d.name in ["tt198","boolean_exact_q0","exact_fprm_6","mux9_tt198","mux9_exact_q0"]:
            q=threshold_oracle(d,3)
            composed=Design(d.name+"_threshold3",q,d.inputs,[q.num_qubits-1],d.domain,
                            [*d.outputs,*d.clean],True,
                            {"kind":"compute_compare_uncompute","unitary":True})
            coherent.append(logical(composed))
    save_csv(out/"coherent_composition.csv",coherent)
    return rows


def scalability(config, out):
    rows=[]
    for n in config["scaling_widths"]:
        d=automatic(n,"fprm")
        values=[classical_basis(d,a)[0] for a in d.domain]
        if values != [exact(a) for a in d.domain]:
            raise AssertionError(f"Scalability circuit failed at n={n}")
        rows.append({"n":n,"truth_table_rows":1<<n,"synthesis":"FPRM polarities all for n<=6, positive polarity thereafter",
                     **logical(d)})
    save_csv(out/"scalability.csv",rows)
    save_json(out/"search_complexity.json",[
        {"feature_count":k,"truth_table_rows":1<<k,
         "number_of_boolean_functions":str(1 << (1<<k)),
         "scope":"full enumeration becomes prohibitive; majority classifier avoids function enumeration"}
        for k in range(1,9)])


def export_circuits(designs, out):
    directory=out/"circuits";directory.mkdir(parents=True,exist_ok=True)
    specs=[]
    for d in designs:
        path=directory/f"{d.name}.qasm"
        path.write_text(qasm3.dumps(d.circuit))
        specs.append({"name":d.name,"qasm3":str(path.relative_to(out)),
                      "input_bits_LSB_first":d.inputs,"output_bits_LSB_first":d.outputs,
                      "clean_bits":d.clean,"domain":d.domain,
                      "preserves_input":d.preserves_input,"metadata":d.metadata})
    save_json(directory/"index.json",specs)


def provenance_audit(designs, out):
    checks=[]
    for d in designs:
        if d.metadata["kind"]=="published_architecture_reimplementation":
            if d.metadata.get("unitary") and all(i.operation.name in ["x","cx","ccx","mcx","swap"]
                                                 for i in d.circuit.data):
                dirty=[];mismatches=[]
                for a in d.domain:
                    value,state=classical_basis(d,a)
                    if any((state>>q)&1 for q in d.clean):dirty.append(a)
                    if "exact" in d.name and value!=exact(a):mismatches.append(a)
                checks.append({"design":d.name,"dirty_auxiliary_inputs":dirty,
                               "exact_function_mismatches":mismatches,
                               "gate_level_reproduction":False})
    # Expose, rather than silently fix, the four-bit example discrepancy.
    d=sajadimanesh(4,True)
    checks.append({"source_case":"2024 paper Fig.8, 4-bit radicand A=5",
                   "reported_approximate_output":3,"text_preserve_first_QCAS_output":classical_basis(d,5)[0],
                   "status":"requires author circuit to resolve convention/implementation discrepancy"})
    save_json(out/"provenance_audit.json",{
        "manuscript_reported_TT198":{"source_CX":15,"source_CCX":12,"source_X":10,
                                   "logical_CX":87,"logical_depth":125,
                                   "mapped_CX":172,"mapped_depth":191,"routing_SWAPS":29},
        "reconstructed_TT198_logical":logical(boolean6()),
        "reported_depth_measured_matches":logical(boolean6())["native_depth"]==125,
        "compatible_reconstruction_supplied":True,
        "runtime_missing_inputs":[],
        "original_373_CNOT_reference_available":False,
        "original_product_distributions_available":False,
        "original_manual_coupling_map_available":False,
        "original_author_QASM_available":False,
        "original_claims_verified_by_this_run":False,
        "architecture_checks":checks,
        "policy":"New defined experiments can replace unclear comparisons; unavailable originals are never fabricated."})
