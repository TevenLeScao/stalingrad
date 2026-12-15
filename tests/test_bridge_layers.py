"""Whole upper assemblies occlude lower components even through lattice openings."""

import math
import unittest
from types import SimpleNamespace

from stalingrad.bridge_layers import WholeBridgeVisibility, audit_whole_bridge_layers
from stalingrad.geometry import Camera, Mesh, Vec3
from stalingrad.orbit_paths import OrbitCrossing
from stalingrad.ribbon_geometry import RibbonFrame


class Passage:
    width = 4
    length = 100
    metro_side = 1

    def __init__(self, axis, depth, center=0.5):
        self.axis = axis
        self.depth = depth
        self.center_u = center

    def parameter(self, s):
        return s / 100

    def station_at_parameter(self, u):
        return u * 100

    def width_at(self, s):
        return self.width

    def center(self, u):
        t = (u - self.center_u) * 100
        return Vec3(t, self.depth, 0) if self.axis == "x" else Vec3(0, self.depth, t)

    def frame(self, s):
        tangent = Vec3(1, 0, 0) if self.axis == "x" else Vec3(0, 0, 1)
        across = (
            Vec3(0, math.sin(math.pi / 3), math.cos(math.pi / 3))
            if self.axis == "x"
            else Vec3(1, 0, 0)
        )
        return RibbonFrame(self.center(s / 100), tangent, across, tangent.cross(across))


def mesh(index, points, parameters):
    m = Mesh("passage")
    m.railway_index = index
    m.has_trusses = True
    m.bay_count = 10
    m.deck_depth = 0.85
    m.truss_end_height = 0.9
    m.truss_rise = 0.75
    p = m.line(points)
    p.braid_parameters = parameters
    return m, p


class WholeBridgeLayerTests(unittest.TestCase):
    def reference(self, rear_height=-40):
        upper = Passage("x", 40)
        lower = Passage("z", -40)
        front, p = mesh(0, [Vec3(-5, 40, 2), Vec3(5, 40, 2)], (0.45, 0.55))
        rear, q = mesh(1, [Vec3(0, rear_height, -4), Vec3(0, rear_height, 4)], (0.46, 0.54))
        return (
            SimpleNamespace(
                railways=[upper, lower],
                tracks=[front, rear],
                crossings=[OrbitCrossing(0, 0.5, 1, 0.5)],
                options=SimpleNamespace(bay=10),
            ),
            p,
            q,
        )

    def test_upper_arch_profile_hides_lower_ink_in_a_lattice_opening(self):
        reference, front, rear = self.reference()
        camera = Camera(90, 0)
        visibility = WholeBridgeVisibility(reference, camera, gap=0.2)
        a, b = [camera.project(p) for p in rear.points]
        pieces = visibility.clip(rear, 0, a, b)
        self.assertEqual(len(pieces), 2)
        upper_range = visibility.layers[0].polygon.bounds
        self.assertTrue(all(abs(y) >= 1 for piece in pieces for _, y, _ in piece))
        # The upper top deck reaches z=1; its arch assembly extends further.
        self.assertGreater(upper_range[3] - upper_range[1], 3)
        c, d = [camera.project(p) for p in front.points]
        self.assertEqual(visibility.clip(front, 0, c, d), [(c, d)])

    def test_same_track_front_passage_is_not_mistaken_for_its_rear_passage(self):
        class SelfPassage(Passage):
            def center(self, u):
                return (
                    Passage("x", 40, 0.25).center(u)
                    if u < 0.5
                    else Passage("z", -40, 0.75).center(u)
                )

            def frame(self, s):
                return (
                    Passage("x", 40, 0.25).frame(s) if s < 50 else Passage("z", -40, 0.75).frame(s)
                )

        railway = SelfPassage("x", 40)
        m, front = mesh(0, [Vec3(-5, 40, 2), Vec3(5, 40, 2)], (0.2, 0.3))
        rear = m.line([Vec3(0, -40, -4), Vec3(0, -40, 4)])
        rear.braid_parameters = (0.71, 0.79)
        reference = SimpleNamespace(
            railways=[railway],
            tracks=[m],
            crossings=[OrbitCrossing(0, 0.25, 0, 0.75)],
            options=SimpleNamespace(bay=10),
        )
        camera = Camera(90, 0)
        visibility = WholeBridgeVisibility(reference, camera)
        a, b = [camera.project(p) for p in front.points]
        self.assertEqual(visibility.clip(front, 0, a, b), [(a, b)])
        a, b = [camera.project(p) for p in rear.points]
        self.assertEqual(len(visibility.clip(rear, 0, a, b)), 2)

    def test_whole_assembly_depth_is_checked_not_only_its_centerline(self):
        reference, _, _ = self.reference()
        self.assertTrue(audit_whole_bridge_layers(reference, Camera(90, 0))["checks_passed"])
        reference, _, _ = self.reference(rear_height=50)
        report = audit_whole_bridge_layers(reference, Camera(90, 0))
        self.assertFalse(report["checks_passed"])
        self.assertLess(report["minimum_clearance"], 0)

    def test_continuity_repairs_avoid_hidden_gaps_but_preserve_other_rails(self):
        from shapely.geometry import LineString, box

        from stalingrad.metro_rendering import join_nearby_paths

        lines = [LineString([(-2, 0), (-0.1, 0)]), LineString([(0.1, 0), (2, 0)])]
        self.assertEqual(len(join_nearby_paths(lines, gap=0.45)), 1)
        self.assertEqual(
            len(join_nearby_paths(lines, gap=0.45, forbidden=box(-0.11, -1, 0.11, 1))), 2
        )
        self.assertEqual(len(join_nearby_paths(lines, gap=0.45, forbidden=box(9, -1, 11, 1))), 1)
