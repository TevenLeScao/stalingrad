"""The constant printed clearance applies to curves, trains and foregrounds."""

import math
import unittest

from shapely import union_all
from shapely.geometry import LineString, Point, box

from stalingrad.composition_occlusion import background_parts, braid_occluder, foreground_occluder


class CompositionMarginTests(unittest.TestCase):
    def test_buffer_before_union_preserves_crossings_and_end_caps(self):
        lines = [
            LineString([(-12, 0), (12, 0)]),
            LineString([(0, -10), (0, 10)]),
            LineString([(2, 0), (2, 0.2), (8, 0.2)]),
        ]
        reference = union_all(lines).buffer(0.3, quad_segs=32).buffer(0.8, quad_segs=32)
        actual = braid_occluder(lines)
        self.assertLess(actual.symmetric_difference(reference).area, 1e-8)

    def test_background_offset_matches_actual_outer_curves(self):
        rectangle = LineString([(0, -2), (20, -2), (20, 2), (0, 2), (0, -2)])
        region = braid_occluder([rectangle], margin=0.8, pen_width=0.3)
        self.assertTrue(region.contains(Point(10, 0)))
        for p in (Point(10, -3.1), Point(10, 3.1), Point(-1.1, 0)):
            self.assertLess(p.distance(region.boundary), 0.003)
            self.assertAlmostEqual(p.distance(rectangle), 1.1, places=6)

    def test_train_roof_has_the_same_margin_as_the_deck(self):
        deck = LineString([(0, -2), (20, -2), (20, 2), (0, 2), (0, -2)])
        train = LineString([(6, -5), (14, -5), (14, -2), (6, -2), (6, -5)])
        region = braid_occluder([deck, train])
        self.assertLess(Point(10, -6.1).distance(region.boundary), 0.003)
        self.assertLess(Point(10, 3.1).distance(region.boundary), 0.003)

    def test_foreground_uses_the_same_printed_clearance(self):
        face = box(0, 0, 10, 10)
        outline = LineString(face.exterior.coords)
        region = foreground_occluder(face, [outline])
        self.assertLess(Point(5, -1.1).distance(region.boundary), 0.003)

    def test_hidden_rear_geometry_does_not_change_the_visible_margin(self):
        outline = LineString(box(0, 0, 10, 10).exterior.coords)
        region = foreground_occluder(box(-1, -1, 11, 11), [outline])
        self.assertLess(Point(5, -1.1).distance(region.boundary), 0.003)

    def test_long_wall_profile_does_not_reappear_under_a_track(self):
        track = braid_occluder([LineString(box(0, -2, 20, 2).exterior.coords)])
        pieces = background_parts(LineString([(10, -12), (10, 12)]), track)
        self.assertEqual(len(pieces), 1)
        self.assertAlmostEqual(pieces[0].bounds[3], -3.1, places=3)

    def test_hidden_wall_top_does_not_leave_a_floating_lower_fragment(self):
        pieces = background_parts(LineString([(10, 0), (10, 12)]), box(0, -2, 20, 5))
        self.assertEqual(pieces, [])

    def test_weave_loops_remain_open_but_track_band_is_opaque(self):
        outer = LineString(Point(0, 0).buffer(12, quad_segs=64).exterior.coords)
        inner = LineString(Point(0, 0).buffer(8, quad_segs=64).exterior.coords)
        ties = [
            LineString([(8 * math.cos(a), 8 * math.sin(a)), (12 * math.cos(a), 12 * math.sin(a))])
            for a in (0, math.pi / 2, math.pi, 3 * math.pi / 2)
        ]
        mask = braid_occluder([outer, inner, *ties], preserve_loop_interiors=True)
        self.assertFalse(mask.contains(Point(0, 0)))
        self.assertTrue(mask.contains(Point(10 / math.sqrt(2), 10 / math.sqrt(2))))

    def test_lower_fragment_can_be_restored_with_same_margin(self):
        track = braid_occluder([LineString(box(0, -2, 20, 2).exterior.coords)])
        pieces = background_parts(LineString([(10, -12), (10, 12)]), track, keep_lower=True)
        self.assertEqual(len(pieces), 2)
        self.assertAlmostEqual(pieces[0].bounds[3], -3.1, places=3)
        self.assertAlmostEqual(pieces[1].bounds[1], 3.1, places=3)
