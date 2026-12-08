"""Placement, crop, plotting and cache contracts, independent of artistic coefficients."""

import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from shapely import union_all
from shapely.geometry import LineString, box

from stalingrad.geometry import Camera
from stalingrad.projection import Projection
from stalingrad.rotonde_composition import (
    CornerPlacement,
    RotondeCompositionOptions,
    bounds,
    compose_rotondes,
    retained_rotonde,
)
from stalingrad.rotonde_export import validate_plot_document
from stalingrad.rotonde_views import RotondeView, project_rotonde
from stalingrad.vector_cache import VectorCache


class PlacementTests(unittest.TestCase):
    def test_both_corner_anchors_preserve_aspect_and_relative_details(self):
        outline = LineString(box(3, 4, 13, 9).exterior.coords)
        detail = LineString([(5, 5), (7, 7)])
        for corner, expected in (
            ("lower-left", (20, 20, 40, 30)),
            ("upper-right", (0, 30, 20, 40)),
        ):
            with self.subTest(corner=corner):
                placed, scale = CornerPlacement(20, corner, (20, 30)).apply([outline, detail])
                self.assertEqual(bounds(placed), expected)
                self.assertAlmostEqual(placed[1].length / detail.length, scale)
                self.assertAlmostEqual(placed[0].length / outline.length, scale)

    def test_empty_degenerate_and_invalid_placements_are_rejected(self):
        placement = CornerPlacement(20, "lower-left", (0, 0))
        for lines in ([], [LineString([(0, 0), (0, 2)])]):
            with self.assertRaises(ValueError):
                placement.apply(lines)
        with self.assertRaises(ValueError):
            CornerPlacement(float("nan"), "lower-left", (0, 0)).apply(
                [LineString([(0, 0), (2, 2)])]
            )

    def test_cutaway_crop_removes_wings_and_steps_but_keeps_lower_counter(self):
        lines = (
            LineString([(-15, 0), (15, 0)]),
            LineString([(-15, 3), (-10, 3)]),
            LineString([(-2, 25), (2, 25)]),
            LineString([(-2, 29), (2, 30)]),
        )
        view = RotondeView("cutaway", lines, Projection(Camera(90, 13), 1, 0, 0), 11.5, 0)
        retained = retained_rotonde(view)
        self.assertAlmostEqual(bounds(retained)[0], -12.08)
        self.assertAlmostEqual(bounds(retained)[2], 12.08)
        self.assertEqual(bounds(retained)[3], 25)
        self.assertTrue(any(line.equals(lines[2]) for line in retained))

    def test_invalid_composition_options_are_rejected(self):
        for options in (
            {"cutaway_scale": -1},
            {"reference_width": 0},
            {"track_margin": -0.1},
            {"braid_rotation": float("nan")},
        ):
            with self.subTest(options=options), self.assertRaises(ValueError):
                RotondeCompositionOptions(**options)


class CompositionIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.cache = VectorCache(Path(cls.folder.name))
        cls.composition = compose_rotondes(cache=cls.cache)

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_repeated_builds_are_identical_and_layout_changes_reuse_views_and_mask(self):
        with (
            patch(
                "stalingrad.rotonde_views.ExactRotondeRenderer._view",
                side_effect=AssertionError("cached view was rebuilt"),
            ),
            patch(
                "stalingrad.rotonde_composition.braid_occluder",
                side_effect=AssertionError("cached mask was rebuilt"),
            ),
        ):
            repeated = compose_rotondes(cache=self.cache)
            adjusted = compose_rotondes(
                replace(self.composition.options, cutaway_scale=0.7), cache=self.cache
            )
        self.assertEqual(repeated.document(), self.composition.document())
        self.assertTrue(all(adjusted.cache_hits.values()))
        self.assertLess(
            adjusted.layout["cutaway"]["total_width_mm"],
            repeated.layout["cutaway"]["total_width_mm"],
        )

    def test_camera_model_source_and_pen_changes_invalidate_projection_cache(self):
        from stalingrad.rotonde_geometry import RotondeStudy

        for kwargs in (
            {"camera": Camera(46, 23)},
            {"model": RotondeStudy(height=20)},
            {"pen_width": 0.2},
        ):
            with (
                self.subTest(kwargs=kwargs),
                patch(
                    "stalingrad.rotonde_views.ExactRotondeRenderer._view",
                    side_effect=RuntimeError("projection requested"),
                ),
                self.assertRaisesRegex(RuntimeError, "projection requested"),
            ):
                project_rotonde("exterior", cache=self.cache, **kwargs)
        with (
            patch("stalingrad.rotonde_views.source_fingerprint", return_value="changed source"),
            patch(
                "stalingrad.rotonde_views.ExactRotondeRenderer._view",
                side_effect=RuntimeError("projection requested"),
            ),
            self.assertRaises(RuntimeError),
        ):
            project_rotonde("exterior", cache=self.cache)

    def test_track_transform_and_margin_changes_invalidate_mask_cache(self):
        for options in (
            replace(self.composition.options, braid_rotation=-12),
            replace(self.composition.options, track_margin=1.0),
        ):
            with (
                patch(
                    "stalingrad.rotonde_composition.braid_occluder",
                    side_effect=RuntimeError("mask requested"),
                ),
                self.assertRaisesRegex(RuntimeError, "mask requested"),
            ):
                compose_rotondes(options, cache=self.cache)

    def test_a4_plot_keeps_tracks_in_front_and_clearance_for_both_models(self):
        root = validate_plot_document(self.composition.document())
        self.assertEqual((root.attrib["width"], root.attrib["height"]), ("297mm", "210mm"))
        tracks = union_all([line for route in self.composition.tracks for line in route])
        clearance = self.composition.options.track_margin + self.composition.options.pen_width
        for lines in self.composition.models.values():
            self.assertGreaterEqual(union_all(lines).distance(tracks), clearance - 0.003)


class PlotValidationTests(unittest.TestCase):
    def test_fills_colour_effects_and_raster_objects_are_rejected(self):
        document = (
            '<svg xmlns="http://www.w3.org/2000/svg" fill="none" stroke="#000000">'
            '<path d="M 0,0 L 5,5"/></svg>'
        )
        validate_plot_document(document)
        for invalid in (
            document.replace('fill="none"', 'fill="white"'),
            document.replace("<path ", '<path stroke="red" '),
            document.replace("<path ", '<path style="opacity:.5" '),
            document.replace("<path ", '<path clip-path="url(#clip)" '),
            document.replace('<path d="M 0,0 L 5,5"/>', '<image href="image.png"/>'),
        ):
            with self.assertRaises(ValueError):
                validate_plot_document(invalid)
