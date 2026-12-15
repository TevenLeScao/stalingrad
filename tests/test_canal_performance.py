"""Performance mechanisms preserve geometry and invalidate changed inputs."""

import copy
import pickle
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace

from shapely.geometry import LineString
from test_canal import Circle

from stalingrad.cache import SceneCache
from stalingrad.canal_junctions import JunctionDepth
from stalingrad.canal_profile import MiddleCanalPath
from stalingrad.geometry import Camera, Mesh, Vec3
from stalingrad.metro_rendering import join_nearby_paths
from stalingrad.metro_scene import MetroOptions
from stalingrad.output_cache import RenderBundles, output_key
from stalingrad.projection import Page
from stalingrad.svg import View


class PerformanceContractTests(unittest.TestCase):
    def test_frame_memo_is_reused_and_invalidated_when_depth_changes(self):
        path = MiddleCanalPath(Circle(radius=80), samples=128)
        first = path.frame(12)
        self.assertIs(first, path.frame(12))
        path.depth_profile = JunctionDepth(path.length, [(0, path.length, 10)])
        changed = path.frame(12)
        self.assertIsNot(first, changed)
        self.assertAlmostEqual(changed.origin.y - first.origin.y, 10)
        restored = pickle.loads(pickle.dumps(path))
        self.assertFalse(restored._frame_cache)
        self.assertEqual(restored.frame(12), changed)

    def test_joining_finds_entire_chain_even_when_first_line_is_in_the_middle(self):
        lines = [
            LineString([(1.2, 0), (2, 0)]),
            LineString([(2.2, 0), (3, 0)]),
            LineString([(0, 0), (1, 0)]),
        ]
        result = join_nearby_paths(lines, gap=0.25)
        self.assertEqual(len(result), 1)
        self.assertAlmostEqual(result[0].length, 3)
        self.assertEqual(set((result[0].coords[0], result[0].coords[-1])), {(0, 0), (3, 0)})
        self.assertEqual(
            len(join_nearby_paths([lines[2], LineString([(1.2, 0), (1.2, 1)])], gap=0.25)), 2
        )

    def test_render_key_ignores_object_identity_but_detects_mutable_geometry(self):
        mesh = Mesh("line")
        line = mesh.line([Vec3(0, 0, 0), Vec3(2, 0, 2)])
        scene = SimpleNamespace(
            meshes=[mesh],
            view=View("TEST", Camera(90, 0)),
            page=Page(),
            options=MetroOptions(),
            canal=SimpleNamespace(landmarks={}),
        )
        key = output_key(scene, "full", {"preview": 2200})
        self.assertEqual(key, output_key(copy.deepcopy(scene), "full", {"preview": 2200}))
        line.points = (line.points[0], Vec3(3, 0, 2))
        self.assertNotEqual(key, output_key(scene, "full", {"preview": 2200}))

    def test_render_bundle_checksum_rejects_corrupt_outputs(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "drawing.svg"
            source.write_bytes(b"original")
            cache = RenderBundles(root)
            cache.save("key", [source])
            self.assertEqual(cache.load("key"), {"drawing.svg": b"original"})
            archive = root / "render/key.zip"
            with zipfile.ZipFile(archive) as stream:
                metadata = stream.read("bundle.json")
            with zipfile.ZipFile(archive, "w") as stream:
                stream.writestr("bundle.json", metadata)
                stream.writestr("drawing.svg", b"changed")
            self.assertIsNone(cache.load("key"))

    def test_scene_cache_reuses_only_successfully_validated_reports(self):
        with tempfile.TemporaryDirectory() as folder:
            cache = SceneCache(folder)
            reports = {
                name: {"checks_passed": True}
                for name in (
                    "canal_geometry_report",
                    "canal_crossing_report",
                    "canal_member_report",
                    "junction_report",
                    "whole_bridge_report",
                )
            }
            scene = SimpleNamespace(reports=reports)
            cache.save("scene", "good", scene)
            self.assertIsNotNone(cache.load("scene", "good"))
            reports["canal_crossing_report"]["checks_passed"] = False
            cache.save("scene", "bad", scene)
            self.assertIsNone(cache.load("scene", "bad"))


if __name__ == "__main__":
    unittest.main()
