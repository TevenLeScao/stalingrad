"""Artistic depth spacing preserves projected geometry and the frozen source."""

import unittest
from types import SimpleNamespace

from test_canal import Circle

from stalingrad.canal_layers import DepthRailway, depth_point, spaced_reference
from stalingrad.geometry import Camera, Mesh, Vec3
from stalingrad.svg import View


class RaisedCircle(Circle):
    def center(self, u):
        return super().center(u) + Vec3(0, 5, 0)


class DepthSpacingTests(unittest.TestCase):
    def test_railway_points_and_material_frame_are_the_same_affine_transform(self):
        source = RaisedCircle()
        spaced = DepthRailway(source, 4)
        self.assertEqual(spaced.center(0).y, 20)
        frame = source.frame(5)
        self.assertEqual(spaced.frame(5).point(2, 3), depth_point(frame.point(2, 3), 4))
        self.assertEqual(spaced.length, source.length)

    def test_spacing_leaves_every_projected_point_unchanged_without_mutating_source(self):
        mesh = Mesh("01 / METRO ORBIT / visibility geometry")
        mesh.railway_index = 0
        face = mesh.face([Vec3(0, 2, 0), Vec3(3, 2, 0), Vec3(3, 4, 3)], "#ffffff")
        mesh.detail(face, [Vec3(0, 2, 0), Vec3(3, 2, 0)], None, stroke="#000000")
        source = SimpleNamespace(
            railways=[RaisedCircle(), RaisedCircle(), RaisedCircle()],
            tracks=[mesh],
            trains=[],
            view=View("TEST", Camera(90, 0)),
        )
        result = spaced_reference(source, 4)
        self.assertIsNot(result.tracks[0], mesh)
        self.assertIs(result.railways[2], source.railways[2])
        self.assertEqual(mesh.primitives[0].points[0].y, 2)
        self.assertEqual(result.tracks[0].primitives[0].points[0].y, 8)
        for old, new in zip(mesh.primitives[0].points, result.tracks[0].primitives[0].points):
            for a, b in zip(
                source.view.camera.project(old)[:2], source.view.camera.project(new)[:2]
            ):
                self.assertAlmostEqual(a, b)
        self.assertEqual(result.tracks[0].primitives[0].details[0].points[0].y, 8)
        self.assertTrue(result.depth_spacing_report["projected_metro_geometry_unchanged"])


if __name__ == "__main__":
    unittest.main()
