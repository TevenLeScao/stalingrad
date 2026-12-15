"""Deck details share its triangles through bends and rolls."""

import unittest

from shapely.geometry import Point, Polygon

from stalingrad.geometry import Camera, Mesh, Vec3
from stalingrad.metro_rendering import SparseMetroRenderer
from stalingrad.metro_ribbon import SparseMetroRibbon
from stalingrad.plotter import plane_from_points
from stalingrad.ribbon_geometry import RibbonFrame


class MetroSurfaceDetailTests(unittest.TestCase):
    def test_rear_row_is_hidden_and_reverses_when_the_camera_reverses(self):
        mesh = Mesh("01 / METRO ORBIT / side arches")
        front = mesh.line([Vec3(-1, 0, 0), Vec3(1, 0, 0)])
        rear = mesh.line([Vec3(-1, 0, 1), Vec3(1, 0, 1)])
        front.side_facing = [Vec3(0, 1, 0)] * 2
        rear.side_facing = [Vec3(0, -1, 0)] * 2
        front.two_sided = rear.two_sided = True
        renderer = SparseMetroRenderer(Mesh("ground"), [mesh])
        for camera, visible, hidden in (
            (Camera(90, 0), front, rear),
            (Camera(-90, 0), rear, front),
        ):
            self.assertEqual(len(renderer._strokes([visible], camera)), 1)
            self.assertEqual(renderer._strokes([hidden], camera), [])

    def test_turning_row_is_clipped_at_its_actual_facing_transition(self):
        mesh = Mesh("01 / METRO ORBIT / truss bracing")
        row = mesh.line([Vec3(-1, 0, 0), Vec3(1, 0, 0)])
        row.side_facing = [Vec3(0, 1, 0), Vec3(0, -1, 0)]
        renderer = SparseMetroRenderer(Mesh("ground"), [mesh])
        strokes = renderer._strokes([row], Camera(90, 0, Vec3(0, 0, 0)))
        self.assertEqual(len(strokes), 1)
        self.assertAlmostEqual(strokes[0][1][0][0], -1)
        self.assertAlmostEqual(strokes[0][1][-1][0], 0, places=7)

    def test_edge_on_lattice_remains_a_silhouette(self):
        mesh = Mesh("01 / METRO ORBIT / side arches")
        row = mesh.line([Vec3(-1, 0, 0), Vec3(1, 0, 0)])
        row.side_facing = [Vec3(0, 0, 1)] * 2
        renderer = SparseMetroRenderer(Mesh("ground"), [mesh])
        self.assertEqual(len(renderer._strokes([row], Camera(90, 0))), 1)

    def test_running_rails_are_edges_of_the_twisted_top_surface(self):
        frames = [
            RibbonFrame(Vec3(0, 0, 0), Vec3(1, 0, 0), Vec3(0, 1, 0), Vec3(0, 0, 1)),
            RibbonFrame(Vec3(1, 0, 0), Vec3(1, 0, 0), Vec3(0, 1, 1), Vec3(0, -1, 1)),
        ]
        surfaces, _, rails = SparseMetroRibbon(None)._deck_meshes([0, 1], frames, [2, 2], False)
        for rail in rails.primitives:
            self.assertTrue(
                any(all(p in face.points for p in rail.points) for face in surfaces.primitives)
            )

    def test_continuous_slab_has_no_opaque_internal_end_caps(self):
        frames = [
            RibbonFrame(Vec3(i, 0, 0), Vec3(1, 0, 0), Vec3(0, 1, 0), Vec3(0, 0, 1))
            for i in range(3)
        ]
        surfaces, _, _ = SparseMetroRibbon(None)._deck_meshes([0, 1, 2], frames, [2, 2, 2], True)
        fascia = [p for p in surfaces.primitives if p.deck_role == "fascia"]
        self.assertEqual(len(fascia), 8)
        self.assertTrue(all(max(p.metro_stations) > min(p.metro_stations) for p in fascia))

    def test_rail_and_diagonal_segments_stay_on_twisted_deck_triangles(self):
        # The fourth corner is out of plane: a straight analytic chord would
        # cross the deck and be incorrectly hidden during pen export.
        frames = [
            RibbonFrame(Vec3(0, 0, 0), Vec3(1, 0, 0), Vec3(0, 1, 0), Vec3(0, 0, 1)),
            RibbonFrame(Vec3(1, 0, 0), Vec3(1, 0, 0), Vec3(0, 1, 1), Vec3(0, -1, 1)),
        ]
        ribbon = SparseMetroRibbon(None)
        left, right = [tuple(f.point(side, 0) for side in (-1, 1)) for f in frames]
        p, v = left
        q, tip = right
        triangles = [(p, q, tip), (p, tip, v)]
        for lateral in (lambda s: 0.35, lambda s: 1 - s):
            points, stations = ribbon._surface_curve([0, 1], frames, [2, 2], [0, 1], lateral)
            self.assertEqual(len(points), 3)
            self.assertEqual(stations[0], 0)
            self.assertEqual(stations[-1], 1)
            for a, b in zip(points, points[1:]):
                # Use x/y as the page and z as depth for this test surface.
                midpoint = (a + b) * 0.5
                matches = []
                for triangle in triangles:
                    polygon = Polygon([(p.x, p.y) for p in triangle])
                    plane = plane_from_points([(p.x, p.y, p.z) for p in triangle])
                    if polygon.buffer(1e-9).covers(Point(midpoint.x, midpoint.y)):
                        matches.append(plane)
                self.assertTrue(matches)
                self.assertTrue(
                    any(
                        all(abs(p.z - (aa * p.x + bb * p.y + cc)) < 1e-9 for p in (a, b))
                        for aa, bb, cc in matches
                    )
                )


if __name__ == "__main__":
    unittest.main()
