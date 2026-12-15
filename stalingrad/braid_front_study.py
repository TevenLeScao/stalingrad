"""Isolated front-A experiment; shared rendering modules stay untouched."""

import copy
import pickle
from dataclasses import replace

import numpy as np

from .braid_design import ORIGINAL_DESIGN, center_canal_inverse_study
from .braid_geometry import flattened_reference, lifted_reference, mesh_parameters
from .bridge_layers import audit_whole_bridge_layers
from .canal_itinerary import assemble_fixed_itinerary, prepare_fixed_itinerary
from .canal_rules import Stop
from .knot_junction import (
    STRANDS,
    KnotJunction,
    KnotStrand,
    ThreeWayGroup,
    audit_junction_orders,
    junction_depths,
    validate_junction_coverage,
)
from .metro_meshes import RibbonMesh
from .support_geometry import add_support_pair

# Evenly distributed on the page around the visible existing pillars,
# restricted to legible stations outside dense ink.
EXTRA_FRONT_A_SUPPORTS = (
    (0, 342.0),
    (0, 398.0),
    (1, 104.0),
    (1, 332.0),
    (0, 205.0),
)


def front_a_design():
    base = center_canal_inverse_study()
    strands = tuple(s for s in STRANDS if s.track == 1) + (
        KnotStrand("A-wide-before", 0, 0.315, 0.350),
        KnotStrand("A-wide-center", 0, 0.351, 0.375),
        KnotStrand("A-wide-after", 0, 0.376, 0.410),
        KnotStrand("A-small-before", 0, 0.814, 0.834),
        KnotStrand("A-small-center", 0, 0.842, 0.884),
        KnotStrand("A-small-after", 0, 0.894, 0.920),
    )
    order = (
        "B-return-left",
        "A-small-center",
        "A-wide-center",
        "B-main-upper",
        "B-main-lower",
        "B-return-right",
        "A-wide-before",
        "A-wide-after",
        "A-small-before",
        "A-small-after",
    )

    def group(name, members, links):
        return ThreeWayGroup(name, tuple(sorted(members, key=order.index)), links)

    groups = (
        group(
            "left",
            ("B-return-left", "B-main-lower", "A-wide-after", "A-wide-center"),
            (("B-main-lower", "B-return-left"),),
        ),
        group(
            "right",
            ("B-main-upper", "B-return-right", "A-wide-before", "A-wide-center"),
            (("B-main-upper", "B-return-right"),),
        ),
        group(
            "underside-reach",
            ("A-wide-before", "A-wide-center", "A-wide-after"),
            (("A-wide-before", "A-wide-center"), ("A-wide-center", "A-wide-after")),
        ),
        group(
            "topside-reach",
            ("A-small-before", "A-small-center", "A-small-after"),
            (("A-small-before", "A-small-center"), ("A-small-center", "A-small-after")),
        ),
    )
    stops = tuple(
        replace(s, start=0.162)
        if s.number == 4
        else replace(s, start=0.656)
        if s.number == 10
        else s
        for s in base.crossings.stops
    ) + (
        Stop(14, 0.150, 0.140, 0.159, "over", "CANAL OVER TOPSIDE A / RIGHT"),
        Stop(15, 0.650, 0.640, 0.654, "over", "CANAL OVER TOPSIDE A / LEFT"),
    )
    return replace(
        base,
        junction=KnotJunction(strands, order, groups),
        crossings=replace(base.crossings, stops=stops),
    )


def add_lifted_supports(scene, supports=EXTRA_FRONT_A_SUPPORTS):
    """Add complete support pairs to the final lifted A/B decks."""
    for track, station in supports:
        mesh = scene.meshes[track]
        railway = scene.reference.railways[track]
        lifted = RibbonMesh(mesh.owner, track, mesh.metro_side, mesh.gauge, mesh.has_trusses)
        source = RibbonMesh(mesh.owner, track, mesh.metro_side, mesh.gauge, mesh.has_trusses)
        add_support_pair(lifted, railway, station, railway.metro_side)
        add_support_pair(source, railway.source, station, railway.metro_side)
        parameter = railway.parameter(station) % 1
        for primitive, original in zip(lifted.primitives, source.primitives):
            primitive.metro_stations = (station,) * len(primitive.points)
            primitive.braid_source_points = original.points
            primitive.braid_parameters = (parameter,) * len(primitive.points)
        mesh.primitives.extend(lifted.primitives)
        mesh.support_stations.append(station)
        mesh.pillar_records.extend(lifted.pillar_records)
        mesh.header_records.extend(lifted.header_records)
    return scene


