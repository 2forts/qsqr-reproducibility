"""Merge distinct sharded run directories with identical scientific fingerprints."""
import argparse
import csv
import json
from pathlib import Path
from qsqr.artifacts import save_csv,save_json
from qsqr.resources import routing_summaries,paired_comparisons


def main():
    p=argparse.ArgumentParser()
    p.add_argument("inputs",nargs="+");p.add_argument("--output",required=True)
    args=p.parse_args()
    roots=[Path(s) for s in args.inputs];out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    manifests=[json.loads((r/"manifest.json").read_text()) for r in roots]
    if len({m["fingerprint"] for m in manifests})!=1:
        raise RuntimeError("Cannot merge different code/config/snapshot fingerprints")
    save_json(out/"manifest.json",manifests[0])
    for stage in ["routing","noise"]:
        rows={}
        for root in roots:
            for path in (root/"cache"/stage).glob("*.json"):
                row=json.loads(path.read_text())
                if path.name in rows and rows[path.name]!=row:raise RuntimeError("Conflicting cached job")
                rows[path.name]=row
                save_json(out/"cache"/stage/path.name,row)
        data=list(rows.values())
        save_csv(out/("routing_raw.csv" if stage=="routing" else "noise_results.csv"),data)
        if stage=="routing":
            save_csv(out/"routing_summary.csv",routing_summaries(data))
            save_csv(out/"routing_paired_comparisons.csv",paired_comparisons(data))
    save_json(out/"merge_record.json",{"inputs":args.inputs,"fingerprint":manifests[0]["fingerprint"],
                                      "status":"MERGED; run the normal command on this directory to check completeness"})


if __name__=="__main__":main()
