#!/usr/bin/env python3
"""Plot the saved ideal TT198 arithmetic profile; no quantum simulation."""
from pathlib import Path
import csv
import math
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

root = Path(__file__).resolve().parent
rows = list(csv.DictReader((root / "tt198_error_profile.csv").open()))
assert [int(r["A"]) for r in rows] == list(range(64))
inputs = [int(r["A"]) for r in rows]
errors = [int(r["error"]) for r in rows]
relative = [100 * abs(int(r["error"])) / math.isqrt(int(r["A"])) for r in rows[1:]]
plt.rcParams.update({"font.family": "DejaVu Serif", "font.size": 10,
                     "axes.titlesize": 10, "pdf.fonttype": 42, "ps.fonttype": 42})
fig, axes = plt.subplots(2, 1, figsize=(6.6, 4.3), sharex=True, layout="constrained")
for ax, x, y in ((axes[0], inputs, errors), (axes[1], inputs[1:], relative)):
    marker, stems, baseline = ax.stem(x, y, basefmt=" ")
    plt.setp(marker, color="#1454b4", markersize=3.5)
    plt.setp(stems, color="#1454b4", linewidth=1.0)
    ax.axhline(0, color="#666666", linewidth=0.7, zorder=0)
    ax.grid(axis="y", color="#d9d9d9", linewidth=0.5)
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_xlim(-0.8, 63.8)
axes[0].set_title("(a) Signed arithmetic error", loc="left")
axes[0].set_ylabel(r"$e(A)$")
axes[0].set_yticks([-1, 0, 1], [r"$-1$", "0", r"$+1$"])
axes[0].set_ylim(-1.25, 1.25)
axes[1].set_title("(b) Absolute relative error", loc="left")
axes[1].set_ylabel("Relative error (%)")
axes[1].set_yticks([0, 25, 50, 75, 100])
axes[1].set_ylim(-5, 108)
axes[1].set_xticks([0, 8, 16, 24, 32, 40, 48, 56, 63])
axes[1].set_xlabel(r"Radicand $A$")
fig.savefig(root / "tt198_error_profile.pdf", metadata={"Title": "TT198 ideal arithmetic error profile", "Creator": "minor_error_metrics/make_figure.py"})
fig.savefig(root / "tt198_error_profile.png", dpi=400)
plt.close(fig)
print("Saved", root / "tt198_error_profile.pdf")
