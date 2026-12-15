"""Deck thickness and exact carriers keep rear arches behind the foreground bridge."""

import math
import unittest
from types import SimpleNamespace

from stalingrad.braid_geometry import mesh_parameters
from stalingrad.geometry import Camera, Mesh, Vec3
from stalingrad.metro_rendering import SparseMetroRenderer
from stalingrad.metro_ribbon import SparseMetroRibbon
from stalingrad.plotter import HiddenLineSolver
from stalingrad.ribbon_geometry import RibbonFrame


class StraightRailway:
    width = 5.2
    length = 100

    def center(self, u):
        return Vec3(u * 100, 0, 0)

    def parameter(self, s):
        return s / 100

    def width_at(self, s):
        return self.width

    def frame(self, s):
        angle = math.radians(60)
        tangent = Vec3(1, 0, 0)
        across = Vec3(0, math.sin(angle), math.cos(angle))
        return RibbonFrame(Vec3(s, 0, 0), tangent, across, tangent.cross(across))


class MetroOcclusionTests(unittest.TestCase):
    def test_rear_arch_is_hidden_by_the_underside_beyond_the_top_deck_footprint(self):
        railway = StraightRailway()
        builder = SparseMetroRibbon(railway, supports=0, underside_depth=0.85)
        frames = [railway.frame(0), railway.frame(10)]
        surfaces, _, _ = builder._deck_meshes([0, 10], frames, [5.2, 5.2], True)
        renderer = SparseMetroRenderer(Mesh("ground"), [surfaces])
        camera = Camera(90, 0)
        top = [p for p in surfaces.primitives if p.deck_role == "top"]
        rear = (camera.project(Vec3(-1, -10, -1.7)), camera.project(Vec3(11, -10, -1.7)))
        top_solver = HiddenLineSolver(renderer._surfaces(top, camera))
        full_solver = HiddenLineSolver(renderer._surfaces(surfaces.primitives, camera))
        self.assertEqual(len(top_solver.segment(*rear)), 1)
        visible = full_solver.segment(*rear)
        self.assertEqual(len(visible), 2)
        self.assertAlmostEqual(visible[0][-1][0], 0)
        self.assertAlmostEqual(visible[1][0][0], 10)

    def test_foreground_underside_outline_survives_its_own_floor(self):
        railway = StraightRailway()
        builder = SparseMetroRibbon(railway, supports=0)
        frames = [railway.frame(0), railway.frame(10)]
        surfaces, _, _ = builder._deck_meshes([0, 10], frames, [5.2, 5.2], True)
        renderer = SparseMetroRenderer(Mesh("ground"), [surfaces])
        camera = Camera(90, 0)
        solver = HiddenLineSolver(renderer._surfaces(surfaces.primitives, camera))
        a, b = [camera.project(f.point(-2.6, -0.85)) for f in frames]
        self.assertEqual(solver.segment(a, b), [[(a[0], a[1]), (b[0], b[1])]])

    def test_carrier_metadata_is_used_even_when_geometry_is_nearer_another_station(self):
        railway = StraightRailway()
        mesh = Mesh("arch")
        mesh.railway_index = 0
        arch = mesh.line([Vec3(80, 0, 0), Vec3(81, 0, 0)])
        arch.metro_stations = (20.012345, 20.112345)
        reference = SimpleNamespace(railways=[railway], tracks=[mesh], depth_scale=1)
        parameters = mesh_parameters(reference, samples=32)[0][0]
        self.assertAlmostEqual(parameters[0], 0.20012345, places=12)
        self.assertAlmostEqual(parameters[1], 0.20112345, places=12)

    def test_every_slab_face_keeps_carriers_and_does_not_export_an_ink_outline(self):
        railway = StraightRailway()
        builder = SparseMetroRibbon(railway, supports=0)
        surfaces, _, _ = builder._deck_meshes(
            [0, 10], [railway.frame(0), railway.frame(10)], [5.2, 5.2], True
        )
        self.assertEqual({p.deck_role for p in surfaces.primitives}, {"top", "underside", "fascia"})
        self.assertTrue(
            all(
                len(p.metro_stations) == len(p.points) and p.stroke is None
                for p in surfaces.primitives
            )
        )


class CompleteShellAuditTests(unittest.TestCase):
    def reference(self, front_depth):
        from stalingrad.orbit_paths import OrbitCrossing

        class Railway:
            length = 100
            metro_side = 1

            def center(self, u):
                return Vec3(0, 60 if u == 0.2 else -20, 0)

            def parameter(self, station):
                return station

            def station_at_parameter(self, u):
                return u

            def frame(self, u):
                return RibbonFrame(
                    self.center(u), Vec3(1, 0, 0), Vec3(0, 0, 1), Vec3(0, -1 if u == 0.2 else 1, 0)
                )

        mesh = Mesh("A")
        mesh.railway_index = 0
        for depth, role in ((front_depth, "top"), (30, "underside")):
            face = mesh.face(
                [Vec3(-2, depth, -1), Vec3(2, depth, -1), Vec3(2, depth, 1), Vec3(-2, depth, 1)],
                "#000",
                stroke=None,
                two_sided=True,
            )
            face.deck_role = role
            face.braid_parameters = (0.2,) * 4
        arch = mesh.line([Vec3(-3, 40, 0), Vec3(3, 40, 0)])
        arch.owner = "01 / METRO ORBIT / side arches"
        arch.braid_parameters = (0.7, 0.7)
        return SimpleNamespace(
            railways=[Railway()],
            tracks=[mesh],
            crossings=[OrbitCrossing(0, 0.2, 0, 0.7)],
            view=SimpleNamespace(camera=Camera(90, 0)),
        )

    def test_a_back_facet_does_not_fail_when_the_front_facet_hides_the_arch(self):
        from stalingrad.metro_occlusion import audit_central_a_shell

        report = audit_central_a_shell(self.reference(50))
        self.assertTrue(report["checks_passed"])
        self.assertAlmostEqual(report["minimum_rear_structure_clearance"], 10)

    def test_centerline_order_cannot_pass_an_arch_that_protrudes_in_front_of_the_deck(self):
        from stalingrad.metro_occlusion import audit_central_a_shell

        report = audit_central_a_shell(self.reference(35))
        self.assertFalse(report["checks_passed"])
        self.assertLess(report["minimum_rear_structure_clearance"], 0)

    def test_full_shell_repair_moves_the_rear_carrier_instead_of_deleting_its_arch(self):
        import numpy as np

        from stalingrad.braid_geometry import resolve_central_a_shell

        reference = self.reference(35)
        reference.railways[0].snapshot_u = 0.05
        reference.reports = {"invariant_report": {"checks_passed": True}}
        reference.trains = []
        parameters = [[np.array(p.braid_parameters) for p in reference.tracks[0].primitives]]
        original_front = reference.tracks[0].primitives[0].points
        original_arch = reference.tracks[0].primitives[-1].points
        changed, report = resolve_central_a_shell(reference, [np.zeros(2048)], parameters)
        self.assertTrue(report["checks_passed"])
        self.assertTrue(report["carrier_corrections"])
        self.assertEqual(changed.tracks[0].primitives[0].points, original_front)
        arch = changed.tracks[0].primitives[-1]
        self.assertEqual(len(arch.points), len(original_arch))
        self.assertTrue(
            all(q.y < p.y and q.x == p.x and q.z == p.z for p, q in zip(original_arch, arch.points))
        )
