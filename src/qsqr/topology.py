from pathlib import Path
import hashlib
import json
import shutil
from qiskit.transpiler import CouplingMap
from .runtime import fake_backend
from .artifacts import save_json


def snapshot(root, name="brisbane"):
    backend = fake_backend(name)
    directory = Path(backend.dirname)
    dest = Path(root)/"data"/"backends"/name
    dest.mkdir(parents=True, exist_ok=True)
    files = {}
    for p in directory.glob("*.json"):
        raw = p.read_bytes(); sha = hashlib.sha256(raw).hexdigest()
        target = dest/p.name
        if target.exists() and target.read_bytes() != raw:
            raise RuntimeError(f"Frozen backend differs from installed snapshot: {target}")
        if not target.exists():
            shutil.copyfile(p, target)
        files[p.name] = sha
    edges = sorted({tuple(sorted(e)) for e in backend.coupling_map.get_edges()})
    save_json(dest/"provenance.json", {
        "class": type(backend).__name__, "package": "qiskit-ibm-runtime==0.51.0",
        "url": "https://github.com/Qiskit/qiskit-ibm-runtime/tree/0.51.0/qiskit_ibm_runtime/fake_provider/backends",
        "files_sha256": files, "n_qubits": backend.num_qubits,
        "undirected_edges": edges, "directed_native_edges": sorted(backend.coupling_map.get_edges()),
        "native_basis": sorted(backend.operation_names),
        "calibration_scope": "historical bundled snapshot, not current hardware",
        "license": "Apache-2.0; see THIRD_PARTY_NOTICES.md"})
    return backend


def coupling(name, size=36):
    if name in ("brisbane","sherbrooke","torino"):
        backend = fake_backend(name)
        edges = {tuple(sorted(e)) for e in backend.coupling_map.get_edges()}
        return CouplingMap([list(e) for a,b in sorted(edges) for e in [(a,b),(b,a)]])
    if name == "line":
        return CouplingMap.from_line(size, bidirectional=True)
    if name == "grid":
        width = max(2, int(size**.5+.999))
        return CouplingMap.from_grid(width,width,bidirectional=True)
    raise ValueError(name)


def validate_custom(path, name="brisbane"):
    raw = json.loads(Path(path).read_text())
    edges = {tuple(sorted(e)) for e in raw["edges"]}
    official = {tuple(sorted(e)) for e in coupling(name).get_edges()}
    return {"equal": edges == official, "missing": sorted(official-edges),
            "extra": sorted(edges-official)}

