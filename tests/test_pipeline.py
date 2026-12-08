"""Cache invalidation and plotting contracts without exporting a full scene."""

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from stalingrad import Camera, Mesh, Vec3, View
from stalingrad.layout_cache import PlacementCache, layout_key
from stalingrad.metro_export import validate_plot
from stalingrad.metro_rendering import SparseMetroRenderer


class PipelineTests(unittest.TestCase):
    def test_layout_key_changes_with_geometry_and_drawing_options(self):
        railway = SimpleNamespace(
            guide=np.zeros((4, 2)),
            depth_profile=np.zeros(4),
            width=5.2,
            metro_side=1,
            snapshot_u=0.4,
            roll_controls=(),
        )
        original = layout_key([railway], {"pen_width": 0.3})
        self.assertNotEqual(original, layout_key([railway], {"pen_width": 0.5}))
        railway.guide[0, 0] = 1
        self.assertNotEqual(original, layout_key([railway], {"pen_width": 0.3}))

    def test_cached_layouts_round_trip_and_invalid_entries_are_ignored(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = PlacementCache(directory)
            railways = [SimpleNamespace(length=10.0)]
            cache.save("layout", [(1.0, 6.0)], {"spacing": "uniform"})
            self.assertEqual(
                cache.load("layout", railways, 2), ([(1.0, 6.0)], {"spacing": "uniform"})
            )
            self.assertIsNone(cache.load("layout", railways, 3))
            self.assertIsNone(cache.load("layout", [SimpleNamespace(length=5.0)], 2))
            (Path(directory) / "layout.json").write_text("broken json")
            self.assertIsNone(cache.load("layout", railways, 2))

    def test_sparse_export_removes_micro_strokes_and_rejects_filled_artwork(self):
        mesh = Mesh("engineering lines")
        mesh.line((Vec3(0, 0, 0), Vec3(100, 0, 100)))
        mesh.line((Vec3(30, 0, 10), Vec3(30.1, 0, 10)))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "drawing.svg"
            renderer = SparseMetroRenderer(Mesh("ground"), [mesh], pen_width=0.3)
            renderer.single(path, View("TEST", Camera(90, 0, Vec3(0, 0, 0))))
            root = validate_plot(path)
            groups = [g for g in root.iter() if "data-structure" in g.attrib]
            self.assertEqual(sum(len(g) for g in groups), 1)
            path.write_text(path.read_text().replace('fill="none"', 'fill="white"', 1))
            with self.assertRaisesRegex(ValueError, "unfilled black"):
                validate_plot(path)


if __name__ == "__main__":
    unittest.main()
