# Reference results

This directory provides the compact dataset for the reported arithmetic and resource comparisons. It is independent of the directory names chosen for individual local runs.

- `accuracy.csv` and `error_profiles.csv`: arithmetic metrics and per-input outputs/errors.
- `all_256_candidates.csv`, `pareto_front.csv`, and `selection_audit.json`: the stated three-signal LSB design space and selection objectives.
- `feature_information_ceiling.csv`: attainable accuracy from the evaluated signal sets.
- `logical_resources.csv`: source, native-basis, and Clifford+T resource accounting.
- `routing_summary.csv`: 408 summaries, each covering 100 seeds.
- `routing_paired_comparisons.csv`: paired differences under fixed compilation settings.
- `routing_raw.csv.gz`: all 40,800 original seed-level CSV records, including layouts, compressed without removing fields.
- `noise/`: analysis of the complete four-circuit calibrated-noise dataset.
- `application/`: coherent mean-encoding results and validation from the archived application run.
- `manifest.json`: the original main-run source/dependency/configuration provenance.
- `COVERAGE.json`: counts and consistency checks for the dataset actually supplied.

The wider experiment configuration schedules 1152 noisy cases. The supplied 448 cases cover the four reported models completely; the additional exploratory noise cases are not claimed as completed. Raw count records are also supplied under `m6_noise_analysis/data/`.

From the repository root:

```bash
sha256sum -c paper_results/SHA256SUMS
```

The original per-job caches can be retained locally for resuming runs. They are not required to read these reference tables or the compressed seed-level data.
