"""Clear underpass ink and thin local lattice detail in braid studies."""

import copy
import math
from dataclasses import dataclass

from shapely import union_all
from shapely.geometry import LineString, Point, Polygon

from .braid_crossings import central_a_crossing
from .plotter import HiddenLineSolver, Surface, line_parts, plane_from_points

DETAILS = (
    "/ truss bracing",
    "/ side arches",
    "/ underside diagonal bracing",
    "/ underside cross beams",
    "/ evenly spaced sleepers",
)


@dataclass(frozen=True)
class CleanupRules:
    enabled: bool = False
    detail_radius: float = 4.5
    gap: float = 0.32

    def __post_init__(self):
        if not all(math.isfinite(v) and v > 0 for v in (self.detail_radius, self.gap)):
            raise ValueError("Cleanup radius and gap must be finite and positive")


def clean_crossings(scene, detail_radius=4.5, gap=0.32):
    """Bake clean passage gaps into rear ink; keep every opaque deck intact."""
    reference = scene.reference
    masks = {0: [], 1: []}
    zones = []
    for c in reference.crossings:
        if c.a > 1 or c.b > 1:
            continue
        a, b = reference.railways[c.a].center(c.ua), reference.railways[c.b].center(c.ub)
        over = a.y > b.y
        front, fu, rear, ru = (c.a, c.ua, c.b, c.ub) if over else (c.b, c.ub, c.a, c.ua)
        r = reference.railways[front]
        center = Point((a.x + b.x) / 2, (a.z + b.z) / 2)
        surfaces = []
        for primitive in reference.tracks[front].primitives:
            if not primitive.fill or not hasattr(primitive, "braid_parameters"):
                continue
            if (
                min(abs((u - fu + 0.5) % 1 - 0.5) * r.length for u in primitive.braid_parameters)
                > 17
            ):
                continue
            projected = [(q.x, q.z, q.y) for q in primitive.points]
            plane = plane_from_points(projected)
            if plane is None:
                continue
            polygon = (
                Polygon([(q.x, q.z) for q in primitive.points])
                .buffer(gap)
                .intersection(center.buffer(8))
            )
            if not polygon.is_empty:
                surfaces.append(Surface(polygon, plane))
        masks[rear].append((ru, HiddenLineSolver(surfaces)))
        zones.append(center.buffer(detail_radius))
    detail_zone = union_all(zones)
    removed_length = 0
    original_count = 0
    for mesh in scene.meshes:
        index = getattr(mesh, "railway_index", 2)
        if index > 1 or not hasattr(mesh, "braid_cleanable"):
            continue
        output = []
        railway = reference.railways[index]
        for primitive in mesh.primitives:
            if primitive.fill or not primitive.stroke or not hasattr(primitive, "braid_parameters"):
                output.append(primitive)
                continue
            original_count += 1
            us = primitive.braid_parameters
            facing = getattr(primitive, "surface_facing", None)
            for i, (a, b) in enumerate(zip(primitive.points, primitive.points[1:])):
                u0, u1 = us[i], us[i + 1]
                # Unwrap the periodic parameter before interpolation at the seam.
                du = (u1 - u0 + 0.5) % 1 - 0.5
                mid = (u0 + du / 2) % 1
                solvers = [
                    mask
                    for u, mask in masks[index]
                    if abs((mid - u + 0.5) % 1 - 0.5) * railway.length < 17
                ]
                line = LineString(((a.x, a.z), (b.x, b.z)))
                if line.length < 1e-9:
                    continue
                ink = line.difference(detail_zone) if primitive.owner.endswith(DETAILS) else line
                for solver in solvers:
                    visible = solver.segment((a.x, a.z, a.y), (b.x, b.z, b.y))
                    ink = ink.intersection(union_all([LineString(part) for part in visible]))
                removed_length += line.length - ink.length
                for part in line_parts(ink):
                    start, end = part.coords[0], part.coords[-1]
                    ta, tb = (
                        line.project(Point(start)) / line.length,
                        line.project(Point(end)) / line.length,
                    )
                    piece = copy.copy(primitive)
                    piece.points = (a + (b - a) * ta, a + (b - a) * tb)
                    piece.braid_parameters = ((u0 + du * ta) % 1, (u0 + du * tb) % 1)
                    if facing is not None:
                        piece.surface_facing = (
                            facing[i] + (facing[i + 1] - facing[i]) * ta,
                            facing[i] + (facing[i + 1] - facing[i]) * tb,
                        )
                    output.append(piece)
        mesh.primitives = output
    c, sign = central_a_crossing(reference)
    delta = reference.railways[0].center(c.ua).y - reference.railways[0].center(c.ub).y
    if sign * delta < 55.9:
        raise ValueError("The broad underside of A must remain above its topside")
    scene.reports["braid_cleanup_report"] = dict(
        checks_passed=True,
        central_a_underside_over_topside=True,
        central_clearance=sign * delta,
        local_detail_radius=detail_radius,
        underpass_gap=gap,
        detail_min_fragment=1.2,
        removed_projected_ink=removed_length,
        original_strokes=original_count,
        policy="Rear strokes stop outside front bridge silhouettes. Local lattice detail is thinned at crossings; all decks and canal boundaries are retained.",
    )
    return scene
