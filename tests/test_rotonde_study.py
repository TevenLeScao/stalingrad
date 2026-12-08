"""Architectural invariants for the exact Rotonde study."""

import math
import unittest
import xml.etree.ElementTree as ET

from shapely import union_all
from shapely.affinity import scale
from shapely.geometry import LineString

from stalingrad.geometry import Camera, Mesh, Vec3
from stalingrad.plotter import HiddenLineSolver
from stalingrad.rotonde_geometry import (
    ARCADE_SPRING_Z,
    ROOF_Z,
    WINDOW_X,
    ExactRotondeRenderer,
    RotondeStudy,
    quarter_turn,
)
from stalingrad.svg import SVG_HEADER, View, parse_polyline_path


def point_key(p):
    return tuple(round(x, 8) for x in (p.x, p.y, p.z))


def geometry_keys(mesh, transform=lambda p: p):
    def key(p):
        pts = [point_key(transform(q)) for q in p.points]
        if p.fill:
            return ("face", tuple(sorted(set(pts))))
        # A closed curve's starting vertex is arbitrary; compare its segments.
        return (
            "line",
            tuple(sorted({tuple(sorted((a, b))) for a, b in zip(pts, pts[1:]) if a != b})),
        )

    keys = []
    for p in mesh.primitives:
        keys.append(key(p))
        for d in p.details:
            keys.append(key(d))
    return set(keys)


