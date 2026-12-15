"""Build the front-A baseline from tracked inputs, with disposable caches."""

import copy
import time
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np

from .bridge_layers import audit_whole_bridge_layers
from .cache import SceneCache, module_dependencies, source_fingerprint
from .canal_itinerary import assemble_fixed_itinerary, prepare_fixed_itinerary
from .canal_layers import spaced_reference
from .carrier import banked_reference, lifted_reference, mesh_parameters
from .knot_junction import audit_junction_orders, junction_depths, validate_junction_coverage
from .layout_cache import PlacementCache
from .metro_meshes import RibbonMesh
from .metro_scene import build_scene as build_metro
from .settings import BASELINE
from .support_geometry import add_support_pair


def add_lifted_supports(scene, supports=BASELINE.extra_supports):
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


def build_front_a(source, design=BASELINE):
    reference = banked_reference(source, bank_degrees=design.bank_degrees)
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
    add_lifted_supports(scene, design.extra_supports)
    return scene


def build_scene(root=None, *, design=BASELINE, refresh=False):
    """Build the single baseline; an empty cache follows exactly the same path."""
    root = Path(root) if root is not None else Path(__file__).resolve().parents[1]
    directory = root / ".cache" / "front_a"
    cache = SceneCache(directory)
    source = Path(__file__).parent
    inputs = (
        [root / "uv.lock"]
        + sorted((root / "references" / "three_body").glob("*.json"))
        + sorted((root / "references" / "three_body").glob("*.bin"))
    )
    key = source_fingerprint(
        source, module_dependencies(source, ("front_a",)), inputs=inputs, parameters=asdict(design)
    )
    started = time.perf_counter()
    scene = None if refresh else cache.load("scene", key)
    if scene is not None:
        scene.cache_directory = directory
        scene.reports["build"] = {"scene_cache_hit": True, "seconds": time.perf_counter() - started}
        return scene
    metro_key = source_fingerprint(
        source,
        module_dependencies(source, ("metro_scene",)),
        inputs=inputs,
        parameters=asdict(design.metro),
    )
    reference = None if refresh else cache.load("metro", metro_key)
    metro_hit = reference is not None
    if reference is None:
        reference = build_metro(design.metro, cache=PlacementCache(directory / "placements"))
        cache.save("metro", metro_key, reference)
    reference = spaced_reference(reference, design.profile.depth_spacing)
    scene = build_front_a(reference, design)
    scene.design = design
    scene.cache_directory = directory
    scene.reports["build"] = {
        "scene_cache_hit": False,
        "metro_cache_hit": metro_hit,
        "seconds": time.perf_counter() - started,
    }
    cache.save("scene", key, scene)
    if refresh:
        scene.cache_directory = None
    return scene
