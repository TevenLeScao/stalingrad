"""Closed banks, tight-turn safety, water containment and export-loss regressions."""

import math
import tempfile
import unittest
from pathlib import Path

from stalingrad.canal_checks import CanalViolation, audit_canal, audit_visible_banks
from stalingrad.canal_details import CanalFeature, Chart, RotondeHeadPools
from stalingrad.canal_geometry import CanalPath, CanalRibbon, CanalStyle
from stalingrad.geometry import Camera, Mesh, Vec3
from stalingrad.metro_rendering import SparseMetroRenderer
from stalingrad.projection import Page
from stalingrad.ribbon_geometry import RibbonFrame
from stalingrad.svg import View


class Circle:
    def __init__(self, radius=20):
        self.radius = radius
        self.length = math.tau * radius

    def parameter(self, s):
        return (s / self.length) % 1

    def center(self, u):
        a = math.tau * u
        return Vec3(self.radius * math.cos(a), 0, self.radius * math.sin(a))

    def frame(self, s):
        a = s / self.radius
        tangent = Vec3(-math.sin(a), 0, math.cos(a))
        across = Vec3(math.cos(a), 0, math.sin(a))
        return RibbonFrame(self.center(s / self.length), tangent, across, tangent.cross(across))


class CanalTests(unittest.TestCase):
    def test_coincident_flat_bank_edges_count_as_visible_ink(self):
        path = CanalPath(Circle(), CanalStyle(banking_degrees=0, banking_variation=0), samples=512)
        mesh = CanalRibbon(path).build()
        view = View("FLAT BANKS", Camera(90, 0))
        renderer = SparseMetroRenderer(Mesh("ground"), [mesh], pen_width=0.3, min_fragment=0.55)
        with tempfile.TemporaryDirectory() as directory:
            svg = Path(directory) / "flat.svg"
            renderer.single(svg, view, width=297, height=210)
            self.assertTrue(audit_visible_banks(svg, renderer, view, Page(), mesh)["checks_passed"])

    def make(self, radius=20):
        path = CanalPath(Circle(radius), CanalStyle(step=1.5), samples=512)
        return CanalRibbon(path).build()

    def test_six_continuous_boundaries_close(self):
        mesh = self.make()
        report = audit_canal(mesh, Camera(90, 0))
        self.assertEqual(report["closed_bank_curves"], 6)
        self.assertLess(report["max_seam_error"], 1e-7)
        for boundary in mesh.boundaries.values():
            self.assertLess(
                math.dist(
                    tuple(vars(boundary.points[0]).values()),
                    tuple(vars(boundary.points[-1]).values()),
                ),
                1e-7,
            )

    def test_open_bank_is_rejected(self):
        mesh = self.make()
        boundary = mesh.boundaries["left water bank"]
        boundary.points = boundary.points[:-1]
        with self.assertRaisesRegex(CanalViolation, "open at the seam"):
            audit_canal(mesh, Camera(90, 0))

    def test_tight_turns_narrow_instead_of_folding(self):
        broad, tight = self.make(30), self.make(3)
        self.assertLess(tight.path.width_at(0), broad.path.width_at(0))
        report = audit_canal(tight, Camera(90, 0))
        self.assertLess(report["maximum_inner_bend_fraction"], 0.72)

    def test_forced_wide_inner_bank_is_rejected(self):
        mesh = self.make(3)
        mesh.path._half_width[:] = 8
        with self.assertRaisesRegex(CanalViolation, "fold around"):
            audit_canal(mesh, Camera(90, 0))

    def test_swimmer_cannot_be_placed_on_land(self):
        mesh = self.make()
        mesh.features.append(CanalFeature("swimmer", 0, ((0, 20),)))
        with self.assertRaisesRegex(CanalViolation, "swimmer leaves the water"):
            audit_canal(mesh, Camera(90, 0))

    def test_banking_rule_rejects_an_edge_on_water_face(self):
        with self.assertRaisesRegex(ValueError, "edge-on"):
            CanalStyle(banking_degrees=70)

    def test_rotonde_head_has_two_mirrored_side_basins(self):
        mesh = self.make(30)
        RotondeHeadPools().build(mesh, Chart(mesh.path, 0, rigid=True))
        self.assertEqual(audit_canal(mesh, Camera(90, 0))["Rotonde_side_basins"], 2)
        mesh.head_basins.pop()
        with self.assertRaisesRegex(CanalViolation, "both side basins"):
            audit_canal(mesh, Camera(90, 0))

    def test_exported_banks_cover_the_actual_visible_geometry(self):
        mesh = self.make()
        renderer = SparseMetroRenderer(Mesh("ground"), [mesh], pen_width=0.3)
        view = View("CANAL TEST", Camera(90, 0))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "canal.svg"
            renderer.single(path, view)
            report = audit_visible_banks(path, renderer, view, Page(), mesh)
            self.assertTrue(report["checks_passed"])
            # Losing a visible quay loop is caught, rather than accepted as closure.
            import xml.etree.ElementTree as ET

            root = ET.parse(path).getroot()
            for group in root.iter():
                if group.attrib.get("data-structure", "").endswith("left quay lip"):
                    group.clear()
            ET.ElementTree(root).write(path)
            with self.assertRaisesRegex(CanalViolation, "Export omitted"):
                audit_visible_banks(path, renderer, view, Page(), mesh)


if __name__ == "__main__":
    unittest.main()
