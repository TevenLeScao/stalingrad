"""Depth, layer separation and cached-plan contracts of the accepted canal."""

import unittest
from types import SimpleNamespace

import numpy as np
from test_canal import Circle

from stalingrad.canal_depth import ITINERARY, AbsoluteDepth
from stalingrad.canal_geometry import CanalMesh
from stalingrad.canal_itinerary import (
    InvalidCachedDepth,
    assemble_fixed_itinerary,
    audit_members,
    audit_separation,
    prepare_fixed_itinerary,
)
from stalingrad.canal_junctions import JunctionDepth
from stalingrad.canal_profile import CanalDetailOptions, MiddleCanalPath
from stalingrad.geometry import Mesh, Vec3


class CanalDepthTests(unittest.TestCase):
    def test_absolute_depth_is_closed_and_matches_its_plateaus(self):
        source = Circle()
        depth = AbsoluteDepth(source, JunctionDepth(source.length, [(10, 20, 15), (60, 70, -12)]))
        self.assertAlmostEqual(source.frame(15).origin.y + depth.value(15), 15)
        self.assertAlmostEqual(source.frame(65).origin.y + depth.value(65), -12)
        self.assertAlmostEqual(depth.value(0), depth.value(source.length))

    def test_positive_centre_depth_does_not_allow_a_mixed_crossing(self):
        water = CanalMesh(SimpleNamespace(source=SimpleNamespace(index=2)))
        water.face(
            [Vec3(-3, -2, -3), Vec3(3, 4, -3), Vec3(3, 4, 3), Vec3(-3, -2, 3)],
            "#ffffff",
            two_sided=True,
        )
        rail = Mesh("01 / METRO ORBIT / visibility geometry")
        rail.railway_index = 0
        rail.face(
            [Vec3(-2, 0, -2), Vec3(2, 0, -2), Vec3(2, 0, 2), Vec3(-2, 0, 2)],
            "#ffffff",
            two_sided=True,
        )
        reference = SimpleNamespace(tracks=[rail], trains=[])
        report = audit_separation(reference, water)
        self.assertGreater(report["surface_pairs_checked"], 0)
        self.assertFalse(report["checks_passed"])
        corrected = CanalMesh(water.path)
        corrected.face(
            [p + Vec3(0, 5, 0) for p in water.primitives[0].points], "#ffffff", two_sided=True
        )
        self.assertTrue(audit_separation(reference, corrected)["checks_passed"])

    def test_sparse_iron_members_are_checked_against_actual_water_surfaces(self):
        water = CanalMesh(SimpleNamespace(source=SimpleNamespace(index=2)))
        water.face(
            [Vec3(-2, 0, -2), Vec3(2, 0, -2), Vec3(2, 0, 2), Vec3(-2, 0, 2)],
            "#ffffff",
            two_sided=True,
        )
        iron = Mesh("bridge brace")
        iron.railway_index = 0
        brace = iron.line([Vec3(-3, -1, 0), Vec3(3, -1, 0)])
        reference = SimpleNamespace(tracks=[iron])
        self.assertTrue(audit_members(reference, water)["checks_passed"])
        brace.points = (Vec3(-3, -1, 0), Vec3(3, 1, 0))
        with self.assertRaisesRegex(ValueError, "intersects"):
            audit_members(reference, water)

    def test_cached_depth_rejects_nonfinite_controls_wrong_shape_and_wrong_itinerary(self):
        source = Circle()
        reference = SimpleNamespace(railways=[None, None, source])
        report = {
            "samples": 4096,
            "itinerary": [{"stop": s.number, "phase": s.phase, "mode": s.mode} for s in ITINERARY],
        }
        cases = (
            {"values": np.full(4096, np.nan), "length": source.length, "report": report},
            {"values": np.zeros((4096, 2)), "length": source.length, "report": report},
            {"values": np.zeros(4096), "length": source.length, "report": {"samples": 4096}},
        )
        for case in cases:
            with self.subTest(case=list(case["report"])):
                with self.assertRaises(InvalidCachedDepth):
                    prepare_fixed_itinerary(reference, depth_data=case)

    def test_changed_lock_positions_require_a_new_plan(self):
        path = MiddleCanalPath(Circle(), samples=128)
        with self.assertRaisesRegex(ValueError, "new canal plan"):
            assemble_fixed_itinerary(
                None, SimpleNamespace(path=path), details=CanalDetailOptions(lock_phases=(0.1, 0.6))
            )


if __name__ == "__main__":
    unittest.main()
