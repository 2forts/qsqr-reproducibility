"""Explicit adapter for the unavailable author circuits; never substitute silently."""
import hashlib
import json
from pathlib import Path
from qiskit import qasm2, qasm3, qpy
from .circuits import Design


def load_manifest(path):
    path=Path(path)
    entries=json.loads(path.read_text())
    result=[]
    for item in entries:
        source=path.parent/item["file"]
        raw=source.read_bytes()
        actual=hashlib.sha256(raw).hexdigest()
        if actual!=item["sha256"]:
            raise ValueError(f"External circuit hash mismatch: {source}")
        if source.suffix==".qpy":
            with source.open("rb") as f:circuit=qpy.load(f)[0]
        elif raw.lstrip().startswith(b"OPENQASM 3"):
            circuit=qasm3.loads(raw.decode())
        else:
            circuit=qasm2.loads(raw.decode())
        result.append(Design(item["name"],circuit,item["inputs"],item["outputs"],
                             item["domain"],item["clean"],item["preserves_input"],
                             {"kind":"external_author_circuit",
                              "source":item["provenance"],"sha256":actual,
                              "unitary":item["unitary"],"remainder":item["remainder"]}))
    return result
