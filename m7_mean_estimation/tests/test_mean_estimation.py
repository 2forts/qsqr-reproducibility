import dataclasses
import math
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

import numpy as np
from qiskit.quantum_info import Statevector

MODULE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MODULE))

from experiment import (
    build_application, dense_native_checks, make_marker, phase_free_plan,
    quantum_checks, run_basis_plan, sampling_prediction, verify_isometry,
)
from run_m7_mean import prepare_output


class MeanEncodingChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = build_application("tt198")
        verify_isometry(cls.app)
        _, cls.states = quantum_checks(cls.app)

    def test_selector_circuit_has_exact_integer_weights(self):
        marker = make_marker(7, (0, 1, 2), (3, 4, 5), 6)
        plan = phase_free_plan(marker)
        for root in range(8):
            flagged = 0
            for selector in range(8):
                initial = root | (selector << 3)
                state = run_basis_plan(plan, initial)
                self.assertEqual(state & 63, initial)
                flagged += (state >> 6) & 1
            self.assertEqual(flagged, root)

    def test_source_with_hidden_phase_is_rejected(self):
        invalid = self.app.source_block.copy()
        invalid.z(self.app.data_wires[0])
        with self.assertRaises(AssertionError):
            phase_free_plan(invalid)

    def test_native_phase_error_is_detected_even_with_same_flag_probability(self):
        invalid = self.app.native_preparation.copy()
        invalid.z(self.app.data_wires[0])
        altered = dataclasses.replace(self.app, native_preparation=invalid)
        good = Statevector.from_instruction(self.app.native_preparation)
        bad = Statevector.from_instruction(invalid)
        indices = np.arange(1 << self.app.width)
        selected = ((indices >> self.app.flag) & 1) == 1
        self.assertAlmostEqual(float(np.sum(abs(good.data[selected])**2)),
                               float(np.sum(abs(bad.data[selected])**2)), places=12)
        with self.assertRaises(AssertionError):
            dense_native_checks(altered, self.states)

    def test_foreign_output_directory_is_preserved(self):
        with tempfile.TemporaryDirectory(dir=MODULE) as directory:
            target = Path(directory)
            sentinel = target / "saved_results.txt"
            sentinel.write_text("previous experiment")
            with self.assertRaises(RuntimeError):
                prepare_output(target, "new-run")
            self.assertEqual(sentinel.read_text(), "previous experiment")
            self.assertEqual([p.name for p in target.iterdir()], ["saved_results.txt"])

    def test_sampling_moments_match_exact_finite_enumeration(self):
        # Independent rational enumeration, not a Monte Carlo approximation.
        shots = 4
        target = Fraction(77, 16)
        for mean in (Fraction(77, 16), Fraction(5)):
            probability = mean / 8
            expected_mean = Fraction(0)
            expected_squared_error = Fraction(0)
            for count in range(shots + 1):
                mass = (math.comb(shots, count) * probability**count
                        * (1 - probability)**(shots - count))
                estimate = Fraction(8 * count, shots)
                expected_mean += mass * estimate
                expected_squared_error += mass * (estimate - target)**2
            row = sampling_prediction("fixture", mean, shots)
            self.assertEqual(expected_mean, mean)
            self.assertEqual(Fraction(row["MSE_to_exact_mean_fraction"]),
                             expected_squared_error)


if __name__ == "__main__":
    unittest.main()
