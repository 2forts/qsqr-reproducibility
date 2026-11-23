import math
import numpy as np
import pytest
from qiskit import QuantumCircuit
from qiskit.quantum_info import Statevector,state_fidelity
from qsqr.boolean import approx,exact,tt_bit,optimal_esop3_all,cube_signature,majority_table
from qsqr.circuits import (boolean6,automatic,sajadimanesh,munoz,preserving_wrapper,
                           classical_basis,extended)
from qsqr.metrics import error_metrics


def test_manuscript_arithmetic_and_gate_counts():
    d=boolean6()
    assert dict(d.circuit.count_ops())=={"cx":15,"ccx":12,"x":10}
    errors=[approx(a)-math.isqrt(a) for a in range(64)]
    assert [errors.count(v) for v in [0,1,-1]]==[32,16,16]
    assert [a for a in range(64) if approx(a)==exact(a)]==[
        0,1,3,5,7,10,12,14,*range(16,25),*range(49,64)]
    for a in range(64):
        value,state=classical_basis(d,a)
        assert value==approx(a)
        assert state&63==a
        assert state>>9==0


@pytest.mark.parametrize("n",[4,6,8])
def test_exact_architectures_and_remainder(n):
    for d in [sajadimanesh(n,False),munoz(n)]:
        for a in d.domain:
            value,state=classical_basis(d,a)
            remainder=sum(((state>>q)&1)<<j for j,q in enumerate(d.inputs))
            assert value==math.isqrt(a)
            assert remainder==a-value*value
            assert not any((state>>q)&1 for q in d.clean)


@pytest.mark.parametrize("builder",[lambda:boolean6(exact_lsb=True),
                                  lambda:automatic(6,"fprm"),lambda:automatic(6,"lut")])
def test_exact_boolean_baselines(builder):
    d=builder()
    for a in range(64):
        value,state=classical_basis(d,a)
        assert value==exact(a)
        assert state&63==a


def test_common_interface_wrapper_exhaustive():
    for core in [sajadimanesh(6,True),sajadimanesh(8,True),sajadimanesh(8,False)]:
        d=preserving_wrapper(core)
        for a in d.domain:
            value,state=classical_basis(d,a)
            assert value==classical_basis(core,a)[0]
            assert state&63==a
            assert not any((state>>q)&1 for q in d.clean)


@pytest.mark.parametrize("n",[4,6,8])
def test_serial_parallel_and_unused_carry_variants_same_function(n):
    a=sajadimanesh(n,True,"parallel")
    b=sajadimanesh(n,True,"serial")
    c=sajadimanesh(n,True,"parallel",keep_final_carry=True)
    for value in a.domain:
        assert classical_basis(a,value)[0]==classical_basis(b,value)[0]==classical_basis(c,value)[0]


def test_all_256_truth_tables_and_exact_esop_paths():
    paths,_=optimal_esop3_all()
    counts=[]
    for tt in range(256):
        signature=0
        for cube in paths[tt]:signature^=cube_signature(cube)
        assert signature==tt
        counts.append(sum(approx(a,tt)==exact(a) for a in range(64)))
        assert max(abs(approx(a,tt)-exact(a)) for a in range(64))<=1
    assert max(counts)==36
    assert counts.count(36)==16
    for q2 in [0,1]:
        for q1 in [0,1]:
            for a0 in [0,1]:assert tt_bit(198,(q2,q1,a0))==q1^(a0&(1-q2))


def test_feature_information_and_extended_circuit():
    table,ceiling,_=majority_table(("Q2","Q1","A0"))
    assert ceiling==36
    d=extended(("Q2","Q1","A0","A1","A2","A3"))
    assert sum(classical_basis(d,a)[0]==exact(a) for a in range(64))==d.metadata["optimal_exact_results"]


def test_coherent_uniform_state_including_phases():
    d=boolean6()
    q=QuantumCircuit(10);q.h(range(6));q.compose(d.circuit,inplace=True)
    target=np.zeros(1<<10,complex)
    for a in range(64):target[a+(approx(a)<<6)]=1/8
    assert state_fidelity(Statevector.from_instruction(q),target)>1-1e-10


def test_error_metrics_normalisation_and_zero_handling():
    m=error_metrics([approx(a) for a in range(64)],range(64))
    assert m["MAE"]==m["MED"]==.5
    assert m["NMED"]==.5/7
    assert m["relative_error_excluded_inputs"]==[0]
    assert m["max_relative_error_nonzero_root"]==1


def test_compute_compare_uncompute_coherently():
    from qsqr.composition import threshold_oracle
    q=QuantumCircuit(11);q.h(range(6));q.compose(threshold_oracle(boolean6(),3),inplace=True)
    target=np.zeros(1<<11,complex)
    for a in range(64):target[a+((approx(a)<=3)<<10)]=1/8
    assert state_fidelity(Statevector.from_instruction(q),target)>1-1e-10
