"""A three-way knot uses shared strand identities and an acyclic layer order."""

import unittest
from dataclasses import replace
from types import SimpleNamespace

from stalingrad.bridge_layers import WholeBridgeVisibility, audit_whole_bridge_layers
from stalingrad.geometry import Camera, Mesh, Vec3
from stalingrad.knot_junction import (
    KnotJunction,
    KnotStrand,
    ThreeWayGroup,
    junction_depths,
)
from stalingrad.orbit_paths import OrbitCrossing, catmull
from stalingrad.projection import Projection
from stalingrad.ribbon_geometry import RibbonFrame

# A small synthetic fixture exercises layer-order invariants independently of the drawing.
STRANDS = (
    KnotStrand("B-return-left", 1, 0.735, 0.835),
    KnotStrand("B-main-upper", 1, 0.140, 0.215),
    KnotStrand("B-main-lower", 1, 0.635, 0.715),
    KnotStrand("B-return-right", 1, 0.235, 0.335),
    KnotStrand("A-wide", 0, 0.315, 0.410),
    KnotStrand("A-small", 0, 0.814, 0.920),
)


def central_knot(a_above_b=False):
    b_order = tuple(s.name for s in STRANDS if s.track == 1)
    order = ("A-wide",) + b_order + ("A-small",) if a_above_b else b_order + ("A-wide", "A-small")
    left = ("B-return-left", "B-main-lower", "A-wide")
    right = ("B-main-upper", "B-return-right", "A-wide")
    groups = tuple(
        ThreeWayGroup(name, tuple(sorted(names, key=order.index)), (link,))
        for name, names, link in (
            ("left-three-way", left, ("B-main-lower", "B-return-left")),
            ("right-three-way", right, ("B-main-upper", "B-return-right")),
        )
    )
    return KnotJunction(STRANDS, order, groups)


class JunctionRulesTests(unittest.TestCase):
    def test_left_three_way_orders_both_b_strands_above_a_and_each_other(self):
        knot = central_knot()
        for crossing in (
            OrbitCrossing(0, 0.368, 1, 0.681),
            OrbitCrossing(0, 0.383, 1, 0.776),
            OrbitCrossing(1, 0.696, 1, 0.797),
        ):
            self.assertEqual(knot.crossing_sign(crossing), -1)
        self.assertEqual(knot.groups[0].top_to_bottom, ("B-return-left", "B-main-lower", "A-wide"))
        self.assertIsNone(knot.crossing_sign(OrbitCrossing(0, 0.1, 1, 0.05)))

    def test_a_conflicting_three_way_order_is_rejected(self):
        knot = central_knot()
        wrong = ThreeWayGroup("wrong", ("A-wide", "B-main-lower", "B-return-left"))
        with self.assertRaisesRegex(ValueError, "contradicts"):
            replace(knot, groups=(wrong,))
        strands = list(knot.strands)
        strands[1] = replace(strands[1], start=0.74, end=0.8)
        with self.assertRaisesRegex(ValueError, "distinct carrier"):
            replace(knot, strands=tuple(strands))

    def test_depth_bands_are_constant_and_ordered_without_pairwise_bumps(self):
        class Track:
            length = 1000
            snapshot_u = 0.5

            def station_at_parameter(self, u):
                return u * self.length

            def center(self, u):
                return Vec3(u, 7, 0)

        reference = SimpleNamespace(railways=[Track(), Track()], trains=[])
        knot = central_knot()
        shifts = junction_depths(reference, knot)
        values = []
        for name in knot.top_to_bottom:
            strand = next(s for s in knot.strands if s.name == name)
            u = (strand.start + strand.end) / 2
            values.append(7 + float(catmull(shifts[strand.track], u)))
        for upper, lower in zip(values, values[1:]):
            self.assertGreater(upper, lower)
            self.assertAlmostEqual(upper - lower, knot.depth_spacing)
        self.assertEqual(float(catmull(shifts[0], 0.05)), 0)


