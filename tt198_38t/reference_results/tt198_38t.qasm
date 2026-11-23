OPENQASM 3.0;
include "stdgates.inc";
gate rccx _gate_q_0, _gate_q_1, _gate_q_2 {
  h _gate_q_2;
  t _gate_q_2;
  cx _gate_q_1, _gate_q_2;
  tdg _gate_q_2;
  cx _gate_q_0, _gate_q_2;
  t _gate_q_2;
  cx _gate_q_1, _gate_q_2;
  tdg _gate_q_2;
  h _gate_q_2;
}
bit[1] erase_0;
bit[1] erase_1;
bit[1] erase_2;
bit[1] erase_3;
qubit[10] q;
rccx q[4], q[5], q[8];
sdg q[8];
cx q[5], q[8];
cx q[4], q[8];
rccx q[2], q[3], q[9];
sdg q[9];
x q[4];
x q[5];
cx q[3], q[9];
rccx q[4], q[5], q[6];
sdg q[6];
cx q[2], q[9];
rccx q[6], q[9], q[7];
sdg q[7];
cx q[2], q[9];
h q[6];
erase_0[0] = measure q[6];
if (erase_0[0]) {
  cz q[4], q[5];
}
reset q[6];
cx q[3], q[9];
x q[4];
x q[5];
h q[9];
erase_1[0] = measure q[9];
if (erase_1[0]) {
  cz q[2], q[3];
}
reset q[9];
rccx q[3], q[4], q[9];
sdg q[9];
cx q[4], q[9];
cx q[3], q[9];
rccx q[2], q[9], q[6];
sdg q[6];
cx q[9], q[6];
cx q[2], q[6];
ccx q[5], q[6], q[7];
cx q[2], q[6];
cx q[9], q[6];
h q[6];
erase_2[0] = measure q[6];
if (erase_2[0]) {
  cz q[2], q[9];
}
reset q[6];
cx q[3], q[9];
cx q[4], q[9];
h q[9];
erase_3[0] = measure q[9];
if (erase_3[0]) {
  cz q[3], q[4];
}
reset q[9];
cx q[7], q[6];
x q[8];
ccx q[0], q[8], q[6];
x q[8];
