"""Geometry invariants and vector export checks, using only unittest."""

import math
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from stalingrad import (
    Camera,
    Canal,
    Mesh,
    MetroTrain,
    Pediment,
    Railway,
    Rotonde,
    SvgRenderer,
    TreeRow,
    Vec3,
    View,
)
from stalingrad.svg import visible


class GeometryTests(unittest.TestCase):
    def assertOutward(self, mesh, center):
        for face in mesh.primitives:
            if face.fill and face.normal:
                self.assertGreater(face.normal.dot(face.center - center), 0)

    def test_box_and_beam_normals_are_outward(self):
        m = Mesh("box")
        center = Vec3(1, 2, 3)
        m.box(center, Vec3(3, 4, 5), "#777777")
        self.assertOutward(m, center)
        for a, b in (
            (Vec3(0, 0, 0), Vec3(10, 0, 0)),
            (Vec3(1, 3, 2), Vec3(5, 9, 7)),
            (Vec3(0, 0, 0), Vec3(0, 0, 5)),
        ):
            m = Mesh("beam")
            m.beam(a, b, 0.3, 0.5, "#777777")
            self.assertOutward(m, (a + b) * 0.5)

    def test_pediment_normals_are_outward(self):
        center = Vec3(0, 0, 2.6 / 3)
        mesh = Pediment(Vec3(0, 0)).build()
        # The first four faces are the triangular prism, before cornice beams.
        prism = Mesh("prism")
        prism.primitives = mesh.primitives[:4]
        self.assertOutward(prism, center)

    def test_camera_rotation_and_underside(self):
        for az in (-160, -90, 0, 55, 90, 180, 360):
            for el in (-90, -15, 0, 25, 90):
                c = Camera(az, el)
                self.assertAlmostEqual(c.direction.dot(c.direction), 1)
                self.assertTrue(all(math.isfinite(n) for n in c.project(Vec3(4, 8, 12))))
                projected = c.project(c.target)
                self.assertEqual(projected, (0, 0, 0))
        m = Mesh("box")
        m.box(Vec3(0, 0, 5), Vec3(3, 3, 1), "#777777")
        bottom = m.primitives[0]
        self.assertTrue(visible(bottom, Camera(0, -15)))
        self.assertFalse(visible(bottom, Camera(0, 15)))

    def test_rail_offsets_follow_the_curve_normal(self):
        rail = Railway()
        for x in (-75, -20, 0, 38, 75):
            normal = rail.point(x, 3) - rail.point(x, 0)
            tangent = Vec3(math.cos(rail.tangent(x)), math.sin(rail.tangent(x)), 0)
            self.assertAlmostEqual(normal.dot(normal), 9)
            self.assertAlmostEqual(normal.dot(tangent), 0)
        owners = {p.owner for p in MetroTrain(rail).build().primitives}
        self.assertEqual(owners, {f"MetroCar-{i:02d}" for i in range(1, 6)})

    def test_tree_rows_are_deterministic_and_seeded(self):
        kwargs = dict(start=Vec3(-10, 0), end=Vec3(10, 0), count=3)
        a = TreeRow(**kwargs, seed=4).build()
        b = TreeRow(**kwargs, seed=4).build()
        c = TreeRow(**kwargs, seed=5).build()
        self.assertEqual(
            [(p.points, p.fill) for p in a.primitives], [(p.points, p.fill) for p in b.primitives]
        )
        self.assertNotEqual([p.points for p in a.primitives], [p.points for p in c.primitives])

    def test_rotonde_roof_has_an_open_oculus(self):
        mesh = Rotonde(position=Vec3(0, 0)).build()
        roof = [p for p in mesh.primitives if p.fill and min(q.z for q in p.points) > 21]
        self.assertTrue(roof)
        for face in roof:
            for point in face.points:
                self.assertGreaterEqual(math.hypot(point.x, point.y), 3.59)


class ExportTests(unittest.TestCase):
    def test_a4_sheet_is_vector_xml_with_four_unique_view_layers(self):
        canal = Canal(end=60)
        mesh = Mesh("test")
        mesh.box(Vec3(0, 0, 2), Vec3(2, 3, 4), "#eeeecc")
        renderer = SvgRenderer(
            canal.ground(), [mesh], reflections=[mesh], water=canal.water_outline
        )
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "proof.svg"
            renderer.sheet(path)
            root = ET.parse(path).getroot()
            self.assertEqual(root.attrib["width"], "297mm")
            self.assertEqual(root.attrib["height"], "210mm")
            ids = [e.attrib["id"] for e in root.iter() if "id" in e.attrib]
            self.assertEqual(len(ids), len(set(ids)))
            self.assertTrue(all(f"view-{i:02d}" in ids for i in range(1, 5)))
            self.assertEqual(len(list(root.iter("{http://www.w3.org/2000/svg}image"))), 0)
            self.assertTrue(any(i.endswith("-water") for i in ids))
            renderer.sheet(path, portrait=True)
            root = ET.parse(path).getroot()
            self.assertEqual(root.attrib["width"], "210mm")
            self.assertEqual(root.attrib["height"], "297mm")

    def test_negative_camera_component_export(self):
        mesh = Mesh("test")
        mesh.beam(Vec3(0, 0, 5), Vec3(10, 0, 5), 1, 1, "#aabbcc")
        renderer = SvgRenderer(Mesh("ground"), [mesh])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "underside.svg"
            renderer.single(path, View("UNDER", Camera(50, -20)))
            self.assertIsNotNone(ET.parse(path).getroot())


if __name__ == "__main__":
    unittest.main()
