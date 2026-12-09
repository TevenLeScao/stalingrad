"""Topology and plotting regressions for the new, isolated metro study."""

import math
import unittest

from stalingrad.metro_loop import MobiusRailway


class MobiusGeometryTests(unittest.TestCase):
    def assert_vec_close(self, a, b, tolerance=1e-7):
        delta = a - b
        self.assertLess(math.sqrt(delta.dot(delta)), tolerance)

    def test_half_twist_closes_with_rails_on_opposite_face(self):
        for shape in ("eight", "oval"):
            r = MobiusRailway(shape=shape)
            for y in (-r.width / 2, -2.85, -2.4, -0.96, 0, 0.96, 2.4, 2.85, r.width / 2):
                for z in (-1.18, -0.47, 0, 0.47, 1.18):
                    self.assert_vec_close(r.point(0, y, z), r.point(r.length, -y, -z))
                    self.assert_vec_close(r.point(0, y, z), r.point(2 * r.length, y, z))
            first, last = r.frame(0), r.frame(r.length)
            self.assert_vec_close(first.tangent, last.tangent)
            self.assert_vec_close(first.across, last.across * -1)
            self.assert_vec_close(first.normal, last.normal * -1)

    def test_frames_are_orthonormal_through_the_turns(self):
        r = MobiusRailway()
        for i in range(101):
            f = r.frame(r.length * i / 100)
            vectors = (f.tangent, f.across, f.normal)
            for v in vectors:
                self.assertAlmostEqual(v.dot(v), 1, places=10)
            for a, b in ((0, 1), (1, 2), (0, 2)):
                self.assertAlmostEqual(vectors[a].dot(vectors[b]), 0, places=10)
            self.assert_vec_close(f.tangent.cross(f.across), f.normal)

    def test_two_waist_passages_have_real_depth_clearance(self):
        r = MobiusRailway()
        a, b = r.center(math.pi / 2), r.center(3 * math.pi / 2)
        self.assertAlmostEqual(a.x, b.x)
        self.assertAlmostEqual(a.z, b.z)
        self.assertAlmostEqual(a.y - b.y, 2 * r.depth)
        self.assertGreater(a.y - b.y, r.width + 2 * 1.18)


if __name__ == "__main__":
    unittest.main()
