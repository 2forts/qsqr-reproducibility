import argparse
import itertools
import json
import os
from pathlib import Path
import sys
import traceback
from .artifacts import save_json, save_csv, manifest, digest
from .circuits import designs, sajadimanesh, classical_basis, boolean6
from .studies import (accuracy, search, applications, scalability, export_circuits,
                      provenance_audit, pareto_candidate_ids)
from .resources import logical, mapped, routing_summaries, paired_comparisons
from .topology import snapshot

STAGES=["snapshots","completion","accuracy","search","logical","routing","conventions","noise",
        "applications","scaling","literature","export","audit","plots"]


def resolve_config(root, profile):
    path=Path(profile)
    if not path.exists():path=root/"configs"/f"{profile}.json"
    config=json.loads(path.read_text())
    if "routing_seed_range" in config:
        config["routing_seeds"]=list(range(*config["routing_seed_range"]))
    return config


def jobs(config, catalog):
    route=[(catalog[name],topology,level,seed)
           for name,topology,level,seed in itertools.product(
               config["routing_designs"],config["topologies"],config["routing_levels"],
               config["routing_seeds"])]
    noise=[]
    for name in config["noise_designs"]:
        d=catalog[name]
        inputs=[a for a in d.domain if a<64]
        if config["noise_inputs"]!="all":inputs=[a for a in config["noise_inputs"] if a in inputs]
        for a,seed in itertools.product(inputs,config["noise_seeds"]):
            noise.append((d,a,seed))
    return route,noise


