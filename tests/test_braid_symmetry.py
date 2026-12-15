"""The named A/B rules remain balanced and pair actual opposite positions."""

import math
import unittest
from types import SimpleNamespace

from stalingrad.braid_symmetry import assignments, paired_crossings
from stalingrad.geometry import Vec3
from stalingrad.orbit_paths import OrbitCrossing


class CircleTrack:
    def __init__(self, depth):
        self.depth = depth

    def center(self, u):
        return Vec3(10 * math.cos(math.tau * u), self.depth, 10 * math.sin(math.tau * u))


class BraidSymmetryTests(unittest.TestCase):
    def reference(self):
        # A's labels deliberately do not correspond to B's half-lap symmetry.
        points = [0, 0.5, 0.125, 0.625, 0.25, 0.75, 0.375, 0.875]
        return SimpleNamespace(
            railways=[CircleTrack(10), CircleTrack(0)],
            crossings=[OrbitCrossing(0, u, 1, (0.2 - u) % 1) for u in points],
        )

    def test_point_rule_reverses_every_pair_with_exact_balance(self):
        reference = self.reference()
        crossings, pairs, variants = assignments(reference, "point")
        self.assertEqual(len(crossings), 8)
        self.assertEqual(len({tuple(signs) for _, signs in variants}), 3)
        for _, signs in variants:
            self.assertEqual(signs.count(1), signs.count(-1))
            for i, j in pairs:
                self.assertEqual(signs[i], -signs[j])

    def test_normal_axis_rule_keeps_every_pair_with_exact_balance(self):
        _, pairs, variants = assignments(self.reference(), "axis")
        for _, signs in variants:
            self.assertEqual(signs.count(1), signs.count(-1))
            for i, j in pairs:
                self.assertEqual(signs[i], signs[j])

    def test_unpaired_geometry_is_rejected(self):
        reference = self.reference()
        reference.crossings.pop()
        with self.assertRaises(ValueError):
            paired_crossings(reference)


class CentralPassageTests(unittest.TestCase):
    def test_central_order_comes_from_material_face_not_original_depth(self):
        from stalingrad.braid_cleanup import central_a_crossing
        from stalingrad.ribbon_geometry import RibbonFrame

        class Railway:
            metro_side = 1

            def center(self, u):
                return Vec3(0, -20 if u == 0.2 else 20, 0)

            def station_at_parameter(self, u):
                return u

            def frame(self, u):
                return RibbonFrame(
                    self.center(u), Vec3(1, 0, 0), Vec3(0, 0, 1), Vec3(0, -1 if u == 0.2 else 1, 0)
                )

        c = OrbitCrossing(0, 0.2, 0, 0.7)
        reference = SimpleNamespace(railways=[Railway()], crossings=[c])
        self.assertEqual(central_a_crossing(reference), (c, 1))

    def test_cleanup_preserves_front_outline_and_cuts_rear_crossing(self):
        from stalingrad.braid_cleanup import clean_crossings
        from stalingrad.geometry import Mesh
        from stalingrad.ribbon_geometry import RibbonFrame

        class Railway:
            metro_side = 1
            length = 100

            def center(self, u):
                return Vec3(0, 20 if u == 0.2 else -20, 0)

            def station_at_parameter(self, u):
                return u

            def frame(self, u):
                return RibbonFrame(
                    self.center(u), Vec3(1, 0, 0), Vec3(0, 0, 1), Vec3(0, -1 if u == 0.2 else 1, 0)
                )

        railway = Railway()
        railway.center = lambda u: Vec3(0, 40 if u == 0.2 else -40, 0)
        mesh = Mesh("01 / METRO ORBIT")
        mesh.railway_index = 0
        mesh.braid_cleanable = True
        face = mesh.face(
            [Vec3(-2, 40, -1), Vec3(2, 40, -1), Vec3(2, 40, 1)], "#000", stroke=None, two_sided=True
        )
        face.braid_parameters = (0.2, 0.2, 0.2)
        face = mesh.face(
            [Vec3(-2, 40, -1), Vec3(2, 40, 1), Vec3(-2, 40, 1)], "#000", stroke=None, two_sided=True
        )
        face.braid_parameters = (0.2, 0.2, 0.2)
        front = mesh.line([Vec3(-3, 40, 1), Vec3(3, 40, 1)])
        front.braid_parameters = (0.19, 0.21)
        front.owner = "front outline"
        rear = mesh.line([Vec3(0, -40, -3), Vec3(0, -40, 3)])
        rear.braid_parameters = (0.69, 0.71)
        rear.owner = "rear outline"
        reference = SimpleNamespace(
            railways=[railway], crossings=[OrbitCrossing(0, 0.2, 0, 0.7)], tracks=[mesh]
        )
        scene = SimpleNamespace(reference=reference, meshes=[mesh], reports={})
        clean_crossings(scene)
        front_parts = [p for p in mesh.primitives if p.owner == "front outline"]
        self.assertEqual(len(front_parts), 1)
        self.assertEqual(front_parts[0].points, front.points)
        rear_parts = [p for p in mesh.primitives if p.owner == "rear outline"]
        self.assertEqual(len(rear_parts), 2)
        self.assertTrue(all(abs(q.z) > 1 for p in rear_parts for q in p.points))
        self.assertTrue(scene.reports["braid_cleanup_report"]["central_a_underside_over_topside"])
