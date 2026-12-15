"""Different sources and track styles share geometry, without NC.1 assumptions."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from stalingrad.canal_geometry import CanalMesh
from stalingrad.geometry import Mesh
from stalingrad.metro_export import export_scene, validate_plot
from stalingrad.metro_meshes import RibbonMesh
from stalingrad.metro_scene import MetroOptions, build_scene
from stalingrad.scene import build_track_scene
from stalingrad.tracks import (
    TRACK_TYPES,
    CanalTrack,
    MetroTrack,
    PlainRibbonTrack,
    make_track,
    register_track_type,
)
from stalingrad.trajectories import (
    TRAJECTORIES,
    SampledTrajectory,
    load_trajectory,
    register_trajectory,
)


def loop_source():
    time = np.arange(64) / 64 * np.pi * 2
    curves = tuple(
        np.column_stack((center + 30 * np.cos(time), 30 * np.sin(time))) for center in (-90, 0, 90)
    )
    return SampledTrajectory(
        "test-loops", curves, phase=0.25, period=12, depths=tuple(np.zeros(64) for _ in curves)
    )


class ExtensionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = loop_source()
        # An unrelated physical orbit must never be read to audit a new source.
        with patch("stalingrad.orbit_checks.TimedThreeBodyOrbit", side_effect=AssertionError):
            cls.scene = build_track_scene(
                cls.source,
                (
                    MetroTrack(supports=0, trains=False, step=2),
                    CanalTrack(),
                    PlainRibbonTrack(step=2),
                ),
            )

    def test_source_preserves_model_coordinates_shared_phase_and_closed_frames(self):
        self.assertEqual(self.scene.trajectory.metadata["time"], 3)
        for index, path in enumerate(self.scene.railways):
            anchor = path.center(path.snapshot_u)
            self.assertAlmostEqual(anchor.x, (-90, 0, 90)[index])
            self.assertAlmostEqual(anchor.z, 30)
            self.assertAlmostEqual(path.parameter(path.station_at_parameter(1.25)), 1.25)
            self.assertLess(
                (path.frame(0).origin - path.frame(path.length).origin).dot(
                    path.frame(0).origin - path.frame(path.length).origin
                ),
                1e-12,
            )

    def test_styles_build_distinct_structures_on_unchanged_carriers(self):
        self.assertIsInstance(self.scene.meshes[0], RibbonMesh)
        self.assertIsInstance(self.scene.meshes[1], CanalMesh)
        self.assertIn("PLAIN RIBBON", self.scene.meshes[2].owner)
        self.assertTrue(self.scene.reports["invariant_report"]["checks_passed"])
        self.assertTrue(self.scene.reports["canal_geometry_reports"][0]["checks_passed"])

    def test_json_source_and_mixed_styles_export_a_valid_plot(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "orbit.json"
            source.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "name": self.source.name,
                        "curves": [curve.tolist() for curve in self.source.curves],
                        "phase": self.source.phase,
                        "period": self.source.period,
                        "depths": [depth.tolist() for depth in self.source.depths],
                    }
                )
            )
            loaded = load_trajectory(source)
            self.assertEqual(loaded.metadata, self.source.metadata)
            svg, stats = export_scene(self.scene, folder, preview_width=None, name="mixed_tracks")
            self.assertGreater(stats["paths"], 0)
            self.assertEqual(stats["trajectory"]["name"], "test-loops")
            validate_plot(svg)
            self.assertFalse(svg.with_suffix(".png").exists())

    def test_standalone_metro_accepts_a_custom_source_without_approved_refinements(self):
        scene = build_scene(MetroOptions(supports=0, trains=False, step=2), trajectory=self.source)
        self.assertEqual(scene.statistics()["trajectory"], "test-loops")
        self.assertNotIn("central_refinement_report", scene.reports)

    def test_a_new_style_needs_only_a_mesh_builder(self):
        class Centerline:
            def build(self, path, number):
                mesh = Mesh(f"{number:02d} / CENTERLINE")
                mesh.line(tuple(path.frame(path.length * i / 64).origin for i in range(65)))
                return [mesh]

        with patch.dict(TRACK_TYPES), patch.dict(TRAJECTORIES):
            register_track_type("centerline", Centerline)
            register_trajectory("loops", loop_source)
            scene = build_track_scene("loops", ("centerline",) * 3)
            self.assertEqual([mesh.railway_index for mesh in scene.meshes], [0, 1, 2])
            self.assertIsInstance(make_track("centerline"), Centerline)
            with self.assertRaisesRegex(ValueError, "already registered"):
                register_track_type("metro", Centerline)
            with self.assertRaisesRegex(ValueError, "already registered"):
                register_trajectory("nc1", loop_source)

    def test_invalid_sources_and_incomplete_style_lists_fail_clearly(self):
        for overrides in (
            {"curves": self.source.curves[:2]},
            {"phase": 1.0},
            {"normal_sides": (1, 0, 1)},
            {"period": float("nan")},
            {"depths": (np.zeros(8),) * 3},
            {"curves": (np.zeros((64, 2)),) * 3},
            {"curves": (np.full((64, 2), np.nan),) * 3},
        ):
            with self.subTest(overrides=list(overrides)), self.assertRaises(ValueError):
                SampledTrajectory(**({"name": "invalid", "curves": self.source.curves} | overrides))
        with self.assertRaisesRegex(ValueError, "one track style"):
            build_track_scene(self.source, ("ribbon",))
        with self.assertRaisesRegex(ValueError, "Unknown track"):
            make_track("missing")
        with self.assertRaisesRegex(ValueError, "Unknown trajectory"):
            load_trajectory("missing")


if __name__ == "__main__":
    unittest.main()
