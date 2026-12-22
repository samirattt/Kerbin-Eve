import math
from types import SimpleNamespace as Record
import unittest

from main_support import Autopilot, encounter, tangential_impulse
from main import phase_angle, within_target


class AutopilotTests(unittest.TestCase):
    def test_capture_is_retrograde_and_matches_report(self):
        mu, radius = 8.1717302e12, 850_000
        hyperbolic_speed = math.sqrt(845.02**2 + 2 * mu / radius)
        self.assertAlmostEqual(tangential_impulse(mu, radius, hyperbolic_speed, radius),
                               -1365.0, places=2)

    def test_find_eve_in_patched_conics(self):
        eve = Record(body="Eve", next_orbit=None)
        sun = Record(body="Sun", next_orbit=eve)
        self.assertIs(encounter(sun, "Eve"), eve)
        self.assertIsNone(encounter(sun, "Duna"))

    def test_phase_is_negative_for_trailing_eve(self):
        sun = Record(non_rotating_reference_frame="frame")
        kerbin = Record(orbit=Record(body=sun), position=lambda _: (2, 0, 0),
                        velocity=lambda _: (0.1, 0, 3))
        eve = Record(position=lambda _: (1, 0, -1))
        self.assertAlmostEqual(phase_angle(kerbin, eve), -45)

    def test_target_requires_both_apsides_and_bound_orbit(self):
        orbit = Record(eccentricity=0.003, periapsis_altitude=147_288,
                       apoapsis_altitude=151_591)
        self.assertTrue(within_target(orbit))
        orbit.apoapsis_altitude = 155_001
        self.assertFalse(within_target(orbit))
        orbit.apoapsis_altitude = 151_591
        orbit.eccentricity = 1
        self.assertFalse(within_target(orbit))

    def test_capture_node_uses_live_periapsis_speed(self):
        eve = Record(gravitational_parameter=8.1717302e12)
        orbit = Record(body=eve, periapsis=850_000, time_to_periapsis=500,
                       speed_at_radius=lambda _: 4465.61)
        created = []
        control = Record(add_node=lambda ut, **kw: created.append((ut, kw)) or "node")
        pilot = Autopilot.__new__(Autopilot)
        pilot.sc = Record(ut=1000)
        pilot.vessel = Record(orbit=orbit, control=control)
        pilot.burn = lambda phase, node, limit: self.assertEqual((phase, node, limit), ("capture", "node", 1800))
        pilot.apsis_burn("capture", True, None, 1800)
        self.assertEqual(created[0][0], 1500)
        self.assertAlmostEqual(created[0][1]["prograde"], -1365, places=2)
