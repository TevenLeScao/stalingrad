"""Geometry cache integrity and invalidation inputs."""

import tempfile
import unittest
from pathlib import Path

from shapely.geometry import LineString, box

from stalingrad.vector_cache import VectorCache, vector_key


class VectorCacheTests(unittest.TestCase):
    def test_source_controls_and_actual_coordinates_all_affect_cache_key(self):
        line = LineString([(0, 0), (10, 0)])
        key = vector_key("source", {"margin": 0.8}, [line])
        for changed in (
            vector_key("new source", {"margin": 0.8}, [line]),
            vector_key("source", {"margin": 1.0}, [line]),
            vector_key("source", {"margin": 0.8}, [LineString([(0, 0), (11, 0)])]),
        ):
            self.assertNotEqual(key, changed)

    def test_round_trip_and_corrupt_geometry_are_cache_misses(self):
        with tempfile.TemporaryDirectory() as folder:
            cache = VectorCache(folder)
            geometry = box(0, 0, 20, 10)
            cache.save("mask", "key", geometry, {"margin": 0.8})
            actual, metadata = cache.load("mask", "key")
            self.assertTrue(actual.equals(geometry))
            self.assertEqual(metadata, {"margin": 0.8})
            path = Path(folder) / "mask/key.json"
            for contents in (
                "broken json",
                '{"wkb":"invalid","metadata":{}}',
                '{"wkb":"010700000000000000","metadata":{}}',
            ):
                path.write_text(contents)
                self.assertIsNone(cache.load("mask", "key"))