class ThreeWayVisibilityTests(unittest.TestCase):
    def reference(self):
        class Track:
            length = 100
            metro_side = 1

            def __init__(self, index):
                self.index = index

            def parameter(self, s):
                return s / 100

            def station_at_parameter(self, u):
                return u * 100

            def width_at(self, s):
                return 2

            def center(self, u):
                if self.index == 0:
                    return Vec3((u - 0.25) * 100, -80, 0)
                if u < 0.65:
                    return Vec3(0.2, 0, (u - 0.5) * 100)
                return Vec3((u - 0.8) * 70, 80, (u - 0.8) * 70)

            def frame(self, s):
                u = s / 100
                tangent = (
                    Vec3(1, 0, 0)
                    if self.index == 0
                    else Vec3(0, 0, 1)
                    if u < 0.65
                    else Vec3(1, 0, 1).unit()
                )
                across = (
                    Vec3(0, 0, 1)
                    if self.index == 0
                    else Vec3(1, 0, 0)
                    if u < 0.65
                    else Vec3(-1, 0, 1).unit()
                )
                return RibbonFrame(self.center(u), tangent, across, tangent.cross(across))

        tracks = [Track(0), Track(1)]
        meshes = []
        for i in range(2):
            m = Mesh(f"{i + 1:02d} / METRO ORBIT")
            m.railway_index = i
            m.has_trusses = True
            m.bay_count = 10
            meshes.append(m)
        a = meshes[0].line([tracks[0].center(0.20), tracks[0].center(0.30)])
        a.owner = meshes[0].owner + " / running rails"
        a.braid_parameters = (0.20, 0.30)
        main = meshes[1].line([tracks[1].center(0.45), tracks[1].center(0.55)])
        main.owner = meshes[1].owner + " / running rails"
        main.braid_parameters = (0.45, 0.55)
        returning = meshes[1].line([tracks[1].center(0.75), tracks[1].center(0.85)])
        returning.owner = meshes[1].owner + " / running rails"
        returning.braid_parameters = (0.75, 0.85)
        strands = (
            KnotStrand("a", 0, 0.20, 0.30),
            KnotStrand("b-main", 1, 0.45, 0.55),
            KnotStrand("b-return", 1, 0.75, 0.85),
        )
        knot = KnotJunction(
            strands,
            ("b-return", "b-main", "a"),
            (ThreeWayGroup("triple", ("b-return", "b-main", "a")),),
        )
        reference = SimpleNamespace(
            railways=tracks, tracks=meshes, junction_spec=knot, options=SimpleNamespace(bay=10)
        )
        return reference, a, main, returning

    def test_two_close_strands_of_the_same_track_have_distinct_occlusion(self):
        reference, a, main, returning = self.reference()
        camera = Camera(90, 0)
        visibility = WholeBridgeVisibility(reference, camera)
        front = [camera.project(p) for p in returning.points]
        self.assertEqual(visibility.clip(returning, 0, *front), [tuple(front)])
        main_pieces = visibility.clip(main, 0, *[camera.project(p) for p in main.points])
        a_pieces = visibility.clip(a, 0, *[camera.project(p) for p in a.points])
        self.assertEqual(len(main_pieces), 2)
        self.assertEqual(len(a_pieces), 2)
        upper_owner = visibility.stroke_owner(returning, 0, *front, returning.owner)
        lower_owner = visibility.stroke_owner(
            main, 0, *[camera.project(p) for p in main.points], main.owner
        )
        self.assertIn("b-return", upper_owner)
        self.assertIn("b-main", lower_owner)
        projection = Projection(camera, 1, 0, 0)
        self.assertIsNone(visibility.forbidden_joins(upper_owner, projection))
        self.assertIsNotNone(visibility.forbidden_joins(lower_owner, projection))
        self.assertTrue(audit_whole_bridge_layers(reference, camera)["checks_passed"])

    def test_unregistered_water_is_only_hidden_when_it_is_physically_below(self):
        reference, _, _, _ = self.reference()
        visibility = WholeBridgeVisibility(reference, Camera(90, 0))
        self.assertEqual(len(visibility.shadow_clip((-5, 0, -40), (5, 0, -40))), 2)
        self.assertEqual(
            visibility.shadow_clip((-5, 0, 100), (5, 0, 100)), [((-5, 0, 100), (5, 0, 100))]
        )


