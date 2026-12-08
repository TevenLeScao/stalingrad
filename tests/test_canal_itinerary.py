"""Keep the broad canal envelope, structural locks and requested crossings."""

import math
import unittest

from shapely.geometry import LineString
from test_canal import Circle

from stalingrad.canal_details import Barge, Chart, LockChamber
from stalingrad.canal_geometry import CanalMesh, CanalPath, CanalRibbon
from stalingrad.canal_itinerary import ITINERARY, MiddleCanalPath
from stalingrad.canal_layout import CanalLayout
from stalingrad.canal_profile import CanalDetailOptions, CanalProfile
from stalingrad.canal_scene import assemble_canal
from stalingrad.geometry import Camera


class CanalItineraryTests(unittest.TestCase):
    def test_custom_visible_width_and_no_flat_spans_have_defined_behavior(self):
        path = MiddleCanalPath(
            Circle(radius=80), samples=128, profile=CanalProfile(projected_width=7)
        )
        self.assertAlmostEqual(path.width_at(path.length * 0.17), 7)
        outer = MiddleCanalPath(Circle(radius=80), samples=128, profile=CanalProfile(flat_spans=()))
        self.assertEqual(outer.outer_weight(0), 1)

    def test_invalid_profile_and_detail_dimensions_are_rejected(self):
        cases = (
            {"projected_width": float("nan")},
            {"projected_width": 0},
            {"blend_length": -1},
            {"outer_bank_degrees": 90},
            {"flat_spans": ((0.3, 0.2),)},
        )
        for case in cases:
            with self.subTest(case=case), self.assertRaises(ValueError):
                CanalProfile(**case)
        with self.assertRaises(ValueError):
            CanalDetailOptions(lock_phases=(0.2, 0.2))
        with self.assertRaises(ValueError):
            CanalDetailOptions(lock_lean=float("inf"))

    def test_flat_corridors_use_the_narrower_outer_loop_width(self):
        source = Circle(radius=80)
        canal = MiddleCanalPath(source, samples=512)
        broad = CanalPath(source, samples=512)
        for phase in (
            0,
            0.067,
            0.110,
            0.134,
            0.171,
            0.242,
            0.267,
            0.567,
            0.610,
            0.673,
            0.742,
            0.768,
            1,
        ):
            station = phase * canal.length
            in_corridor = any(a <= phase <= b for a, b in canal.profile.flat_spans)
            expected = (
                canal.width * math.cos(math.radians(canal.profile.outer_bank_degrees))
                if in_corridor
                else broad.width_at(station)
            )
            self.assertAlmostEqual(canal.width_at(station), expected)

    def test_corridors_have_constant_width_on_the_plotting_page(self):
        path = MiddleCanalPath(Circle(radius=80), samples=512)
        camera = Camera(90, 0)
        for start, end in path.profile.flat_spans:
            for i in range(31):
                station = path.length * (start + (end - start) * i / 30)
                half = path.water_width_at(station) / 2
                a = camera.project(path.point(station, -half))[:2]
                b = camera.project(path.point(station, half))[:2]
                expected = path.style.water_width * math.cos(
                    math.radians(path.profile.outer_bank_degrees)
                )
                self.assertAlmostEqual(LineString([a, b]).length, expected)

    def test_visible_width_matches_before_after_and_through_each_lock(self):
        path = MiddleCanalPath(Circle(radius=80), samples=512)
        camera = Camera(90, 0)
        expected = path.style.water_width * math.cos(math.radians(path.profile.outer_bank_degrees))
        for phase in (
            0.045,
            0.055,
            0.067,
            0.075,
            0.082,
            0.100,
            0.171,
            0.545,
            0.555,
            0.567,
            0.575,
            0.582,
            0.600,
            0.673,
        ):
            station = phase * path.length
            for width, target in (
                (path.water_width_at(station), expected),
                (path.width_at(station), expected * path.width / path.style.water_width),
            ):
                a = camera.project(path.point(station, -width / 2))[:2]
                b = camera.project(path.point(station, width / 2))[:2]
                self.assertAlmostEqual(LineString([a, b]).length, target, delta=1e-5)

    def test_crossings_two_and_six_have_unambiguous_requested_modes(self):
        self.assertEqual(ITINERARY[1].mode, "over")
        self.assertEqual(ITINERARY[5].mode, "under")
        self.assertLess(ITINERARY[4].end, ITINERARY[5].start)

    def test_banking_transitions_are_periodic_and_join_smoothly(self):
        canal = MiddleCanalPath(Circle(radius=80), samples=512)
        self.assertEqual(canal.width_at(0), canal.width_at(canal.length))
        eps = 0.001
        for start, end in canal.profile.flat_spans:
            for station in (start * canal.length, end * canal.length):
                center = canal.outer_weight(station)
                left = (center - canal.outer_weight(station - eps)) / eps
                right = (canal.outer_weight(station + eps) - center) / eps
                self.assertLess(abs(left - right), 0.001)

    def test_two_lock_chambers_replace_the_old_gates_and_fountain(self):
        path = MiddleCanalPath(Circle(radius=80), samples=512)
        layout = CanalLayout(head=0, head_scale=1, head_side=1, swim=140, anchor=300)
        base = CanalRibbon(path).build()
        base_count = len(base.primitives)
        mesh = assemble_canal(path, layout, lock_stations=(50, 260), base=base)
        self.assertFalse(base.features)
        self.assertEqual(len(base.primitives), base_count)
        kinds = [feature.kind for feature in mesh.features]
        self.assertEqual(kinds.count("lock chamber"), 2)
        self.assertEqual(kinds.count("lock gate pair"), 4)
        self.assertNotIn("lock", kinds)
        self.assertNotIn("floating fountain", kinds)
        self.assertNotIn("buoy boom", kinds)
        self.assertFalse(any("lock mitre gates" in p.owner for p in mesh.primitives))

    def test_barge_has_real_side_faces_and_a_raised_cabin(self):
        path = MiddleCanalPath(Circle(radius=80), samples=512)
        mesh = CanalMesh(path)
        chart = Chart(path, 0, rigid=True)
        Barge().build(mesh, chart)
        sides = [p for p in mesh.primitives if p.fill and "barge hull sides" in p.owner]
        self.assertTrue(sides)
        normal = path.frame(0).normal
        self.assertTrue(any(abs(p.normal.dot(normal)) < 0.5 for p in sides))
        heights = [
            (p - chart.point()).dot(normal)
            for primitive in mesh.primitives
            for p in primitive.points
        ]
        self.assertGreater(max(heights) - min(heights), 3.5)

    def test_lock_arch_does_not_collapse_in_the_plan_view(self):
        path = MiddleCanalPath(Circle(radius=80), samples=512)
        mesh = CanalMesh(path)
        LockChamber().build(mesh, Chart(path, 0, height_lean=0.4))
        camera = Camera(90, 0)
        handrails = [p for p in mesh.primitives if "footbridge handrail" in p.owner]
        self.assertTrue(handrails)
        for rail in handrails:
            projected = LineString([camera.project(point)[:2] for point in rail.points])
            self.assertGreater(projected.convex_hull.area, 0.5)


if __name__ == "__main__":
    unittest.main()
