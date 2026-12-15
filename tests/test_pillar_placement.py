"""Visible-face and cyclic-placement regressions for the sparse drawing."""

import math
import unittest
from types import SimpleNamespace

from shapely.geometry import LineString

from stalingrad import Camera, Mesh, Vec3
from stalingrad.central_refinement import exclusion_region, omit_central_supports
from stalingrad.metro_rendering import SparseMetroRenderer
from stalingrad.metro_ribbon import SparseMetroRibbon
from stalingrad.metro_train import OrbitMetroTrain
from stalingrad.orbit_paths import load_orbits
from stalingrad.pillar_placement import PillarPlacement, SupportCandidate
from stalingrad.plotter import HiddenLineSolver
from stalingrad.ribbon_geometry import RibbonFrame


class StraightRailway:
    length = 30.0
    width = 5.2
    shape = "orbit"

    def frame(self, station):
        return RibbonFrame(Vec3(station, 0, 0), Vec3(1, 0, 0), Vec3(0, 0, -1), Vec3(0, 1, 0))

    def point(self, station, offset=0, z=0):
        return self.frame(station).point(offset, z)

    def width_at(self, station):
        return self.width


class PillarPlacementTests(unittest.TestCase):
    def test_central_omission_catches_a_shaft_with_an_attachment_outside_the_region(self):
        railway = SimpleNamespace(
            metro_side=1,
            width_at=lambda s: 5.2,
            frame=lambda s: RibbonFrame(Vec3(s, 0, 0), Vec3(0, 1, 0), Vec3(0, 0, 1), Vec3(1, 0, 0)),
        )
        kept, removed = omit_central_supports(
            railway, (2.0, 8.0, 20.0), Camera(90, 0, Vec3(0, 0, 0)), exclusion_region((5.0, 5.0))
        )
        self.assertEqual(kept, (20.0,))
        self.assertEqual(removed, (2.0, 8.0))

    def test_track_flip_preserves_the_train_and_closes_without_changing_the_orbit(self):
        railway = load_orbits()[0][1]
        station = railway.station_at_parameter(railway.snapshot_u)
        before = OrbitMetroTrain(railway, 2, station, normal_side=railway.metro_side).build()
        distance = railway.spatial_at_parameter(railway.snapshot_u) + railway.spatial_length / 2
        far_before = railway.spatial_frame(distance)
        railway.set_ink_roll(math.pi, train_fade=75)
        after = OrbitMetroTrain(railway, 2, station, normal_side=railway.metro_side).build()
        for a, b in zip(before.car_poses, after.car_poses):
            self.assertLess(
                math.dist(
                    (a.origin.x, a.origin.y, a.origin.z), (b.origin.x, b.origin.y, b.origin.z)
                ),
                1e-8,
            )
            self.assertGreater(a.normal.dot(b.normal), 1 - 1e-9)
            self.assertAlmostEqual(a.length, b.length, places=9)
        far_after = railway.spatial_frame(distance)
        self.assertEqual(far_before.origin, far_after.origin)
        self.assertLess(far_before.normal.dot(far_after.normal), -0.999999)
        a, b = railway.frame(0), railway.frame(railway.length)
        self.assertGreater(a.normal.dot(b.normal), 1 - 1e-9)
        self.assertGreater(a.across.dot(b.across), 1 - 1e-9)

    def test_opposite_views_show_tracks_above_and_beams_below(self):
        mesh = SparseMetroRibbon(
            StraightRailway(), supports=0, bay=7.5, step=1, arches=True
        ).build()
        renderer = SparseMetroRenderer(Mesh("ground"), [mesh])

        def ink(camera, suffix):
            solver = HiddenLineSolver(renderer._surfaces(mesh.primitives, camera))
            return sum(
                LineString(part).length
                for owner, path in renderer._strokes(mesh.primitives, camera)
                if suffix in owner
                for a, b in zip(path, path[1:])
                for part in solver.segment(a, b)
            )

        top, bottom = Camera(90, 0, Vec3(0, 0, 0)), Camera(-90, 0, Vec3(0, 0, 0))
        self.assertGreater(ink(top, "/ running rails"), 50)
        self.assertEqual(ink(bottom, "/ running rails"), 0)
        self.assertGreater(ink(top, "/ evenly spaced sleepers"), 10)
        self.assertEqual(ink(bottom, "/ evenly spaced sleepers"), 0)
        self.assertEqual(ink(top, "/ underside "), 0)
        self.assertGreater(ink(bottom, "/ underside "), 90)

    def test_cyclic_search_rejects_an_attractive_short_span_at_the_seam(self):
        search = PillarPlacement.__new__(PillarPlacement)
        search.supports = 5
        search.tolerance = 0.2
        search.railways = [SimpleNamespace(length=100.0)]
        # A very cheap last support at 95 must not pair with a first at 0:
        # that would create a five-unit span at the closing seam.
        search.candidates = [
            [
                SupportCandidate(
                    5.0 * i, (), 1, 2, 8, 0, 0, -50 if i == 19 else (0 if i % 4 == 0 else 10)
                )
                for i in range(20)
            ]
        ]
        path, cost = search.route_layout(0)
        stations = [search.candidates[0][i].station for i in path]
        gaps = [b - a for a, b in zip(stations, stations[1:] + [stations[0] + 100])]
        self.assertEqual(len(path), 5)
        self.assertTrue(math.isfinite(cost))
        self.assertTrue(all(16 <= gap <= 24 for gap in gaps))
        self.assertFalse(stations[0] == 0 and stations[-1] == 95)


if __name__ == "__main__":
    unittest.main()
