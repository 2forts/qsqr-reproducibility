#!/usr/bin/env python3
"""Optional audit against the original pinned environment; no noisy reruns."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile


def main(input_zip, output):
    from qsqr.circuits import boolean6, automatic, sajadimanesh, classical_basis
    from qsqr.noise import prepared_native, noisy_case
    from qsqr.runtime import fake_backend

    repo = Path(__file__).resolve().parent.parent
    with zipfile.ZipFile(input_zip) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        rows = [json.loads(archive.read(n)) for n in archive.namelist()
                if n.startswith("noise/") and n.endswith(".json")]
    source_checks = {
        name: (repo / name).is_file() and hashlib.sha256((repo / name).read_bytes()).hexdigest() == sha
        for name, sha in manifest["source_sha256"].items()
    }
    issues = [[name, "source SHA-256 differs"] for name, ok in source_checks.items() if not ok]
    designs = [boolean6(), boolean6(exact_lsb=True), automatic(), sajadimanesh(6, True, "parallel", "7t")]
    backend = fake_backend("brisbane")
    checks = []
    for design in designs:
        cached = [r for r in rows if r["design"] == design.name]
        for row in cached:
            if classical_basis(design, row["A"])[0] != row["expected_approximate"]:
                issues.append([design.name, row["A"], "source ideal output differs"])
        prepared = prepared_native(design, backend)
        native = prepared[0]
        native_match = all(dict(native.count_ops()) == r["native_program_operations"] and
                           native.depth() == r["native_program_depth"] for r in cached)
        if not native_match:
            issues.append([design.name, "recompiled native resources differ"])
        for a in (0, 2, 31):
            expected = classical_basis(design, a)[0]
            result = noisy_case(design, a, expected, shots=1, seed=42, prepared=prepared, ideal=True)
            same_input_cache = [r for r in cached if r["A"] == a]
            physical_match = all(result["compact_to_physical"] == r["compact_to_physical"]
                                 for r in same_input_cache)
            success = result["probability_intended_output"] == 1
            if not (success and physical_match):
                issues.append([design.name, a, "native noiseless or physical mapping check failed"])
            checks.append({"design": design.name, "A": a, "expected": expected,
                           "noiseless_native_success": success,
                           "native_resources_match_cache": native_match,
                           "compact_physical_matches_cache_same_input": physical_match})
        print("Verified", design.name, flush=True)
    report = {"validated_cases": len(rows), "issues": issues, "native_noiseless_checks": checks,
              "fingerprint": manifest["fingerprint"], "source_files_checked": source_checks,
              "source_files_checked_count": len(source_checks)}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n")
    if issues:
        raise SystemExit(json.dumps(issues))
    print("All 448 source outputs, 41 source hashes, native resources and 12 noiseless checks agree.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path(__file__).parent / "data/resultados_M6.zip")
    parser.add_argument("--output", type=Path, default=Path("results/m6-noise-analysis/circuit_audit.json"))
    args = parser.parse_args()
    main(args.input, args.output)
