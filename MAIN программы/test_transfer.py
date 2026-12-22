import math
import unittest

from transfer_model import AXIS, MU, R2, integrate
from transfer import calculate


class TransferTests(unittest.TestCase):
    def test_endpoint_and_convergence(self):
        errors = []
        for steps in (64, 128, 256, 512):
            x, y, vx, vy = integrate(steps)
            errors.append(math.hypot(x + R2, y))
        self.assertLess(errors[-1], 1)
        for coarse, fine in zip(errors, errors[1:]):
            self.assertGreater(coarse / fine, 14)
        self.assertAlmostEqual(math.hypot(vx, vy), math.sqrt(MU*(2/R2-1/AXIS)), places=4)

    def test_impulses(self):
        result = calculate()
        self.assertAlmostEqual(result["Отлёт от Кербина, м/с"], 1024.51, places=2)
        self.assertAlmostEqual(result["Торможение у Евы, м/с"], 1365.00, places=2)

    def test_invalid_parking_altitude(self):
        with self.assertRaises(ValueError):
            calculate(parking_km=60)
