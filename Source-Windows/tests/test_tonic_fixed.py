"""Tonic at a fixed level: starting PWM = maximum, increment may be 0, on/off cycles repeat. No Qt or hardware needed."""
import unittest
from protocol import validate, run_command
from motion import sample


class TonicFixedTests(unittest.TestCase):
    def test_fixed_level_is_valid_with_zero_increment(self):
        self.assertEqual(validate('S', [77, 77, 77, 0, 8000, 8000], 15), [77, 77, 77, 0, 8000, 8000])
        self.assertEqual(run_command('S', [77, 77, 77, 0, 8000, 8000], 15), 'RUN S 77 77 77 0 8000 8000 15')

    def test_ramp_still_needs_an_increment(self):
        with self.assertRaises(ValueError):
            validate('S', [40, 40, 77, 0, 500, 0], 15)

    def test_fixed_level_cycles_on_and_off(self):
        v = [77, 77, 77, 0, 8000, 8000]
        self.assertEqual(sample('S', v, 0), (0, [77]*4))
        self.assertEqual(sample('S', v, 7999), (0, [77]*4))
        self.assertEqual(sample('S', v, 8000), (1, [0]*4))
        self.assertEqual(sample('S', v, 16000), (0, [77]*4))
        self.assertEqual(sample('S', [60, 60, 60, 0, 500, 0], 12345), (0, [60]*4))

    def test_ramp_unchanged(self):
        v = [40, 40, 60, 10, 100, 0]
        self.assertEqual([sample('S', v, t)[1][0] for t in (0, 100, 200, 300, 400)], [40, 50, 60, 50, 40])


if __name__ == '__main__':
    unittest.main()