class JunctionPreservationTests(unittest.TestCase):
    def test_one_order_edit_updates_all_local_three_way_groups(self):
        knot = central_knot()
        above = knot.with_order(("A-wide",) + tuple(n for n in knot.top_to_bottom if n != "A-wide"))
        self.assertEqual(above.groups[0].top_to_bottom, ("A-wide", "B-return-left", "B-main-lower"))
        self.assertEqual(
            above.groups[1].top_to_bottom, ("A-wide", "B-main-upper", "B-return-right")
        )
        self.assertEqual(knot.groups[0].top_to_bottom, ("B-return-left", "B-main-lower", "A-wide"))

    def test_junction_depths_preserve_the_actual_coach_footprint(self):
        class Track:
            length = 1000
            snapshot_u = 0.787

            def center(self, u):
                return Vec3(0, 0, 0)

            def station_at_parameter(self, u):
                return u * self.length

            def spatial_parameter(self, s):
                return s / 1000

        train = SimpleNamespace(
            railway_index=0, car_poses=[SimpleNamespace(spatial_station=787, length=34)]
        )
        reference = SimpleNamespace(railways=[Track(), Track()], trains=[train])
        shifts = junction_depths(reference, central_knot())
        self.assertEqual(float(catmull(shifts[0], 0.78)), 0)
        self.assertEqual(float(catmull(shifts[0], 0.804)), 0)
        knot = central_knot()
        strands = tuple(replace(s, start=0.80) if s.name == "A-small" else s for s in knot.strands)
        with self.assertRaisesRegex(ValueError, "train footprint"):
            junction_depths(reference, replace(knot, strands=strands))

    def test_ink_clearance_accounts_for_both_pen_edges(self):
        from stalingrad.render_rules import InkRules

        ink = InkRules(crossing_gap=0.1)
        self.assertGreater(ink.effective_crossing_gap(0.3, 1), 0.3)
        self.assertGreater(ink.effective_crossing_gap(0.3, 2), 0.3 / 2)
        self.assertLess(ink.effective_crossing_gap(0.3, 2), ink.effective_crossing_gap(0.3, 1))

    def test_export_cache_distinguishes_named_junctions_with_identical_geometry(self):
        from stalingrad.output_cache import output_key
        from stalingrad.projection import Page
        from stalingrad.svg import View

        knot = central_knot()
        scene = SimpleNamespace(
            meshes=[],
            view=View("test", Camera(90, 0)),
            page=Page(),
            options=SimpleNamespace(pen_width=0.3),
            canal=SimpleNamespace(landmarks={}),
            reference=SimpleNamespace(junction_spec=knot),
        )
        before = output_key(scene, "main", {})
        old = "B-return-left"
        new = "B-return-renamed"
        strands = tuple(replace(s, name=new) if s.name == old else s for s in knot.strands)
        order = tuple(new if name == old else name for name in knot.top_to_bottom)
        groups = tuple(
            replace(
                g,
                top_to_bottom=tuple(new if name == old else name for name in g.top_to_bottom),
                links=tuple(
                    tuple(new if name == old else name for name in pair) for pair in g.links
                ),
            )
            for g in knot.groups
        )
        scene.reference.junction_spec = replace(
            knot, strands=strands, top_to_bottom=order, groups=groups
        )
        self.assertNotEqual(before, output_key(scene, "main", {}))

    def test_attached_beam_axes_and_details_follow_their_parent_carrier(self):
        import numpy as np

        from stalingrad.carrier import lifted_reference

        class Track:
            def center(self, u):
                return Vec3(u, 0, 0)

        mesh = Mesh("beam")
        mesh.railway_index = 0
        parent = mesh.face([Vec3(0, 0, 0), Vec3(1, 0, 0), Vec3(1, 0, 1)], "#000")
        parent.plot_axis = (Vec3(0, 0, 0), Vec3(1, 0, 0))
        child = mesh.detail(parent, [Vec3(0, 0, 0.1), Vec3(1, 0, 0.1)], None)
        reference = SimpleNamespace(
            railways=[Track()],
            tracks=[mesh],
            trains=[],
            reports={"invariant_report": {"checks_passed": True}},
        )
        result = lifted_reference(reference, [np.full(32, 7)], [[np.array([0.2, 0.2, 0.2])]])
        moved = result.tracks[0].primitives[0]
        self.assertTrue(all(point.y == 7 for point in moved.points))
        self.assertTrue(all(point.y == 7 for point in moved.plot_axis))
        self.assertTrue(all(point.y == 7 for point in moved.details[0].points))
        self.assertTrue(all(point.y == 0 for point in child.points))


