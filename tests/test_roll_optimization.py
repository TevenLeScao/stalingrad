"""Roll freedom preserves the scene and measurably improves its selected views."""

import math
import unittest

from stalingrad.orbit_metro import OrbitMetroTrain, load_orbits


class RollOptimizationTests(unittest.TestCase):
    def test_roll_only_changes_orientation_and_still_closes(self):
        r = load_orbits(optimized=False)[0][0]
        samples = [r.length * i / 64 for i in range(65)]
        before = [r.frame(s) for s in samples]
        r.set_roll_controls((0.25, 0.12, -0.06, 0.07, 0.02))
        after = [r.frame(s) for s in samples]
        for a, b in zip(before, after):
            delta = a.origin - b.origin
            self.assertLess(math.sqrt(delta.dot(delta)), 1e-9)
            self.assertGreater(a.tangent.dot(b.tangent), 0.999999999)
            self.assertAlmostEqual(b.tangent.dot(b.across), 0, places=9)
            self.assertGreater(b.tangent.cross(b.across).dot(b.normal), 0.999999999)
        self.assertGreater(after[0].across.dot(after[-1].across), 0.999999999)
        self.assertGreater(after[0].normal.dot(after[-1].normal), 0.999999999)
        self.assertLess(before[0].across.dot(after[0].across), 0.99)

    def test_roll_change_rebuilds_the_cached_car_pose(self):
        r = load_orbits(optimized=False)[0][0]
        s = r.station_at_parameter(r.snapshot_u)
        a = OrbitMetroTrain(r, 1, s, normal_side=r.metro_side).build()
        r.set_roll_controls((0.2, 0, 0, 0, 0))
        b = OrbitMetroTrain(r, 1, s, normal_side=r.metro_side).build()
        target = r.frame(s).normal * r.metro_side
        self.assertGreater(b.car_poses[1].normal.dot(target), 0.99)
        self.assertLess(a.car_poses[1].normal.dot(b.car_poses[1].normal), 0.995)


if __name__ == "__main__":
    unittest.main()
