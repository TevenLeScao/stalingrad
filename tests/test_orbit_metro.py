"""Closure, crossing clearance and sparse plotting regressions."""

import math
import unittest

from shapely.geometry import LineString, Point, Polygon

from stalingrad import Camera, Mesh, Vec3
from stalingrad.central_refinement import exclusion_region, omit_central_supports
from stalingrad.knotting import (
    KnottingError,
    audit_knotting,
    choose_weaving_orders,
    dominant_lobes,
)
from stalingrad.metro_rendering import SparseMetroRenderer, join_nearby_paths
from stalingrad.metro_ribbon import SparseMetroRibbon
from stalingrad.metro_scene import MetroOptions, build_scene
from stalingrad.metro_train import OrbitMetroTrain
from stalingrad.orbit_checks import InvariantViolation, audit_system, check_closed_shell
from stalingrad.orbit_paths import OrbitCrossing, catmull, lift_profiles
from stalingrad.three_body_phase import TimedThreeBodyOrbit
from stalingrad.train_geometry import CarPose, coach_boxes_overlap


class ThreeBodyMetroTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scene = build_scene(MetroOptions(bay=15, step=2, supports=2, optimize_pillars=False))
        cls.railways, cls.crossings = cls.scene.railways, cls.scene.crossings

    def test_composed_scene_satisfies_the_geometry_audit_and_central_exclusion(self):
        report = self.scene.reports["invariant_report"]
        self.assertTrue(report["checks_passed"])
        self.assertEqual(report["coach_shells"], 9)
        self.assertEqual(report["lateral_truss_rows"], 6)
        self.assertEqual(report["uniformly_layered_lobes"], 0)
        central = self.scene.reports["central_refinement_report"]
        region = exclusion_region(central["pillar_exclusion_radii"])
        for railway, mesh in zip(self.railways, self.scene.tracks):
            _, removed = omit_central_supports(
                railway, mesh.support_stations, self.scene.view.camera, region
            )
            self.assertFalse(removed)

    def assert_vec_close(self, a, b):
        delta = a - b
        self.assertLess(math.sqrt(delta.dot(delta)), 1e-7)

    def test_plan_and_spatial_station_maps_round_trip(self):
        for r in self.railways:
            for u in (-0.13, 0, 0.17, 0.59, 0.999, 1, 1.3):
                self.assertAlmostEqual(r.parameter(r.station_at_parameter(u)), u, places=11)
                self.assertAlmostEqual(r.spatial_parameter(r.spatial_at_parameter(u)), u, places=11)

    def test_uniform_layers_are_rejected_by_the_knotting_audit(self):
        class Layer:
            def __init__(self, r, height):
                self.r, self.height = r, height

            def center(self, u):
                p = self.r.center(u)
                return Vec3(p.x, self.height, p.z)

        layers = [Layer(r, 20 * i) for i, r in enumerate(self.railways)]
        with self.assertRaisesRegex(KnottingError, "entirely over or under"):
            audit_knotting(layers, self.crossings)

    def test_weaving_preserves_the_train_depth_and_local_track(self):
        guides = [r.guide for r in self.railways]
        old, _ = lift_profiles(guides, promote_knotting=False)
        for r, before in zip(self.railways, old):
            station = r.station_at_parameter(r.snapshot_u)
            for offset in (-15, -10, -5, 0, 5, 10, 15):
                u = r.parameter(station + offset)
                self.assertAlmostEqual(
                    float(catmull(r.depth_profile, u)), float(catmull(before, u)), places=8
                )

    def test_small_weaving_problem_handles_the_seam_and_impossible_loops(self):
        crossings = [
            OrbitCrossing(0, 0.1, 0, 0.6),
            OrbitCrossing(0, 0.2, 1, 0.1),
            OrbitCrossing(0, 0.3, 1, 0.3),
            OrbitCrossing(0, 0.7, 1, 0.6),
            OrbitCrossing(0, 0.9, 1, 0.9),
        ]
        orders, changed, lobes, before = choose_weaving_orders(crossings, 2, [1] * 5, [1] * 5)
        self.assertEqual(len(changed), 2)
        self.assertFalse(dominant_lobes(lobes, orders))
        self.assertTrue(any(l.start + l.span > 1 for l in lobes))
        with self.assertRaisesRegex(KnottingError, "at least two crossings"):
            choose_weaving_orders([OrbitCrossing(0, 0.2, 1, 0.3)], 2, [1], [1])

    def test_plan_stationing_does_not_bunch_at_depth_changes(self):
        for r in self.railways:
            for i in range(120):
                s = r.length * i / 120
                a, b = r.frame(s).origin, r.frame(s + 0.1).origin
                self.assertAlmostEqual(math.hypot(b.x - a.x, b.z - a.z), 0.1, delta=0.002)

    def test_timed_orbit_wraps_and_preserves_center_of_mass(self):
        orbit = TimedThreeBodyOrbit()
        for fraction in (0.03, 0.42, 0.71):
            a = orbit.positions(fraction * orbit.period)
            b = orbit.positions((fraction + 1) * orbit.period)
            self.assertLess(float(abs(a - b).max()), 1e-10)
            center = (a * orbit.masses[:, None]).sum(axis=0)
            self.assertLess(float(abs(center).max()), 1e-10)

    def test_truss_braces_fit_between_the_deck_and_arched_top_chord(self):
        r = self.railways[0]
        mesh = SparseMetroRibbon(
            r,
            bay=15,
            step=2,
            supports=0,
            arches=True,
            metro_side=r.metro_side,
            truss_end_height=1.2,
            truss_rise=0.35,
        ).build()
        arcs = {
            p.panel: p
            for p in mesh.primitives
            if p.owner.endswith("/ side arches") and len(p.points) == 25
        }
        braces = [p for p in mesh.primitives if p.owner.endswith("/ truss bracing")]
        self.assertTrue(braces)
        for p in braces:
            arc = arcs[p.panel]
            for point, s in zip(p.points, p.stations):
                f = r.frame(s)
                height = (point - f.origin).dot(f.normal) * r.metro_side
                fraction = (s - arc.stations[0]) / (arc.stations[-1] - arc.stations[0])
                top = 1.2 + 0.35 * math.sin(math.pi * fraction)
                self.assertGreaterEqual(height, -1e-7)
                self.assertLessEqual(height, top + 1e-7)

    def test_truss_rows_obey_their_outward_side_for_every_camera(self):
        r = self.railways[0]
        mesh = SparseMetroRibbon(
            r, bay=15, step=2, supports=0, arches=True, metro_side=r.metro_side
        ).build()
        pair = [
            p
            for p in mesh.primitives
            if p.owner.endswith("/ side arches") and len(p.points) == 25 and p.panel[0] == 0
        ]
        self.assertEqual(len(pair), 2)
        renderer = SparseMetroRenderer(Mesh("ground"), [mesh], pen_width=0.3)
        for camera in (Camera(90, 0), Camera(-90, 0), Camera(45, 25)):
            for row in pair:
                facing = [normal.dot(camera.direction) for normal in row.side_facing]
                strokes = renderer._strokes([row], camera)
                if max(facing) < -1e-8:
                    self.assertEqual(strokes, [])
                elif min(facing) > 0:
                    self.assertEqual(len(strokes), 1)
                self.assertTrue(row.two_sided)

    def test_every_arch_post_and_brace_uses_its_own_station_side_normal(self):
        checked = 0
        for mesh in self.scene.tracks:
            railway = self.railways[mesh.railway_index]
            for primitive in mesh.primitives:
                if not hasattr(primitive, "side_facing"):
                    continue
                self.assertEqual(len(primitive.side_facing), len(primitive.points))
                stations = primitive.metro_stations
                for station, normal in zip(stations, primitive.side_facing):
                    expected = railway.frame(station).across * primitive.panel[1]
                    self.assert_vec_close(normal, expected)
                    checked += 1
        self.assertGreater(checked, 100)

    def test_export_audit_rejects_a_missing_lateral_truss_row(self):
        r = self.railways[0]
        mesh = SparseMetroRibbon(
            r, 1, bay=15, step=2, supports=0, arches=True, metro_side=r.metro_side
        ).build()
        mesh.primitives = [
            p
            for p in mesh.primitives
            if not (p.owner.endswith("/ side arches") and p.panel[1] == -1)
        ]
        with self.assertRaisesRegex(InvariantViolation, "missing a lateral truss row"):
            audit_system(self.railways, [mesh])

    def test_coach_shells_are_closed_and_missing_floor_is_detected(self):
        r = self.railways[0]
        m = OrbitMetroTrain(
            r, 1, r.station_at_parameter(r.snapshot_u), normal_side=r.metro_side
        ).build()
        for shell in m.body_shells:
            check_closed_shell(shell)
        shell = m.body_shells[1]
        normal = m.car_poses[1].normal
        opened = tuple(p for p in shell if p.normal.dot(normal) > -0.999999)
        self.assertEqual(len(opened), len(shell) - 1)
        with self.assertRaisesRegex(InvariantViolation, "open edge"):
            check_closed_shell(opened)

    def test_windows_and_vents_stay_inside_their_parent_faces(self):
        for r in self.railways:
            m = OrbitMetroTrain(
                r, r.index + 1, r.station_at_parameter(r.snapshot_u), normal_side=r.metro_side
            ).build()
            for shell in m.body_shells:
                for face in shell:
                    origin = face.points[0]
                    x = (face.points[1] - origin).unit()
                    y = face.normal.cross(x).unit()
                    project = lambda q: ((q - origin).dot(x), (q - origin).dot(y))
                    polygon = Polygon([project(q) for q in face.points]).buffer(1e-7)
                    for detail in face.details:
                        for q in detail.points:
                            self.assertAlmostEqual((q - origin).dot(face.normal), 0, places=7)
                            self.assertTrue(polygon.covers(Point(project(q))))

    def test_coach_collision_check_detects_known_intersections(self):
        def pose(origin, tangent=Vec3(1, 0, 0), across=Vec3(0, 1, 0)):
            return CarPose(
                0,
                origin,
                tangent,
                across,
                Vec3(0, 0, 1),
                (0, 0),
                (Vec3(0, 0, 0), Vec3(5, 0, 0)),
                8,
                5,
            )

        a = pose(Vec3(0, 0, 0))
        self.assertTrue(coach_boxes_overlap(a, pose(Vec3(3, 0, 0))))
        self.assertFalse(coach_boxes_overlap(a, pose(Vec3(9, 0, 0))))
        q = math.sqrt(0.5)
        self.assertTrue(coach_boxes_overlap(a, pose(Vec3(3, 0, 0), Vec3(q, q, 0), Vec3(-q, q, 0))))

    def test_export_audit_catches_wrong_way_arches(self):
        r = self.railways[0]
        mesh = SparseMetroRibbon(
            r, 1, bay=15, step=2, supports=0, arches=True, metro_side=r.metro_side
        ).build()
        arcs = {
            p.panel: p
            for p in mesh.primitives
            if p.owner.endswith("/ side arches") and len(p.points) == 25 and p.panel[0] == 0
        }
        # Invert both complete rows of one bay. They remain paired and attached,
        # isolating the old wrong-side architectural assumption.
        for piece in (
            p
            for p in mesh.primitives
            if p.owner.endswith(("/ side arches", "/ truss bracing")) and p.panel[0] == 0
        ):
            stations = getattr(piece, "stations", None)
            if stations is None:
                arc = arcs[piece.panel]
                starts = arc.stations[0], arc.stations[-1]
                s = min(
                    starts,
                    key=lambda s: math.sqrt(
                        (piece.points[0] - r.point(s, piece.panel[1] * r.width / 2)).dot(
                            piece.points[0] - r.point(s, piece.panel[1] * r.width / 2)
                        )
                    ),
                )
                stations = (s, s)
            piece.points = tuple(
                point - r.frame(s).normal * (2 * (point - r.frame(s).origin).dot(r.frame(s).normal))
                for point, s in zip(piece.points, stations)
            )
        with self.assertRaisesRegex(InvariantViolation, "Arch has turned"):
            audit_system(self.railways, [mesh])

    def test_tiny_aligned_gaps_join_without_spanning_occlusions(self):
        lines = [
            LineString([(0, 0), (2, 0)]),
            LineString([(2.2, 0), (4, 0)]),
            LineString([(6, 0), (8, 0)]),
            LineString([(2, 0.3), (4, 0.3)]),
        ]
        joined = join_nearby_paths(lines, gap=0.45)
        self.assertEqual(len(joined), 3)
        self.assertTrue(
            any(
                list(line.coords)[0] == (0, 0) and list(line.coords)[-1] == (4, 0)
                for line in joined
            )
        )


if __name__ == "__main__":
    unittest.main()
