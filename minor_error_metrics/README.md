# TT198 arithmetic error profile

`tt198_error_profile.csv` contains all 64 ideal TT198 outputs, mathematical integer roots, signed errors, and absolute relative errors. The data are independently checked against the TT198 transfer function. `validation.json` records the metrics and the source CSV checksum.

From the repository root:

```bash
uv run --frozen python minor_error_metrics/make_figure.py
```

This regenerates `tt198_error_profile.pdf` and `tt198_error_profile.png`. The upper panel shows signed arithmetic error; the lower panel shows absolute relative error as a percentage. The relative-error panel excludes A=0 because the exact root is zero. The arithmetic output at zero is exact.

This is an ideal arithmetic profile, independent of the calibrated-noise study. `figure_error_profile.tex` supplies a LaTeX figure inclusion fragment.
