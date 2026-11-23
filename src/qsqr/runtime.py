"""Local imports, including a documented workaround for procfs-less containers."""
import importlib
import os
from types import SimpleNamespace
from unittest.mock import patch


def import_aer():
    import psutil
    try:
        psutil.virtual_memory()
    except (FileNotFoundError, PermissionError):
        # This is an explicit simulator memory cap, not a hardware measurement.
        cap = int(os.environ.get("QSQR_SIMULATOR_MEMORY_MB", "2048"))
        with patch.object(psutil, "virtual_memory",
                          return_value=SimpleNamespace(total=cap * 1024**2)):
            return importlib.import_module("qiskit_aer")
    return importlib.import_module("qiskit_aer")


def fake_backend(name="brisbane"):
    import_aer()
    provider = importlib.import_module("qiskit_ibm_runtime.fake_provider")
    classes = {"brisbane": "FakeBrisbane", "sherbrooke": "FakeSherbrooke",
               "montreal": "FakeMontrealV2", "torino": "FakeTorino"}
    return getattr(provider, classes[name])()