class RotondeGeometryTests(unittest.TestCase):
    def test_invalid_dimensions_and_bay_grids_are_rejected(self):
        for parameters in (
            {"radius": 0},
            {"radius": float("nan")},
            {"height": float("inf")},
            {"height": -1},
            {"bays": 7},
            {"bays": 10},
            {"bays": 12.5},
        ):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                RotondeStudy(**parameters)

    @classmethod
    def setUpClass(cls):
        cls.model = RotondeStudy()
        cls.exterior = cls.model.exterior()
        cls.section = cls.model.cutaway()

    def test_exterior_has_exact_fourfold_and_mirror_symmetry(self):
        keys = geometry_keys(self.exterior)
        self.assertTrue(keys == geometry_keys(self.exterior, lambda p: quarter_turn(p, 1)))
        self.assertTrue(keys == geometry_keys(self.exterior, lambda p: Vec3(-p.x, p.y, p.z)))
        self.assertTrue(keys == geometry_keys(self.exterior, lambda p: Vec3(p.x, -p.y, p.z)))

    def test_cutaway_has_exact_left_right_symmetry(self):
        self.assertTrue(
            geometry_keys(self.section)
            == geometry_keys(self.section, lambda p: Vec3(-p.x, p.y, p.z))
        )

    def test_ground_windows_bisect_column_bays(self):
        a = self.exterior.architecture
        self.assertEqual(len(a["ground_columns"]), 24)
        self.assertEqual(len(a["ground_windows"]), 20)
        for q in range(4):
            columns = sorted(
                (p for p in a["ground_columns"] if p["quarter"] == q), key=lambda p: p["bay"]
            )
            windows = sorted(
                (p for p in a["ground_windows"] if p["quarter"] == q), key=lambda p: p["bay"]
            )
            for i, w in enumerate(windows):
                center = quarter_turn(w["center"], -q)
                left = quarter_turn(columns[i]["position"], -q)
                right = quarter_turn(columns[i + 1]["position"], -q)
                self.assertAlmostEqual(center.x, (left.x + right.x) / 2, places=10)
                self.assertEqual(center.x, WINDOW_X[i])
                self.assertEqual(w["bottom"], 1.15)
                self.assertEqual(w["top"], 5.85)
                self.assertLess(w["width"], right.x - left.x)

    def test_arches_are_semicircles_and_land_on_capitals(self):
        a = self.exterior.architecture
        for i, arch in enumerate(a["arches"]):
            theta = arch["angle"]
            tangent = Vec3(-math.sin(theta), math.cos(theta), 0)
            radius = abs(arch["points"][0].dot(tangent))
            for p in arch["points"]:
                self.assertAlmostEqual(p.x * p.x + p.y * p.y, self.model.radius**2, places=9)
                u = p.dot(tangent)
                v = p.z - arch["spring"]
                self.assertAlmostEqual(u * u + v * v, radius * radius, places=9)
            for point, column, sign in (
                (arch["points"][0], a["arcade_columns"][(i - 1) % self.model.bays], 1),
                (arch["points"][-1], a["arcade_columns"][i], -1),
            ):
                self.assertAlmostEqual(point.z, column["top"], places=10)
                self.assertAlmostEqual(point.z, ARCADE_SPRING_Z, places=10)
                t = Vec3(-math.sin(column["angle"]), math.cos(column["angle"]), 0)
                self.assertAlmostEqual(
                    (point - column["position"]).dot(t), sign * arch["cap_width"] / 2, places=9
                )

    def test_attic_and_inner_windows_share_arch_axes(self):
        windows = self.exterior.architecture["curved_windows"]
        for storey in ("arcade", "attic"):
            row = sorted((w for w in windows if w["storey"] == storey), key=lambda w: w["bay"])
            self.assertEqual(len(row), self.model.bays)
            for w, arch in zip(row, self.exterior.architecture["arches"]):
                self.assertAlmostEqual(w["angle"], arch["angle"], places=12)
            self.assertEqual(len({w["bottom"] for w in row}), 1)
            self.assertEqual(len({w["top"] for w in row}), 1)

    def test_column_backing_reaches_the_inner_wall(self):
        backs = [p for p in self.exterior.primitives if getattr(p, "arcade_backing", False)]
        self.assertTrue(backs)
        for face in backs:
            for p in face.points:
                self.assertAlmostEqual(math.hypot(p.x, p.y), self.model.radius - 1.25, places=9)

    def test_rear_backing_hides_far_caps_and_keeps_near_caps(self):
        camera = Camera(90, 23)
        open_renderer = ExactRotondeRenderer(
            Mesh("ground"), [self.exterior], close_arcade_back=False
        )
        closed_renderer = ExactRotondeRenderer(Mesh("ground"), [self.exterior])
        open_solver = HiddenLineSolver(open_renderer._surfaces(self.exterior.primitives, camera))
        closed_solver = HiddenLineSolver(
            closed_renderer._surfaces(self.exterior.primitives, camera)
        )
        for degrees, rear in ((189, True), (171, False)):
            a = math.radians(degrees)
            r = self.model.radius + 0.1 + 0.27 * 2.9 / 2
            p = Vec3(r * math.cos(a), r * math.sin(a), ARCADE_SPRING_Z)
            t = Vec3(-math.sin(a), math.cos(a), 0)
            segment = [camera.project(p - t * 0.1), camera.project(p + t * 0.1)]
            self.assertTrue(open_solver.segment(*segment))
            if rear:
                self.assertFalse(closed_solver.segment(*segment))
            else:
                self.assertTrue(closed_solver.segment(*segment))

    def test_roof_cornice_is_one_plane_and_faces_are_planar(self):
        podium = [
            p
            for p in self.exterior.primitives
            if p.fill
            and p.normal.z > 0.999
            and all(abs(q.z - ROOF_Z) < 1e-10 for q in p.points)
            and not getattr(p, "suppress_plot_edges", False)
        ]
        self.assertEqual(len(podium), 1)
        for mesh in (self.exterior, self.section):
            for face in mesh.primitives:
                if face.fill:
                    self.assertLess(
                        max(abs((q - face.points[0]).dot(face.normal)) for q in face.points), 1e-8
                    )

    def test_frontal_and_three_quarter_visible_lines_are_symmetric(self):
        renderer = ExactRotondeRenderer(
            Mesh("ground"), [self.exterior], pen_width=0.3, crease_angle=36
        )
        ns = "{http://www.w3.org/2000/svg}"
        for camera in (Camera(90, 8), Camera(45, 23)):
            raw = renderer._view(View("SYMMETRY CHECK", camera), (5, 5, 140, 125), "check")
            root = ET.fromstring(f"<svg {SVG_HEADER}>{raw}</svg>")
            lines = [
                LineString(parse_polyline_path(p.attrib["d"]))
                for g in root.iter(ns + "g")
                if "data-structure" in g.attrib
                for p in g.findall(ns + "path")
            ]
            ink = union_all(lines)
            self.assertLess(ink.hausdorff_distance(scale(ink, -1, 1, origin=(75, 0))), 0.025)


if __name__ == "__main__":
    unittest.main()