def run(args):
    root=Path(__file__).resolve().parents[2]
    cfg=resolve_config(root,args.profile)
    ds=designs()
    if args.external_manifest:
        from .external import load_manifest
        ds+=load_manifest(args.external_manifest)
        cfg["external_inputs"]=[{"name":d.name,"inputs":d.inputs,"outputs":d.outputs,
                                 "domain":d.domain,"metadata":d.metadata}
                                for d in ds if d.metadata["kind"]=="external_author_circuit"]
    catalog={d.name:d for d in ds}
    if cfg.get("route_pareto_candidates",False):
        selected=pareto_candidate_ids(cfg)
        for tt in selected:
            d=boolean6(tt)
            if d.name not in catalog:ds.append(d);catalog[d.name]=d
        cfg["routing_designs"]=list(dict.fromkeys(
            cfg["routing_designs"]+[boolean6(tt).name for tt in selected]))
        cfg["routed_pareto_candidate_ids"]=selected
    routing_jobs,noise_jobs=jobs(cfg,catalog)
    if args.command=="plan":
        print(json.dumps({"profile":cfg["name"],"designs":list(catalog),
                          "routing_jobs":len(routing_jobs),"noise_jobs":len(noise_jobs),
                          "shots_per_noise_job":cfg["noise_shots"],
                          "runtime_missing_inputs":[],
                          "historical_unknowns":["original source and 373-CNOT reference",
                              "original nonuniform distributions/selection details","original manual graph file"],
                          "reconstructed_TT198_source_supplied":True,
                          "hardware_jobs_submitted":0},indent=2));return
    out=Path(args.output or root/"results"/cfg["name"]);out.mkdir(parents=True,exist_ok=True)
    current=manifest(cfg,root)
    manifest_path=out/"manifest.json"
    if manifest_path.exists():
        previous=json.loads(manifest_path.read_text())
        if previous["fingerprint"]!=current["fingerprint"]:
            raise RuntimeError("Code/config/snapshot changed. Use a NEW output directory to avoid mixing results.")
    save_json(manifest_path,current)
    stages=STAGES if args.stages=="all" else args.stages.split(",")
    unknown=set(stages)-set(STAGES)
    if unknown:raise ValueError(f"Unknown stages: {unknown}")
    status_path=out/"run_status.json"
    status=json.loads(status_path.read_text()) if status_path.exists() else {}
    for stage in stages:
        print(f"START {stage}",flush=True)
        status[stage]={"status":"RUNNING"};save_json(status_path,status)
        try:
            if stage=="snapshots":
                for name in ["brisbane","sherbrooke","torino"]:snapshot(root,name)
                # Snapshot export changes source hashes on the first run.
                current=manifest(cfg,root);save_json(manifest_path,current)
            elif stage=="completion":
                from .completion import completion_study
                completion_study(out)
            elif stage=="accuracy":accuracy(ds,out)
            elif stage=="search":search(cfg,out,cfg["compile_all_candidates"])
            elif stage=="logical":
                save_csv(out/"logical_resources.csv",[logical(d,l) for d in ds for l in [0,1,2,3]])
            elif stage=="routing":
                rows=[];expected=len(routing_jobs)
                for i,(d,topology,level,seed) in enumerate(routing_jobs):
                    if i%args.shard_count!=args.shard_index:continue
                    if args.limit_jobs is not None and len(rows)>=args.limit_jobs:break
                    key=digest([current["fingerprint"],d.name,topology,level,seed])
                    path=out/"cache"/"routing"/f"{key}.json"
                    if path.exists():row=json.loads(path.read_text())
                    else:
                        row=mapped(d,topology,level,seed,cfg.get("synthetic_topology_size",36))
                        save_json(path,row)
                    rows.append(row)
                    if len(rows)%10==0:print(f"  routing {len(rows)}/{expected}",flush=True)
                save_csv(out/"routing_raw.csv",rows)
                save_csv(out/"routing_summary.csv",routing_summaries(rows))
                save_csv(out/"routing_paired_comparisons.csv",paired_comparisons(rows))
                status[stage]={"status":"COMPLETE" if len(rows)==expected else "PARTIAL",
                               "completed_jobs":len(rows),"expected_jobs":expected}
            elif stage=="conventions":
                from .conventions import convention_study
                convention_study(out)
            elif stage=="noise":
                from .noise import noisy_case,prepared_native
                from .runtime import fake_backend
                rows=[];preparations={};backend=fake_backend(cfg["noise_backend"])
                for i,(d,a,seed) in enumerate(noise_jobs):
                    if i%args.shard_count!=args.shard_index:continue
                    if args.limit_jobs is not None and len(rows)>=args.limit_jobs:break
                    key=digest([current["fingerprint"],d.name,a,seed,cfg["noise_shots"]])
                    path=out/"cache"/"noise"/f"{key}.json"
                    if path.exists():row=json.loads(path.read_text())
                    else:
                        if d.name not in preparations:
                            preparations[d.name]=prepared_native(d,backend)
                        expected=classical_basis(d,a)[0]
                        row=noisy_case(d,a,expected,cfg["noise_shots"],seed,
                                       cfg["noise_backend"],preparations[d.name])
                        save_json(path,row)
                    rows.append(row);print(f"  noise {len(rows)}/{len(noise_jobs)}",flush=True)
                save_csv(out/"noise_results.csv",rows)
                status[stage]={"status":"COMPLETE" if len(rows)==len(noise_jobs) else "PARTIAL",
                               "completed_jobs":len(rows),"expected_jobs":len(noise_jobs)}
            elif stage=="applications":applications(ds,out,cfg)
            elif stage=="scaling":scalability(cfg,out)
            elif stage=="literature":
                from .literature import reported_table
                reported_table(out)
            elif stage=="export":export_circuits(ds,out)
            elif stage=="audit":provenance_audit(ds,out)
            elif stage=="plots":
                from .plots import generate
                generate(out)
            if status[stage]["status"]=="RUNNING":
                status[stage]={"status":"COMPLETE"}
        except Exception as exc:
            status[stage]={"status":"FAILED","exception":str(exc)}
            save_json(status_path,status)
            raise
        save_json(status_path,status)
        print(f"END {stage}: {status[stage]['status']}",flush=True)
    # Human-readable index is deliberately an execution record, not a rebuttal.
    text=["# Experiment execution record","",
          "This file records executed stages. It does not assert original manuscript claims.",
          "",f"Profile: {cfg['name']}", "", "| Stage | Status |","|---|---|"]
    for name in STAGES:text.append(f"| {name} | {status.get(name,{}).get('status','NOT RUN')} |")
    text+=["","Full statistical profile must be run before using full-study conclusions.",
           "See provenance_audit.json for missing original inputs and source discrepancies."]
    (out/"RUN_RECORD.md").write_text("\n".join(text)+"\n")


def main():
    parser=argparse.ArgumentParser(description="Auditable QSQR reviewer experiments")
    parser.add_argument("command",choices=["plan","run"])
    parser.add_argument("--profile",default="quick")
    parser.add_argument("--output")
    parser.add_argument("--stages",default="all")
    parser.add_argument("--limit-jobs",type=int)
    parser.add_argument("--shard-count",type=int,default=1)
    parser.add_argument("--shard-index",type=int,default=0)
    parser.add_argument("--external-manifest")
    args=parser.parse_args()
    if args.shard_count<1 or not 0<=args.shard_index<args.shard_count:
        parser.error("Require 0 <= shard-index < shard-count")
    run(args)


if __name__=="__main__":main()
