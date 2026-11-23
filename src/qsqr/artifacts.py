import csv
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import os
import subprocess
import time


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()


def save_json(path, value):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, indent=2, sort_keys=True, default=str) + "\n")
    tmp.replace(path)


def save_csv(path, rows):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text(""); return
    fields = list(dict.fromkeys(k for row in rows for k in row))
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: json.dumps(v, sort_keys=True) if isinstance(v, (dict, list, tuple))
                             else v for k, v in row.items()})


def manifest(config, root):
    packages = {}
    for name in ["qiskit","qiskit-aer","qiskit-ibm-runtime","numpy","scipy","sympy","matplotlib"]:
        packages[name] = importlib.metadata.version(name)
    source = {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
              for folder in ["src", "scripts", "configs", "data"] for p in (root/folder).rglob("*")
              if p.is_file() and not any(part=="__pycache__" or part.endswith(".egg-info")
                                         for part in p.parts)}
    for name in ["uv.lock","pyproject.toml"]:
        p=root/name
        if p.exists():source[name]=hashlib.sha256(p.read_bytes()).hexdigest()
    try:
        git = subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True,
                                      stderr=subprocess.DEVNULL).strip()
    except (OSError,subprocess.CalledProcessError):
        git = None
    environment={k:os.environ.get(k) for k in
                 ["QISKIT_NUM_PROCS","RAYON_NUM_THREADS","OMP_NUM_THREADS",
                  "OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","QSQR_SIMULATOR_MEMORY_MB",
                  "QSQR_STATEVECTOR_MAX_QUBITS"]}
    return {"created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),
            "python": platform.python_version(), "platform": platform.platform(),
            "packages": packages, "config": config, "source_sha256": source,
            "parallelism_environment":environment,
            "git_commit": git, "fingerprint": digest([config, packages, source,environment]),
            "execution_kind": "local_simulation_and_compilation",
            "hardware_execution": False}

