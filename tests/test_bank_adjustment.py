"""Banking stays continuous when the nearer horizontal deck face changes."""

import math
import unittest

from stalingrad.braid_geometry import BankAdjusted
from stalingrad.geometry import Vec3
from stalingrad.ribbon_geometry import RibbonFrame


class RotatingDeck:
    def parameter(self, station):
        return 0.65

    def frame(self, station):
        angle = math.radians(station)
        tangent = Vec3(1, 0, 0)
        across = Vec3(0, math.sin(angle), math.cos(angle))
        return RibbonFrame(Vec3(station, 0, 0), tangent, across, tangent.cross(across))


class BankAdjustmentTests(unittest.TestCase):
    def test_vertical_deck_has_no_jump_in_either_edge_or_underside(self):
        adjusted = BankAdjusted(RotatingDeck())
        for vertical in (-90, 90, 270):
            before = adjusted.frame(vertical - 0.0001)
            after = adjusted.frame(vertical + 0.0001)
            for offset in (-2.75, 2.75):
                for depth in (0, -0.85):
                    delta = after.point(offset, depth) - before.point(offset, depth)
                    self.assertLess(math.sqrt(delta.dot(delta)), 0.0003)

    def test_bank_transition_is_smooth_and_retains_the_local_frame(self):
        source = RotatingDeck()
        adjusted = BankAdjusted(source)
        previous = None
        for i in range(401):
            station = 70 + i / 10
            original, frame = source.frame(station), adjusted.frame(station)
            self.assertEqual(frame.origin, original.origin)
            self.assertEqual(frame.tangent, original.tangent)
            self.assertAlmostEqual(frame.across.dot(frame.across), 1)
            self.assertAlmostEqual(frame.normal.dot(frame.normal), 1)
            self.assertAlmostEqual(frame.across.dot(frame.normal), 0)
            bank = math.acos(max(-1, min(1, frame.across.dot(original.across))))
            self.assertLessEqual(bank, math.radians(6) + 1e-8)
            if previous is not None:
                change = math.acos(max(-1, min(1, frame.across.dot(previous.across))))
                self.assertLess(change, math.radians(0.2))
            previous = frame

    def test_vertical_frame_is_preserved_and_other_banks_still_flatten(self):
        source = RotatingDeck()
        adjusted = BankAdjusted(source)
        for station in (-90, 90, 270):
            original, frame = source.frame(station), adjusted.frame(station)
            self.assertAlmostEqual(frame.across.dot(original.across), 1)
        original, frame = source.frame(30), adjusted.frame(30)
        self.assertAlmostEqual(math.degrees(math.acos(frame.across.dot(original.across))), 6)
        self.assertLess(abs(frame.across.y), abs(original.across.y))
