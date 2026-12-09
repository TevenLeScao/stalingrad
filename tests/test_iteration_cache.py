"""Independent stages must invalidate their own caches, not unrelated art edits."""

import shutil
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from stalingrad.canal_iteration import depth_key, scene_key
from stalingrad.canal_profile import CanalDetailOptions, CanalProfile
from stalingrad.iteration_cache import IterationCache, module_dependencies, source_fingerprint


class IterationCacheTests(unittest.TestCase):
    def test_outside_boat_edits_reuse_depth_but_invalidate_the_decorated_scene(self):
        root = Path(__file__).resolve().parents[1]
        details = CanalDetailOptions(boat_outside=True, boat_phase=0.918, boat_scale=2.3)
        changed = replace(details, boat_phase=0.9, boat_scale=3, boat_from_below=True)
        before = depth_key(root, "metro", CanalProfile(), details)
        after = depth_key(root, "metro", CanalProfile(), changed)
        self.assertEqual(before, after)
        self.assertNotEqual(scene_key(root, before, details), scene_key(root, after, changed))
        inside = replace(details, boat_outside=False)
        self.assertNotEqual(before, depth_key(root, "metro", CanalProfile(), inside))
        self.assertNotEqual(
            depth_key(root, "metro", CanalProfile(), inside),
            depth_key(root, "metro", CanalProfile(), replace(inside, boat_scale=3)),
        )

    def test_boat_pose_source_is_separate_from_depth_dependencies(self):
        project = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shutil.copytree(
                project / "stalingrad",
                root / "stalingrad",
                ignore=shutil.ignore_patterns("__pycache__"),
            )
            details = CanalDetailOptions(boat_outside=True)
            before = depth_key(root, "metro", CanalProfile(), details)
            decorated = scene_key(root, before, details)
            path = root / "stalingrad/canal_layout.py"
            source = path.read_text()
            path.write_text(
                source.replace("65 if from_below else -25", "66 if from_below else -25")
            )
            self.assertEqual(before, depth_key(root, "metro", CanalProfile(), details))
            self.assertNotEqual(decorated, scene_key(root, before, details))
            path.write_text(source.replace("abs(value) < 1e-8", "abs(value) < 1e-7"))
            self.assertNotEqual(before, depth_key(root, "metro", CanalProfile(), details))

    def test_metro_dependencies_ignore_canal_edits_but_include_shared_geometry(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "metro_scene.py").write_text("from .geometry import POINT\n")
            (root / "geometry.py").write_text("POINT = 1\n")
            (root / "canal_details.py").write_text("BOAT = 1\n")
            modules = module_dependencies(root, ("metro_scene",))
            original = source_fingerprint(root, modules)
            (root / "canal_details.py").write_text("BOAT = 2\n")
            self.assertEqual(original, source_fingerprint(root, modules))
            (root / "geometry.py").write_text("POINT = 2\n")
            self.assertNotEqual(original, source_fingerprint(root, modules))

    def test_selected_geometry_definitions_ignore_boat_decoration_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = "class Chart:\n    value = 1\n\nclass Boat:\n    value = 1\n"
            path = root / "details.py"
            path.write_text(source)
            original = source_fingerprint(root, {"details": ("Chart",)})
            path.write_text(
                source.replace("class Boat:\n    value = 1", "class Boat:\n    value = 2")
            )
            self.assertEqual(original, source_fingerprint(root, {"details": ("Chart",)}))
            path.write_text(
                source.replace("class Chart:\n    value = 1", "class Chart:\n    value = 2")
            )
            self.assertNotEqual(original, source_fingerprint(root, {"details": ("Chart",)}))

    def test_depth_cache_round_trip_and_corrupt_controls_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = IterationCache(directory)
            plan = SimpleNamespace(
                depth=SimpleNamespace(values=np.zeros(4096)),
                path=SimpleNamespace(length=100),
                report={"samples": 4096, "itinerary": []},
            )
            cache.save_depth("plan", plan)
            self.assertEqual(cache.load_depth("plan")["length"], 100)
            (Path(directory) / "depth" / "plan.json").write_text('{"values": [0]}')
            self.assertIsNone(cache.load_depth("plan"))

    def test_selected_definitions_include_module_constants_and_imports(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "details.py"
            source = "import math\nHEIGHT = 1\nclass Chart:\n    value = HEIGHT\n"
            path.write_text(source)
            key = source_fingerprint(root, {"details": ("Chart",)})
            path.write_text(source.replace("HEIGHT = 1", "HEIGHT = 2"))
            self.assertNotEqual(key, source_fingerprint(root, {"details": ("Chart",)}))
            path.write_text(source.replace("import math", "import cmath"))
            self.assertNotEqual(key, source_fingerprint(root, {"details": ("Chart",)}))

    def test_failed_cache_write_keeps_valid_data_and_leaves_no_temporary_files(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = IterationCache(directory)
            plan = SimpleNamespace(
                depth=SimpleNamespace(values=np.zeros(4096)),
                path=SimpleNamespace(length=100),
                report={"samples": 4096, "itinerary": []},
            )
            cache.save_depth("plan", plan)
            plan.depth.values[0] = np.nan
            with self.assertRaises(ValueError):
                cache.save_depth("plan", plan)
            self.assertEqual(cache.load_depth("plan")["values"][0], 0)
            self.assertEqual([p.name for p in (Path(directory) / "depth").iterdir()], ["plan.json"])

    def test_decorated_or_incomplete_ribbons_are_not_reused(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = IterationCache(directory)
            with self.assertRaises(ValueError):
                cache.save_ribbon("decorated", SimpleNamespace(features=["boat"]))
            cache.save_ribbon(
                "incomplete", SimpleNamespace(features=[], boundaries={}, primitives=[])
            )
            self.assertIsNone(cache.load_ribbon("incomplete"))

    def test_lock_positions_and_detail_tilts_invalidate_the_clearance_plan(self):
        root = Path(__file__).resolve().parents[1]
        original = depth_key(root, "metro", CanalProfile(), CanalDetailOptions())
        self.assertNotEqual(
            original, depth_key(root, "metro", CanalProfile(), CanalDetailOptions(lock_lean=0.6))
        )
        self.assertNotEqual(
            original,
            depth_key(root, "metro", CanalProfile(), CanalDetailOptions(lock_phases=(0.1, 0.6))),
        )


if __name__ == "__main__":
    unittest.main()