def build_front_a(root):
    from .braid_design import build_design

    design = front_a_design()
    snapshot = root / ".cache/front-a-baseline.pkl"
    if snapshot.exists():
        with snapshot.open("rb") as stream:
            baseline = pickle.load(stream)
        if baseline.canal.path.profile != ORIGINAL_DESIGN.profile:
            raise ValueError("The frozen front-A baseline has a different canal shape")
    else:
        baseline = build_design(root, ORIGINAL_DESIGN)
    reference = flattened_reference(baseline, bank_degrees=6)
    # Give every layer boundary its own mesh vertices. A face or brace must not
    # inherit one crossing identity across a transition to another layer.
    rows = mesh_parameters(reference)[0]
    railway = reference.railways[0]
    boundaries = sorted(
        {v for s in design.junction.strands if s.track == 0 for v in (s.start, s.end)}
    )
    pieces = []
    for primitive, values in zip(reference.tracks[0].primitives, rows):
        if primitive.details or primitive.plot_axis:
            pieces.append(primitive)
            continue
        pairs = list(zip(primitive.points, map(float, values)))
        if max(values) - min(values) > 0.5:
            pieces.append(primitive)
            continue
        if not any(min(values) < v < max(values) for v in boundaries):
            pieces.append(primitive)
            continue

        def emit(points):
            item = copy.copy(primitive)
            item.points = tuple(p for p, u in points)
            item.metro_stations = tuple(railway.station_at_parameter(u) for p, u in points)
            pieces.append(item)

        if primitive.fill:
            polygons = [pairs]
            for boundary in boundaries:
                result = []
                for polygon in polygons:
                    if not min(u for p, u in polygon) < boundary < max(u for p, u in polygon):
                        result.append(polygon)
                        continue
                    for above in (False, True):
                        clipped = []
                        for (a, ua), (b, ub) in zip(polygon, polygon[1:] + polygon[:1]):
                            inside_a = ua >= boundary if above else ua <= boundary
                            inside_b = ub >= boundary if above else ub <= boundary
                            if inside_a:
                                clipped.append((a, ua))
                            if inside_a != inside_b:
                                t = (boundary - ua) / (ub - ua)
                                clipped.append((a + (b - a) * t, boundary))
                        if len(clipped) >= 3:
                            result.append(clipped)
                polygons = result
            for polygon in polygons:
                emit(polygon)
        elif primitive.stroke:
            for (a, ua), (b, ub) in zip(pairs, pairs[1:]):
                cuts = (
                    [0.0]
                    + sorted(
                        (v - ua) / (ub - ua) for v in boundaries if min(ua, ub) < v < max(ua, ub)
                    )
                    + [1.0]
                )
                for ta, tb in zip(cuts, cuts[1:]):
                    emit(
                        [
                            (a + (b - a) * ta, ua + (ub - ua) * ta),
                            (a + (b - a) * tb, ua + (ub - ua) * tb),
                        ]
                    )
        else:
            pieces.append(primitive)
    reference.tracks[0] = copy.copy(reference.tracks[0])
    reference.tracks[0].primitives = pieces
    coverage = validate_junction_coverage(reference, design.junction)
    reference.junction_spec = design.junction
    shifts = junction_depths(reference, design.junction)
    # Short local transitions must replace adjacent ramps, not add them.
    u = np.arange(len(shifts[0])) / len(shifts[0])
    railway = reference.railways[0]
    original = np.array([railway.center(float(t)).y for t in u])
    shifts[0][:] = 0
    midpoint = (len(design.junction.strands) - 1) / 2
    spacing = design.junction.depth_spacing
    blend = design.junction.blend_length
    for strand in design.junction.strands:
        if strand.track != 0:
            continue
        target = (midpoint - design.junction.rank(strand)) * spacing
        mask = (u >= strand.start) & (u <= strand.end)
        shifts[0][mask] = target - original[mask]
        if strand.name.endswith("-before"):
            mask = (u < strand.start) & (u > strand.start - blend / railway.length)
            t = np.clip(1 - (strand.start - u[mask]) * railway.length / blend, 0, 1)
            shifts[0][mask] = t**3 * (10 - 15 * t + 6 * t * t) * (target - original[mask])
        if strand.name.endswith("-after"):
            mask = (u > strand.end) & (u < strand.end + blend / railway.length)
            t = np.clip(1 - (u[mask] - strand.end) * railway.length / blend, 0, 1)
            shifts[0][mask] = t**3 * (10 - 15 * t + 6 * t * t) * (target - original[mask])
    for connection in design.junction.connections():
        if connection.track != 0:
            continue
        mask = (u > connection.start) & (u < connection.end)
        start = railway.station_at_parameter(connection.start)
        end = railway.station_at_parameter(connection.end)
        stations = np.array([railway.station_at_parameter(float(t)) for t in u[mask]])
        t = np.clip((stations - start) / (end - start), 0, 1)
        weight = t**3 * (10 - 15 * t + 6 * t * t)
        a = (midpoint - design.junction.top_to_bottom.index(connection.source)) * spacing
        b = (midpoint - design.junction.top_to_bottom.index(connection.target)) * spacing
        shifts[0][mask] = (1 - weight) * a + weight * b - original[mask]
    reference = lifted_reference(reference, shifts, mesh_parameters(reference))
    # The A connectors change layer rather than having one whole-bridge rank.
    # Their physical depth supplies visibility; constant bands govern crossings.
    reference.junction_spec = replace(
        design.junction,
        groups=tuple(
            replace(g, links=()) if g.name.endswith("-reach") else g for g in design.junction.groups
        ),
    )
    order = audit_junction_orders(reference, design.junction)
    shell = audit_whole_bridge_layers(reference, reference.view.camera)
    if not order["checks_passed"] or not shell["checks_passed"]:
        raise ValueError(f"Front-A junction failed: {order}, {shell}")
    order["coverage"] = coverage
    reference.reports["invariant_report"] = {
        "checks_passed": True,
        "scope": "Requested front-A order and full deck/arch separation",
        "junction": order,
        "shell": shell,
    }
    plan = prepare_fixed_itinerary(
        reference, profile=design.profile, details=design.details, rules=design.crossings
    )
    scene = assemble_fixed_itinerary(reference, plan, details=design.details)
    scene.reports["junction_report"] = order
    scene.reports["whole_bridge_report"] = shell
    return design, scene
