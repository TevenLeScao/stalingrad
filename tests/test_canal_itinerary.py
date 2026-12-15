"""Keep the broad canal envelope, structural locks and requested crossings."""

import math
import unittest

from shapely.geometry import LineString
from test_canal import Circle

from stalingrad.canal_checks import audit_canal
from stalingrad.canal_details import Barge, Chart, LockChamber
from stalingrad.canal_geometry import CanalMesh, CanalPath, CanalRibbon
from stalingrad.canal_itinerary import ITINERARY, MiddleCanalPath
from stalingrad.canal_layout import CanalLayout
from stalingrad.canal_placements import OUTER_AND_CENTRAL_PROFILE
from stalingrad.canal_profile import CanalDetailOptions, CanalProfile
from stalingrad.canal_scene import assemble_canal
from stalingrad.geometry import Camera, Mesh, Vec3
from stalingrad.metro_rendering import SparseMetroRenderer
from stalingrad.plotter import HiddenLineSolver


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
        with self.assertRaises(ValueError):
            CanalDetailOptions(level_lock_phases=(0.2,))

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

    def test_crossing_twelve_reverses_the_order_at_its_opposite_crossing(self):
        self.assertEqual(ITINERARY[5].mode, "under")
        self.assertEqual(ITINERARY[11].mode, "over")
        self.assertAlmostEqual(ITINERARY[11].phase - ITINERARY[5].phase, 0.5, delta=0.002)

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

    def test_large_exterior_boat_is_beyond_the_outer_quay_and_keeps_a_visible_roof(self):
        path = MiddleCanalPath(Circle(radius=80), samples=128)
        layout = CanalLayout(head=0, head_side=-1, head_scale=1, swim=120, anchor=300)
        frame = layout.exterior_boat_frame(path, 1.6)
        canal = path.frame(layout.anchor)
        outward = Vec3(frame.across.x, 0, frame.across.z).unit()
        extent = path.width_at(layout.anchor) / 2 * abs(canal.across.dot(outward))
        extent += path.style.quay_height * abs(canal.normal.dot(outward))
        chart = Chart(path, layout.anchor, rigid=True, scale=1.6, rigid_frame=frame)
        for x, y in ((-6, -0.95), (-4.7, -1.5), (4.2, -1.5), (6, 0), (4.2, 1.5), (-4.7, 1.5)):
            self.assertGreater((chart.point(x, y, 0.04) - canal.origin).dot(outward), extent)
        self.assertGreater(frame.normal.y, 0.8)
        self.assertAlmostEqual(frame.tangent.dot(frame.across), 0)

    def _check_boat_from_below(self, phase):
        path = MiddleCanalPath(
            Circle(radius=80),
            samples=128,
            profile=CanalProfile(twist_spans=((0.1, 0.3), (0.6, 0.8)), twist_degrees=180),
        )
        layout = CanalLayout(head=0, head_side=-1, head_scale=1, swim=120, anchor=300)
        mesh = assemble_canal(
            path,
            layout,
            boat_scale=1.6,
            boat_phase=phase,
            boat_from_below=True,
            head_pools=False,
        )
        boats = [feature for feature in mesh.features if feature.kind == "barge"]
        self.assertEqual(len(boats), 1)
        self.assertEqual(boats[0].zone, "water")
        self.assertAlmostEqual(boats[0].station, path.length * phase)
        self.assertLess(path.frame(boats[0].station).normal.y * boats[0].face, 0)
        self.assertFalse(any(feature.kind == "paired head basins" for feature in mesh.features))
        self.assertTrue(all("barge quay mooring lines" not in p.owner for p in mesh.primitives))
        camera = Camera(90, 0)
        self.assertEqual(audit_canal(mesh, camera)["features"]["barge"], 1)
        renderer = SparseMetroRenderer(Mesh("ground"), [mesh], pen_width=0.3)
        solver = HiddenLineSolver(renderer._surfaces(mesh.primitives, camera))
        keel = next(p for p in mesh.primitives if p.owner.endswith("barge keel"))
        strokes = renderer._strokes([keel], camera)
        visible = [
            LineString(part)
            for _, points in strokes
            for a, b in zip(points, points[1:])
            for part in solver.segment(a, b)
        ]
        self.assertGreater(sum(part.length for part in visible), 14)

    def test_boat_on_inverted_canal_shows_its_hull_without_a_mirrored_boat_or_annex(self):
        self._check_boat_from_below(0.4)

    def test_boat_at_upright_outer_bend_still_shows_its_hull_from_below(self):
        self._check_boat_from_below(0.9)

    def test_large_boat_at_outer_rim_shows_cabin_and_underside_at_the_requested_station(self):
        path = MiddleCanalPath(
            Circle(radius=80),
            samples=128,
            profile=CanalProfile(twist_spans=((0.1, 0.3), (0.6, 0.8)), twist_degrees=180),
        )
        layout = CanalLayout(head=0, head_side=-1, head_scale=1, swim=120, anchor=300)
        station = 0.918 * path.length
        frame = layout.exterior_boat_frame(path, 2.3, station=station, from_below=True)
        bend = path.frame(station)
        self.assertAlmostEqual((frame.origin - bend.origin).dot(bend.tangent), 0)
        outward = Vec3(bend.origin.x, 0, bend.origin.z).unit()
        self.assertGreater((frame.origin - bend.origin).dot(outward), 0)
        self.assertLess(frame.origin.y, bend.origin.y)
        self.assertAlmostEqual(frame.tangent.cross(frame.across).dot(frame.normal), 1)
        mesh = assemble_canal(
            path,
            layout,
            boat_scale=2.3,
            boat_phase=0.918,
            boat_outside=True,
            boat_from_below=True,
            head_pools=False,
        )
        boats = [feature for feature in mesh.features if feature.kind == "barge"]
        self.assertEqual(len(boats), 1)
        self.assertAlmostEqual(boats[0].station, station)
        self.assertEqual(sum("barge quay mooring lines" in p.owner for p in mesh.primitives), 2)
        self.assertFalse(
            any("barge mast" in p.owner or "exterior wakes" in p.owner for p in mesh.primitives)
        )
        camera = Camera(90, 0)
        renderer = SparseMetroRenderer(Mesh("ground"), [mesh], pen_width=0.3)
        solver = HiddenLineSolver(renderer._surfaces(mesh.primitives, camera))

        def visible_length(primitive, visibility=solver):
            return sum(
                LineString(part).length
                for _, points in renderer._strokes([primitive], camera)
                for a, b in zip(points, points[1:])
                for part in visibility.segment(a, b)
            )

        windows = [p for p in mesh.primitives if "barge cabin side glazing" in p.owner]
        self.assertTrue(any(visible_length(p) > 5 for p in windows))
        keel = next(p for p in mesh.primitives if p.owner.endswith("barge keel"))
        without_canal = HiddenLineSolver(
            renderer._surfaces(
                [p for p in mesh.primitives if not getattr(p, "canal_shell", False)], camera
            )
        )
        self.assertGreater(visible_length(keel, without_canal) - visible_length(keel), 0.5)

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

    def test_both_banked_locks_have_centered_walls_inside_the_water(self):
        path = MiddleCanalPath(Circle(radius=80), samples=256, profile=OUTER_AND_CENTRAL_PROFILE)
        layout = CanalLayout(head=0, head_scale=1, head_side=1, swim=140, anchor=300)
        stations = [phase * path.length for phase in path.lock_phases]
        mesh = assemble_canal(path, layout, lock_stations=stations, head_pools=False)
        camera = Camera(90, 0)
        for face in ("", "underside "):
            for number in (1, 2):
                owner = f"{mesh.owner} / {face}lock chamber {number} stone wall edges"
                edges = [p for p in mesh.primitives if p.owner == owner]
                self.assertEqual(len(edges), 8)
                for left, right in zip(edges[:4], edges[4:]):
                    for a, b, station in zip(left.points, right.points, left.canal_stations):
                        frame = path.frame(station)
                        middle = (a + b) * 0.5
                        self.assertLess(
                            math.hypot(middle.x - frame.origin.x, middle.z - frame.origin.z), 1e-8
                        )
                        width = path.water_width_at(station)
                        bank = path.point(station, width / 2)
                        extent = math.hypot(bank.x - frame.origin.x, bank.z - frame.origin.z)
                        for wall in (a, b):
                            self.assertLess(
                                math.hypot(wall.x - frame.origin.x, wall.z - frame.origin.z), extent
                            )
        rails = [p for p in mesh.primitives if "footbridge handrail" in p.owner]
        self.assertTrue(rails)
        for rail in rails:
            projected = LineString([camera.project(point)[:2] for point in rail.points])
            self.assertGreater(projected.convex_hull.area, 0.5)

    def test_leveling_the_upper_lock_keeps_the_lower_lock_and_equal_gate_heights(self):
        path = MiddleCanalPath(Circle(radius=80), samples=256, profile=OUTER_AND_CENTRAL_PROFILE)
        layout = CanalLayout(head=0, head_scale=1, head_side=1, swim=140, anchor=300)
        stations = [phase * path.length for phase in path.lock_phases]
        before = assemble_canal(path, layout, lock_stations=stations, head_pools=False)
        after = assemble_canal(
            path,
            layout,
            lock_stations=stations,
            level_lock_stations=(stations[0],),
            head_pools=False,
        )
        old_lower = [p for p in before.primitives if "lock chamber 2" in p.owner]
        new_lower = [p for p in after.primitives if "lock chamber 2" in p.owner]
        self.assertTrue(old_lower)
        self.assertEqual(
            [(p.owner, p.points) for p in old_lower], [(p.owner, p.points) for p in new_lower]
        )
        for face in ("", "underside "):
            owner = f"{after.owner} / {face}lock chamber 1 mitre gates top"
            leaves = [p for p in after.primitives if p.owner == owner and not p.fill]
            original = [p for p in before.primitives if p.owner == owner and not p.fill]
            self.assertEqual(len(leaves), 4)
            self.assertGreater(
                max(
                    abs(a.y - b.y)
                    for left, right in zip(original[::2], original[1::2])
                    for a, b in zip(left.points, right.points)
                ),
                0.1,
            )
            for left, right in zip(leaves[::2], leaves[1::2]):
                for a, b in zip(left.points, right.points):
                    self.assertAlmostEqual(a.y, b.y)


if __name__ == "__main__":
    unittest.main()
