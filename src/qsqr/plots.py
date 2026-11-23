import csv
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def generate(out):
    directory=out/"figures";directory.mkdir(exist_ok=True)
    source=out/"error_profiles.csv"
    if source.exists():
        rows=list(csv.DictReader(source.open()))
        fig,axes=plt.subplots(2,1,figsize=(8,5),sharex=True,layout="constrained")
        for name in ["tt198","tt170","tt255"]:
            r=[r for r in rows if r["design"]==name and r["domain_limit"]=="64"]
            axes[0].plot([int(v["A"]) for v in r],[float(v["error"]) for v in r],".-",label=name)
        axes[0].set_ylabel("Signed integer error")
        axes[0].legend(ncol=3,loc="upper center",bbox_to_anchor=(.5,1.18))
        r=[r for r in rows if r["design"]=="tt198" and r["domain_limit"]=="64" and r["relative_error"]]
        axes[1].plot([int(v["A"]) for v in r],[float(v["relative_error"]) for v in r],".-")
        axes[1].set(xlabel="Radicand A",ylabel="Relative error (q > 0)")
        fig.savefig(directory/"arithmetic_error.png",dpi=180);plt.close(fig)
    source=out/"all_256_candidates.csv"
    if source.exists():
        rows=list(csv.DictReader(source.open()));fig,ax=plt.subplots(figsize=(7,4),layout="constrained")
        cloud=ax.scatter([float(r["proxy"]) for r in rows],[float(r["aggregate_absolute_bias"]) for r in rows],
                         c=[float(r["MAE"]) for r in rows],cmap="viridis",s=18)
        fig.colorbar(cloud,ax=ax,label="Mean absolute error")
        target=rows[198]
        ax.scatter([float(target["proxy"])],[float(target["aggregate_absolute_bias"])],
                   marker="*",s=170,c="red",label="TT198")
        ax.set(xlabel="Explicit reversible-gate proxy",ylabel="Sum of absolute distribution biases")
        ax.legend();fig.savefig(directory/"candidate_tradeoffs.png",dpi=180);plt.close(fig)
    source=out/"routing_raw.csv"
    if source.exists():
        rows=list(csv.DictReader(source.open()))
        for topology in sorted({r["topology"] for r in rows}):
            subset=[r for r in rows if r["topology"]==topology]
            names=sorted({r["design"] for r in subset})
            fig,ax=plt.subplots(figsize=(max(7,len(names)*.45),5),layout="constrained")
            ax.boxplot([[float(r["routed_swaps"]) for r in subset if r["design"]==n] for n in names],
                       tick_labels=names)
            ax.tick_params(axis="x",labelrotation=85)
            ax.set(ylabel="Routing SWAP count",title=topology+"; optimisation levels pooled for display only")
            fig.savefig(directory/f"routing_{topology}.png",dpi=180);plt.close(fig)
