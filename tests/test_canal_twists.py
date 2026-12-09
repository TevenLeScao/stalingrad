"""Actual ribbon winding, equal faces and side visibility for the two twists."""

import math
import unittest
from dataclasses import replace

from test_canal import Circle

from stalingrad.canal_checks import audit_canal
from stalingrad.canal_details import Chart
from stalingrad.canal_geometry import CanalPath, CanalRibbon, CanalStyle
from stalingrad.canal_layout import CanalLayout
from stalingrad.canal_placements import OUTER_AND_CENTRAL_PROFILE, PLACEMENTS
from stalingrad.canal_profile import TWISTED_PROFILE, CanalProfile, MiddleCanalPath
from stalingrad.geometry import Camera, Mesh, Vec3
from stalingrad.metro_rendering import SparseMetroRenderer


class CanalTwistTests(unittest.TestCase):
    def test_twist_entries_roll_continuously_without_reversing_after_the_locks(self):
        path = MiddleCanalPath(Circle(radius=80), samples=256, profile=OUTER_AND_CENTRAL_PROFILE)
        for phase in path.lock_phases:
            angles = []
            for i in range(257):
                station = phase * path.length + 12 + 64 * i / 256
                frame = path.frame(station)
                base = Vec3(0, 1, 0).cross(frame.tangent)
                angles.append(math.atan2(frame.across.y, frame.across.dot(base)))
            steps = [
                math.atan2(math.sin(b - a), math.cos(b - a)) for a, b in zip(angles, angles[1:])
            ]
            self.assertLessEqual(max(steps), 1e-8)
            self.assertGreater(min(steps), -math.radians(1))
            self.assertLess(sum(steps), -math.radians(20))

    def test_long_reaches_have_no_corridor_pinches_and_lock_frames_stay_unchanged(self):
        source = Circle(radius=80)
        after = MiddleCanalPath(source, samples=256, profile=OUTER_AND_CENTRAL_PROFILE)
        before = MiddleCanalPath(
            source,
            samples=256,
            profile=replace(OUTER_AND_CENTRAL_PROFILE, flatten_at_locks_only=False),
        )
        for phase in (0.28, 0.286, 0.29, 0.30, 0.78, 0.787, 0.79, 0.80):
            station = phase * after.length
            self.assertAlmostEqual(after.outer_weight(station), 1)
            self.assertAlmostEqual(after.width_at(station), CanalPath.width_at(after, station))
        for phase in after.lock_phases:
            for offset in (-10, -7.2, -2, 0, 2, 7.2, 10):
                station = phase * after.length + offset
                self.assertAlmostEqual(after.width_at(station), before.width_at(station))
                for lateral, height in ((-3, 0), (3, 0.65), (0, 4.6)):
                    delta = after.point(station, lateral, height) - before.point(
                        station, lateral, height
                    )
                    self.assertLess(delta.dot(delta), 1e-16)

    def test_outer_and_central_combination_has_four_matching_half_turns(self):
        profile = OUTER_AND_CENTRAL_PROFILE
        self.assertEqual(len(profile.twist_spans), 4)
        self.assertTrue(profile.allow_overlap)
        outer = PLACEMENTS[1].profile().twist_spans
        for span in outer:
            self.assertIn(span, profile.twist_spans)
        central = [span for span in profile.twist_spans if span not in outer]
        for start, end in central:
            self.assertAlmostEqual(end - start, 0.514)
        for actual, expected in zip(sorted(((a + b) / 2) % 1 for a, b in central), (0.171, 0.671)):
            self.assertAlmostEqual(actual, expected)
        path = MiddleCanalPath(
            Circle(radius=80), CanalStyle(step=1.2), samples=256, profile=profile
        )
        report = audit_canal(CanalRibbon(path).build(), Camera(90, 0))
        self.assertTrue(report["symmetric_twist_layout"])
        self.assertAlmostEqual(report["twist_turns"], -2)
        self.assertAlmostEqual(report["actual_twist_turns"], -2)
        self.assertTrue(all(abs(turn["degrees"] + 180) < 1e-7 for turn in report["twists"]))
        self.assertAlmostEqual(path.twist_angle(path.length) - path.twist_angle(0), -2 * math.tau)

    def test_wrapped_twists_remain_smooth_and_closed_across_the_loop_seam(self):
        profile = CanalProfile(
            twist_spans=((0.42, 0.677), (0.92, 1.177)), twist_degrees=180, clearance_margin=0.3
        )
        path = MiddleCanalPath(
            Circle(radius=80), CanalStyle(step=1.2), samples=256, profile=profile
        )
        self.assertTrue(path.in_twist(0))
        self.assertFalse(path.in_twist(path.length * 0.2))
        self.assertAlmostEqual(path.twist_angle(path.length) - path.twist_angle(0), math.tau)
        for i in range(41):
            station = i / 40 * path.length
            self.assertAlmostEqual(
                path.twist_angle(station + path.length / 2) - path.twist_angle(station), math.pi
            )
        report = audit_canal(CanalRibbon(path).build(), Camera(90, 0))
        self.assertTrue(report["checks_passed"])
        self.assertTrue(report["symmetric_twist_layout"])
        with self.assertRaises(ValueError):
            CanalProfile(twist_spans=((0.05, 0.3), (0.8, 1.2)), twist_degrees=180)

    def test_basin_annex_stays_on_the_inner_bank_when_the_ribbon_flips(self):
        path = self.path
        for phase in (0.1, 0.6):
            station = phase * path.length
            layout = CanalLayout(station, -1, 1, 0, 0)
            frame = path.frame(station)
            near = (path.frame(station - 18).origin + path.frame(station + 18).origin) * 0.5
            toward = near - frame.origin
            self.assertGreater(
                (frame.across * layout.inward_side(path)).dot(Vec3(toward.x, 0, toward.z)), 0
            )

    @classmethod
    def setUpClass(cls):
        cls.path = MiddleCanalPath(
            Circle(radius=80), CanalStyle(step=1.2), samples=512, profile=TWISTED_PROFILE
        )
        cls.mesh = CanalRibbon(cls.path).build()

    def test_actual_frames_make_two_symmetric_half_turns(self):
        report = audit_canal(self.mesh, Camera(90, 0))
        self.assertAlmostEqual(report["twist_turns"], 1)
        self.assertEqual(len(report["twists"]), 2)
        for twist in report["twists"]:
            self.assertAlmostEqual(twist["degrees"], 180)
        self.assertTrue(report["symmetric_twist_layout"])
        for i in range(41):
            station = i / 40 * self.path.length
            self.assertAlmostEqual(
                self.path.twist_angle(station + self.path.length / 2)
                - self.path.twist_angle(station),
                math.pi,
            )

    def test_quays_and_water_textures_have_identical_mirrored_faces(self):
        report = audit_canal(self.mesh, Camera(90, 0))
        self.assertEqual(report["canal_faces"], 2)
        self.assertEqual(report["mirrored_quay_boundaries"], 4)
        front = [
            p
            for p in self.mesh.primitives
            if hasattr(p, "water_coordinates") and p.water_coordinates[0][2] > 0
        ]
        back = [
            p
            for p in self.mesh.primitives
            if hasattr(p, "water_coordinates") and p.water_coordinates[0][2] < 0
        ]
        self.assertEqual(len(front), len(back))
        for a, b in zip(front, back):
            for pa, pb, (station, _, _) in zip(a.points, b.points, a.water_coordinates):
                frame = self.path.frame(station)
                mirrored = pa - frame.normal * (2 * (pa - frame.origin).dot(frame.normal))
                self.assertLess((mirrored - pb).dot(mirrored - pb), 1e-12)

    def test_structures_reflect_their_height_without_reversing_their_lean(self):
        for rigid in (False, True):
            front = Chart(self.path, self.path.length * 0.067, rigid=rigid, height_lean=0.4)
            back = Chart(self.path, front.station, rigid=rigid, height_lean=0.4, face=-1)
            for x, y, z in ((0, 0, 1), (2, 1, 3), (-4, -1, 0.2)):
                station = front.station if rigid else front.station + x
                frame = self.path.frame(station)
                point = front.point(x, y, z)
                mirrored = point - frame.normal * (2 * (point - frame.origin).dot(frame.normal))
                self.assertLess(
                    (mirrored - back.point(x, y, z)).dot(mirrored - back.point(x, y, z)), 1e-12
                )

    def test_upside_down_water_shows_only_its_underside_texture(self):
        front = next(
            p
            for p in self.mesh.primitives
            if hasattr(p, "water_coordinates")
            and p.water_coordinates[0][2] > 0
            and all(n.y < -0.05 for n in p.surface_facing)
        )
        key = tuple((s, y, -z) for s, y, z in front.water_coordinates)
        back = next(p for p in self.mesh.primitives if getattr(p, "water_coordinates", None) == key)
        renderer = SparseMetroRenderer(Mesh("ground"), [self.mesh], pen_width=0.3)
        strokes = renderer._strokes([front, back], Camera(90, 0))
        self.assertTrue(strokes)
        self.assertTrue(all("underside" in owner for owner, _ in strokes))

    def test_twist_endpoints_close_smoothly_and_width_stays_finite(self):
        self.assertAlmostEqual(self.path.twist_angle(self.path.length), math.tau)
        for start, end in TWISTED_PROFILE.twist_spans:
            for phase in (start, end):
                station = phase * self.path.length
                eps = 1e-4
                left = (self.path.twist_angle(station) - self.path.twist_angle(station - eps)) / eps
                right = (
                    self.path.twist_angle(station + eps) - self.path.twist_angle(station)
                ) / eps
                self.assertLess(abs(left - right), 1e-5)
            for i in range(101):
                width = self.path.width_at((start + (end - start) * i / 100) * self.path.length)
                self.assertTrue(math.isfinite(width))
                self.assertGreater(width, 0)
                self.assertLessEqual(width, self.path.width + 1e-6)
        with self.assertRaises(ValueError):
            CanalProfile(twist_spans=((0.2, 0.4), (0.3, 0.5)))
        with self.assertRaises(ValueError):
            CanalProfile(twist_spans=((0.2, 0.4),), twist_degrees=180)


if __name__ == "__main__":
    unittest.main()
