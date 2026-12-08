import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from shapely.geometry import Polygon

from stalingrad import Camera, Canal, Mesh, PlotterRenderer, Vec3, View
from stalingrad.plotter import HiddenLineSolver, Surface
from stalingrad.stroke_font import stroke_text


class HiddenLineTests(unittest.TestCase):
    def test_line_behind_a_square_is_split(self):
        solver = HiddenLineSolver(
            [Surface(Polygon([(-1, -1), (1, -1), (1, 1), (-1, 1)]), (0, 0, 1))], epsilon=0
        )
        self.assertEqual(
            solver.segment((-2, 0, 0), (2, 0, 0)), [[(-2, 0), (-1, 0)], [(1, 0), (2, 0)]]
        )

    def test_line_in_front_is_kept(self):
        solver = HiddenLineSolver(
            [Surface(Polygon([(-1, -1), (1, -1), (1, 1), (-1, 1)]), (0, 0, 1))]
        )
        self.assertEqual(solver.segment((-2, 0, 2), (2, 0, 2)), [[(-2, 0), (2, 0)]])

    def test_crossing_depth_is_resolved_within_the_face(self):
        solver = HiddenLineSolver(
            [Surface(Polygon([(-1, -1), (1, -1), (1, 1), (-1, 1)]), (0.5, 0, 0))], epsilon=0
        )
        self.assertEqual(
            solver.segment((-2, 0, 0), (2, 0, 0)), [[(-2, 0), (0, 0)], [(1, 0), (2, 0)]]
        )

    def test_coplanar_lines_survive(self):
        solver = HiddenLineSolver(
            [Surface(Polygon([(-1, -1), (1, -1), (1, 1), (-1, 1)]), (0, 0, 1))]
        )
        self.assertEqual(solver.segment((-2, 0, 1), (2, 0, 1)), [[(-2, 0), (2, 0)]])

    def test_export_contains_only_unfilled_black_paths(self):
        mesh = Mesh("cube")
        mesh.box(Vec3(0, 0, 2), Vec3(3, 3, 4), "#ff0000")
        renderer = PlotterRenderer(Mesh("ground"), [mesh])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "plot.svg"
            renderer.single(path, View("METRO", Camera(40, 25)))
            root = ET.parse(path).getroot()
            self.assertEqual(root.attrib["fill"], "none")
            self.assertEqual(root.attrib["stroke"], "#000000")
            allowed = {"svg", "title", "desc", "g", "path"}
            for node in root.iter():
                self.assertIn(node.tag.split("}")[-1], allowed)
                self.assertIn(node.attrib.get("fill", "none"), ("none",))
                self.assertNotIn("opacity", node.attrib)
                self.assertNotIn("clip-path", node.attrib)
                self.assertNotIn("stroke-dasharray", node.attrib)
            self.assertGreater(len(list(root.iter("{http://www.w3.org/2000/svg}path"))), 5)

    def test_labels_are_actual_strokes(self):
        paths = stroke_text("STALINGRAD / MÉTRO 2", 10, 10, 3)
        self.assertGreater(len(paths), 20)
        self.assertTrue(all(len(p) >= 2 for p in paths))

    def test_small_beam_becomes_one_visible_centerline(self):
        mesh = Mesh("steel")
        mesh.beam(Vec3(0, 0, 3), Vec3(12, 0, 3), 0.1, 0.1, "#aabbcc")
        renderer = PlotterRenderer(Mesh("ground"), [mesh])
        camera = Camera(55, 25)
        strokes = renderer._strokes(mesh.primitives, camera, scale=0.5)
        self.assertEqual(len(strokes), 1)
        solver = HiddenLineSolver(renderer._surfaces(mesh.primitives, camera))
        self.assertTrue(solver.segment(*strokes[0][1]))

    def test_site_base_has_a_hole_for_water(self):
        canal = Canal(end=60)
        ground = Mesh("site")
        p = ground.face(
            [Vec3(-30, 0, -0.08), Vec3(30, 0, -0.08), Vec3(30, 80, -0.08), Vec3(-30, 80, -0.08)],
            "#aabbcc",
        )
        p.owner = "SiteBase"
        renderer = PlotterRenderer(ground, [], water=canal.water_outline)
        surfaces = renderer._surfaces(ground.primitives, Camera(90, 30))
        self.assertEqual(len(surfaces[0].polygon.interiors), 1)
        self.assertEqual(renderer._strokes(ground.primitives, Camera(90, 30)), [])


if __name__ == "__main__":
    unittest.main()
