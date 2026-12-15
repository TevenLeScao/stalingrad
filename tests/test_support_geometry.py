"""Support headers belong beneath the deck, with visibility on its underside."""

import unittest

from shapely.geometry import LineString

from stalingrad.geometry import Camera, Mesh, Vec3
from stalingrad.metro_meshes import RibbonMesh
from stalingrad.metro_rendering import SparseMetroRenderer, close_shaft_ends
from stalingrad.plotter import HiddenLineSolver
from stalingrad.ribbon_geometry import RibbonFrame
from stalingrad.support_geometry import add_support_pair


class StraightTrack:
    def frame(self, station):
        return RibbonFrame(Vec3(station, 0, 0), Vec3(1, 0, 0), Vec3(0, 0, -1), Vec3(0, 1, 0))

    def width_at(self, station):
        return 5.2


class SupportVisibilityTests(unittest.TestCase):
    def test_open_deck_end_of_a_shaft_is_closed_once(self):
        lines = [LineString(((0, 0), (0, 8))), LineString(((1, 0), (1, 8)))]
        closures = close_shaft_ends(lines, [(0.5, 0)])
        self.assertEqual([sorted(line.coords) for line in closures], [[(0, 8), (1, 8)]])
        self.assertEqual(close_shaft_ends(lines + [LineString(((-1, 8), (2, 8)))], [(0.5, 0)]), [])

    def test_crossbar_is_hidden_above_the_deck_and_visible_from_below(self):
        track = StraightTrack()
        support = RibbonMesh("METRO", 0, 1, 1.8, False)
        add_support_pair(support, track, 5, 1)
        vertices = set(support.header_records[0][1])
        header = [p for p in support.primitives if all(point in vertices for point in p.points)]
        self.assertEqual(sum(bool(p.fill) for p in header), 6)
        frame = track.frame(5)
        deck = Mesh("deck")
        deck.face(
            [
                frame.origin + frame.tangent * x + frame.across * y
                for x, y in ((-1, -2.7), (1, -2.7), (1, 2.7), (-1, 2.7))
            ],
            "#000000",
            stroke=None,
            two_sided=True,
        )
        renderer = SparseMetroRenderer(Mesh("ground"), [deck, support], pen_width=0.3)

        def visible_length(camera):
            solver = HiddenLineSolver(renderer._surfaces(deck.primitives + header, camera))
            return sum(
                LineString(part).length
                for _, points in renderer._strokes(header, camera)
                for a, b in zip(points, points[1:])
                for part in solver.segment(a, b)
            )

        self.assertEqual(visible_length(Camera(90, 0)), 0)
        self.assertGreater(visible_length(Camera(-90, 0)), 10)


if __name__ == "__main__":
    unittest.main()
