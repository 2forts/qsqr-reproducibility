"""Record reproducible Crossref metadata queries; screening remains explicit."""
import argparse
import datetime
import json
from pathlib import Path
import urllib.parse
import urllib.request

QUERIES=["approximate quantum square root","inexact quantum square root",
         "quantum integer square root reversible"]


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",default="results/literature")
    parser.add_argument("--rows",type=int,default=100)
    args=parser.parse_args()
    out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    results=[]
    for i,query in enumerate(QUERIES):
        url="https://api.crossref.org/works?"+urllib.parse.urlencode(
            {"query.bibliographic":query,"rows":min(1000,args.rows)})
        request=urllib.request.Request(url,headers={"User-Agent":"QSQR-reproducibility/0.1"})
        with urllib.request.urlopen(request,timeout=60) as response:
            raw=response.read()
        (out/f"crossref_query_{i}.json").write_bytes(raw)
        for item in json.loads(raw)["message"]["items"]:
            results.append({"query":query,"DOI":item.get("DOI"),
                            "title":item.get("title",[]),"URL":item.get("URL"),
                            "published":item.get("published"),
                            "screening_status":"NOT SCREENED"})
    record={"retrieved_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "database":"Crossref","queries":QUERIES,"rows_requested_per_query":args.rows,
            "results":results,
            "scope":"Metadata retrieval, not evidence for a first-and-only claim",
            "inclusion_criteria":"Dedicated approximate/inexact reversible integer square-root circuit; distinguish fixed-point numerical approximation"}
    (out/"search_record.json").write_text(json.dumps(record,indent=2))


if __name__=="__main__":main()
