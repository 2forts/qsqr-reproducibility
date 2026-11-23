"""Numerical results must come from saved runs, never from manuscript constants."""
import os
# SDK SABRE trial defaults depend on QISKIT_NUM_PROCS.
for _name in ["QISKIT_NUM_PROCS","RAYON_NUM_THREADS","OMP_NUM_THREADS",
              "OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"]:
    os.environ.setdefault(_name,"1")
__version__ = "0.1.0"