class JunctionConnectionTests(unittest.TestCase):
    def test_connection_depth_never_returns_to_the_unrelated_original_layer(self):
        class Track:
            length = 1000
            snapshot_u = 0.5

            def center(self, u):
                return Vec3(u, 7, 0)

            def station_at_parameter(self, u):
                return u * self.length

        reference = SimpleNamespace(railways=[Track(), Track()], trains=[])
        knot = central_knot()
        shifts = junction_depths(reference, knot)
        for connection in knot.connections():
            start_depth = 7 + float(catmull(shifts[connection.track], connection.start))
            end_depth = 7 + float(catmull(shifts[connection.track], connection.end))
            middle = 7 + float(
                catmull(shifts[connection.track], (connection.start + connection.end) / 2)
            )
            self.assertAlmostEqual(middle, (start_depth + end_depth) / 2, delta=0.1)
            self.assertGreater(middle, min(start_depth, end_depth))
            self.assertLess(middle, max(start_depth, end_depth))

    def test_a_junction_cannot_omit_the_other_b_strand_or_collapse_b_self_crossings(self):
        from stalingrad.knot_junction import validate_junction_coverage

        reference = SimpleNamespace(crossings=[OrbitCrossing(1, 0.696, 1, 0.797)])
        knot = central_knot()
        self.assertEqual(validate_junction_coverage(reference, knot)["registered_crossings"], 1)
        shortened = tuple(
            replace(s, start=0.805) if s.name == "B-return-left" else s for s in knot.strands
        )
        # Drop links here so this case specifically tests crossing coverage.
        bad = replace(knot, strands=shortened, groups=())
        with self.assertRaisesRegex(ValueError, "omits"):
            validate_junction_coverage(reference, bad)
        collapsed = KnotJunction((KnotStrand("B", 1, 0.635, 0.835),), ("B",), ())
        with self.assertRaisesRegex(ValueError, "distinct"):
            validate_junction_coverage(reference, collapsed)


class LocalBridgeAppearanceTests(unittest.TestCase):
    def visibility(self, local_depth, layer_depth):
        class Track:
            length = 100
            metro_side = 1

            def parameter(self, s):
                return s / 100

            def station_at_parameter(self, u):
                return u * 100

            def width_at(self, s):
                return 4

            def frame(self, s):
                return RibbonFrame(
                    Vec3(s - 25, 100, 0), Vec3(1, 0, 0), Vec3(0, 0, 1), Vec3(0, -1, 0)
                )

        mesh = Mesh("01 / METRO ORBIT")
        mesh.railway_index = 0
        mesh.has_trusses = True
        mesh.bay_count = 10
        face = mesh.face(
            [Vec3(-2, 100, -1), Vec3(2, 100, -1), Vec3(2, 100, 1), Vec3(-2, 100, 1)],
            "#000",
            stroke=None,
            two_sided=True,
        )
        face.deck_role = "top"
        face.braid_parameters = (0.25,) * 4
        face.braid_source_points = tuple(Vec3(p.x, 0, p.z) for p in face.points)
        arch = mesh.line([Vec3(-1, layer_depth, 0), Vec3(1, layer_depth, 0)])
        arch.braid_parameters = (0.24, 0.26)
        arch.braid_source_points = (Vec3(-1, local_depth, 0), Vec3(1, local_depth, 0))
        knot = KnotJunction((KnotStrand("a", 0, 0.2, 0.3),), ("a",), ())
        camera = Camera(90, 0)
        ref = SimpleNamespace(
            railways=[Track()], tracks=[mesh], junction_spec=knot, options=SimpleNamespace(bay=10)
        )
        return (
            WholeBridgeVisibility(ref, camera),
            arch,
            camera,
            "01 / METRO ORBIT / strand a / truss bracing",
        )

    def test_virtual_layer_height_cannot_make_a_back_arch_punch_through_its_own_deck(self):
        visibility, arch, camera, owner = self.visibility(-1, 110)
        a, b = [camera.project(p) for p in arch.points]
        self.assertEqual(visibility.local_clip(arch, 0, a, b, owner), [])

    def test_two_sided_lattice_still_obeys_its_own_physical_slab(self):
        visibility, arch, camera, owner = self.visibility(-1, 110)
        arch.two_sided = True
        a, b = [camera.project(p) for p in arch.points]
        self.assertEqual(visibility.local_clip(arch, 0, a, b, owner), [])

    def test_blended_approach_keeps_the_strand_identity_without_extending_its_depth_band(self):
        visibility, _, _, _ = self.visibility(-1, 110)
        self.assertIsNone(visibility.reference.junction_spec.occurrence(0, 0.19))
        self.assertEqual(visibility.visibility_occurrence(0, 0.19).name, "a")
        self.assertIsNone(visibility.visibility_occurrence(0, 0.1))

    def test_local_foreground_detail_stays_visible_when_composed_depth_would_hide_it(self):
        visibility, arch, camera, owner = self.visibility(1, 90)
        a, b = [camera.project(p) for p in arch.points]
        parts = visibility.local_clip(arch, 0, a, b, owner)
        self.assertEqual(len(parts), 1)
        for actual, expected in zip(parts[0], (a, b)):
            for value, target in zip(actual, expected):
                self.assertAlmostEqual(value, target)
