"""Local central overrides leave the baseline and distant geometry intact."""

import math
import unittest
from types import SimpleNamespace

from stalingrad.braid_crossings import MetroCrossingRules, apply_central_ab_rule
from stalingrad.braid_design import ORIGINAL_DESIGN, center_under_b_study
from stalingrad.braid_geometry import BankAdjusted
from stalingrad.geometry import Vec3
from stalingrad.orbit_paths import OrbitCrossing
from stalingrad.ribbon_geometry import RibbonFrame


class BraidCenterTests(unittest.TestCase):
    def test_under_b_override_changes_only_central_ab_crossings(self):
        class Track:
            def center(self, u):
                return {0: Vec3(-3, 0, -3), 1: Vec3(3, 0, 3), 2: Vec3(20, 0, 0)}[u]

        reference = SimpleNamespace(railways=[Track()])
        crossings = [OrbitCrossing(0, i, 1, i) for i in range(3)]
        original = [1, -1, 1]
        signs, changed = apply_central_ab_rule(
            reference, crossings, original, MetroCrossingRules(central_ab_order="a_under_b")
        )
        self.assertEqual(signs, [-1, -1, 1])
        self.assertEqual(changed, [0])
        self.assertEqual(original, [1, -1, 1])

    def test_small_bank_adjustment_flattens_lower_span_without_moving_centerline(self):
        class Source:
            def parameter(self, s):
                return s

            def frame(self, s):
                angle = math.radians(30)
                across = Vec3(0, math.sin(angle), math.cos(angle))
                tangent = Vec3(1, 0, 0)
                return RibbonFrame(Vec3(s, 0, 0), tangent, across, tangent.cross(across))

        source = Source()
        adjusted = BankAdjusted(source, maximum_degrees=6)
        old = source.frame(0.67)
        new = adjusted.frame(0.67)
        angle = math.degrees(math.acos(max(-1, min(1, old.across.dot(new.across)))))
        self.assertAlmostEqual(angle, 6)
        self.assertEqual(old.origin, new.origin)
        self.assertLess(abs(new.across.y), abs(old.across.y))
        self.assertEqual(source.frame(0.17), adjusted.frame(0.17))
        self.assertEqual(source.frame(0.85), adjusted.frame(0.85))
        self.assertLess(old.normal.y * new.normal.y, 1)
        self.assertGreater(old.normal.y * new.normal.y, 0)

    def test_local_preset_keeps_original_ink_and_only_frees_central_canal_windows(self):
        study = center_under_b_study()
        self.assertTrue(study.changes_metro)
        self.assertFalse(study.cleanup.enabled)
        self.assertEqual(study.ink, ORIGINAL_DESIGN.ink)
        changed = [
            s.number
            for a, s in zip(ORIGINAL_DESIGN.crossings.stops, study.crossings.stops)
            if a != s
        ]
        self.assertEqual(changed, [4, 10])
        self.assertEqual(ORIGINAL_DESIGN.metro_crossings.central_ab_order, "original")
        self.assertEqual(study.metro_crossings.b_bank_degrees, 6)

    def test_broad_underface_is_above_b_while_the_other_a_passage_stays_below(self):
        from stalingrad.braid_design import center_a_over_b_study

        class Track:
            metro_side = 1

            def center(self, u):
                return Vec3(u, 0, 0)

            def station_at_parameter(self, u):
                return u

            def frame(self, u):
                return SimpleNamespace(normal=Vec3(0, -1 if u == 0 else 1, 0))

        reference = SimpleNamespace(railways=[Track()])
        crossings = [OrbitCrossing(0, 0, 1, 0), OrbitCrossing(0, 1, 1, 1)]
        study = center_a_over_b_study()
        signs, changed = apply_central_ab_rule(reference, crossings, [-1, 1], study.metro_crossings)
        self.assertEqual(signs, [1, -1])
        self.assertEqual(changed, [0, 1])
        self.assertEqual(study.ink.crossing_occlusion, "whole_bridge")
        self.assertFalse(study.cleanup.enabled)

    def test_reversing_the_whole_bridge_order_keeps_bank_and_visibility_settings(self):
        from dataclasses import replace

        from stalingrad.braid_design import center_a_over_b_study, center_a_under_b_whole_study

        above = center_a_over_b_study()
        below = center_a_under_b_whole_study()
        self.assertEqual(
            below,
            replace(
                above,
                metro_crossings=replace(above.metro_crossings, central_ab_order="a_under_b"),
                junction=below.junction,
            ),
        )
        self.assertEqual(below.ink.crossing_occlusion, "whole_bridge")
        self.assertEqual(below.metro_crossings.b_bank_degrees, 6)
