"""Periodic smoothing and water-surface alignment contracts."""

import unittest

import numpy as np
from test_canal import Circle

from stalingrad.canal_checks import CanalViolation, audit_canal
from stalingrad.canal_geometry import CanalPath, CanalRibbon, periodic_bspline
from stalingrad.canal_junctions import JunctionDepth
from stalingrad.geometry import Camera


class CanalPolishTests(unittest.TestCase):
    def test_width_smoothing_is_positive_periodic_and_c2(self):
        values = np.array([1.0, 4.0, 2.0, 5.0, 1.0, 3.0, 2.0, 6.0])
        samples = [periodic_bspline(values, u) for u in np.linspace(0, 1, 256)]
        self.assertGreaterEqual(min(samples), min(values))
        self.assertLessEqual(max(samples), max(values))
        self.assertAlmostEqual(periodic_bspline(values, 0), periodic_bspline(values, 1))
        eps = 1e-6
        for u in np.arange(len(values)) / len(values):
            left = (
                periodic_bspline(values, u, True) - periodic_bspline(values, u - eps, True)
            ) / eps
            right = (
                periodic_bspline(values, u + eps, True) - periodic_bspline(values, u, True)
            ) / eps
            self.assertLess(abs(left - right), 0.02)

    def test_depth_repairs_cannot_skew_plan_banks(self):
        path = CanalPath(Circle(), samples=512)
        positions = np.linspace(0, path.length, 31)
        before = [path.point(s, path.water_width_at(s) / 2, 0.65) for s in positions]
        path.depth_profile = JunctionDepth(path.length, [(10, 25, 14), (60, 75, -8)])
        after = [path.point(s, path.water_width_at(s) / 2, 0.65) for s in positions]
        for s, a, b in zip(positions, before, after):
            self.assertAlmostEqual(a.x, b.x)
            self.assertAlmostEqual(a.z, b.z)
            self.assertAlmostEqual(b.y - a.y, path.depth_profile.value(s))

    def test_ripples_are_horizontal_on_the_actual_water_surface(self):
        path = CanalPath(Circle(radius=7), samples=512)
        mesh = CanalRibbon(path).build()
        ripples = [p for p in mesh.primitives if hasattr(p, "water_coordinates")]
        self.assertTrue(ripples)
        audit_canal(mesh, Camera(90, 0))
        for ripple in ripples:
            self.assertLess(max(q.z for q in ripple.points) - min(q.z for q in ripple.points), 1e-6)
            for station, lateral, _ in ripple.water_coordinates:
                self.assertLessEqual(abs(lateral), path.water_width_at(station) / 2 - 0.54)
        first = ripples[0]
        s, _, z = first.water_coordinates[0]
        first.water_coordinates = ((s, path.water_width_at(s) / 2, z),) + first.water_coordinates[
            1:
        ]
        with self.assertRaisesRegex(CanalViolation, "ripple reaches the quay"):
            audit_canal(mesh, Camera(90, 0))


if __name__ == "__main__":
    unittest.main()
