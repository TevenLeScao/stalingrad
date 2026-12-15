"""Actual assembly outlines and transparent paired arch rows."""

import unittest
from types import SimpleNamespace

from shapely import union_all
from shapely.geometry import Point

from stalingrad.bridge_outline import assembly_cells
from stalingrad.geometry import Mesh, Primitive, Vec3
from stalingrad.metro_rendering import SparseMetroRenderer
from stalingrad.ribbon_geometry import RibbonFrame


class BridgeOutlineTests(unittest.TestCase):
    def reference(self):
        class Railway:
            length = 2

            def frame(self, station):
                return RibbonFrame(Vec3(station, 1, 0), Vec3(1, 0, 0), Vec3(0, 1, 0), Vec3(0, 0, 1))

            def station_at_parameter(self, parameter):
                return 2 * parameter

            def width_at(self, station):
                return 2

        camera = SimpleNamespace(project=lambda p: (p.x, p.y, p.z), direction=Vec3(0, 1, 0))
        mesh = Mesh("bridge")
        deck = mesh.face(
            (Vec3(0, 0, 0), Vec3(2, 0, 0), Vec3(2, 2, 0), Vec3(0, 2, 0)), "black", stroke=None
        )
        deck.deck_role = "top"
        deck.metro_stations = (0, 2, 2, 0)
        for y in (0, 2):
            mesh.owner = "bridge / girder outlines"
            edge = mesh.line((Vec3(0, y, 0), Vec3(2, y, 0)))
            edge.metro_stations = (0, 2)
        for side in (-1, 1):
            mesh.owner = "bridge / side arches"
            ss = (0, 0.5, 1, 1.5, 2)
            heights = (1, 2, 1, 2, 1)
            arch = mesh.line(tuple(Vec3(s, 1 + side * (h + 1), 0) for s, h in zip(ss, heights)))
            arch.metro_stations = ss
            arch.panel = (0, side, 1)
        return SimpleNamespace(railways=[Railway()], tracks=[mesh]), camera

    def test_mask_follows_arch_valleys_and_both_rows(self):
        reference, camera = self.reference()
        mask = union_all([p for p, d in assembly_cells(reference, camera, 0, 0, 2)])
        self.assertTrue(mask.contains(Point(0.5, -1.5)))
        self.assertTrue(mask.contains(Point(0.5, 3.5)))
        self.assertFalse(mask.contains(Point(1, -1.5)))
        self.assertFalse(mask.contains(Point(1, 3.5)))

    def test_scope_trims_the_actual_outline_at_carrier_stations(self):
        reference, camera = self.reference()
        mask = union_all([p for p, d in assembly_cells(reference, camera, 0, 0.6, 1.4)])
        self.assertAlmostEqual(mask.bounds[0], 0.6)
        self.assertAlmostEqual(mask.bounds[2], 1.4)

    def test_periodic_face_cannot_leak_into_distant_junction(self):
        reference, camera = self.reference()
        face = reference.tracks[0].primitives[0]
        face.points = (Vec3(1.98, 0, 0), Vec3(2, 0, 0), Vec3(2, 2, 0), Vec3(1.98, 2, 0))
        face.braid_parameters = (0.99, 0, 0, 0.99)
        reference.tracks[0].primitives = [face]
        self.assertEqual(assembly_cells(reference, camera, 0, 0.5, 1.5), [])

    def test_paired_arches_use_depth_instead_of_outward_face_culling(self):
        _, camera = self.reference()
        arch = Primitive(
            (Vec3(0, 0, 0), Vec3(1, 0, 0)), None, owner="bridge / side arches", two_sided=True
        )
        arch.side_facing = [Vec3(0, -1, 0)] * 2
        visibility = SimpleNamespace(
            reference=SimpleNamespace(paired_arches=True),
            stroke_owner=lambda p, i, a, b, owner: owner,
            clip=lambda p, i, a, b: [(a, b)],
            local_clip=lambda p, i, a, b, owner: [(a, b)],
        )
        renderer = SparseMetroRenderer(Mesh("ground"), [], bridge_visibility=visibility)
        self.assertEqual(len(renderer._strokes([arch], camera)), 1)
        visibility.reference.paired_arches = False
        self.assertEqual(renderer._strokes([arch], camera), [])
