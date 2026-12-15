"""Audit a complete foreground deck against the rear A structure at the center."""

import math

from shapely import STRtree
from shapely.geometry import LineString, Point, Polygon

from .braid_crossings import central_a_crossing
from .plotter import line_parts, plane_from_points


def audit_central_a_shell(reference, radius=15.0, clearance=0.12):
    crossing, sign = central_a_crossing(reference)
    railway = reference.railways[0]
    front, rear = (crossing.ua, crossing.ub) if sign > 0 else (crossing.ub, crossing.ua)
    camera = reference.view.camera
    faces = []
    for primitive in reference.tracks[0].primitives:
        parameters = getattr(primitive, "braid_parameters", None)
        if not primitive.fill or parameters is None or not hasattr(primitive, "deck_role"):
            continue
        if min(abs((u - front + 0.5) % 1 - 0.5) * railway.length for u in parameters) > radius:
            continue
        projected = [camera.project(p) for p in primitive.points]
        plane = plane_from_points(projected)
        polygon = Polygon([(x, y) for x, y, _ in projected])
        if plane and polygon.is_valid and polygon.area > 1e-9:
            faces.append((polygon, plane))
    if not faces:
        return dict(
            checks_passed=False, reason="Missing foreground deck shell", rear_segments_checked=0
        )
    tree = STRtree([polygon for polygon, _ in faces])
    minimum = math.inf
    count = 0
    conflicts = []
    for primitive in reference.tracks[0].primitives:
        parameters = getattr(primitive, "braid_parameters", None)
        if primitive.fill or not primitive.stroke or parameters is None:
            continue
        if not primitive.owner.endswith(
            ("/ side arches", "/ truss bracing", "/ girder outlines", "/ underside girders")
        ):
            continue
        for segment_index, (a, b) in enumerate(zip(primitive.points, primitive.points[1:])):
            if (
                min(
                    abs((u - rear + 0.5) % 1 - 0.5) * railway.length
                    for u in parameters[segment_index : segment_index + 2]
                )
                > radius
            ):
                continue
            a, b = camera.project(a), camera.project(b)
            line = LineString((a[:2], b[:2]))
            if line.length < 1e-9:
                continue
            candidates = []
            breaks = {0.0, 1.0}
            for index in tree.query(line):
                polygon, plane = faces[int(index)]
                for part in line_parts(line.intersection(polygon)):
                    if part.length < 1e-8:
                        continue
                    lo, hi = sorted(
                        line.project(Point(q)) / line.length
                        for q in (part.coords[0], part.coords[-1])
                    )
                    candidates.append((lo, hi, plane))
                    breaks.update((lo, hi))
            # Compare against the FRONTMOST shell surface. Back facets of the
            # same solid must not be treated as separate over/under failures.
            ordered = sorted(breaks)
            for lo, hi in zip(ordered, ordered[1:]):
                if hi - lo < 1e-8:
                    continue
                mid = (lo + hi) / 2
                active = [plane for start, end, plane in candidates if start <= mid <= end]
                if not active:
                    continue
                inset = min(1e-7, (hi - lo) / 4)
                probes = [lo + inset, mid, hi - inset]
                coefficients = [
                    (pa * (b[0] - a[0]) + pb * (b[1] - a[1]), pa * a[0] + pb * a[1] + pc)
                    for pa, pb, pc in active
                ]
                for plane_index, (slope, intercept) in enumerate(coefficients):
                    for other_slope, other_intercept in coefficients[plane_index + 1 :]:
                        if abs(slope - other_slope) > 1e-12:
                            root = (other_intercept - intercept) / (slope - other_slope)
                            if lo < root < hi:
                                probes.append(root)
                gaps = []
                for t in probes:
                    x = a[0] + (b[0] - a[0]) * t
                    y = a[1] + (b[1] - a[1]) * t
                    depth = a[2] + (b[2] - a[2]) * t
                    gaps.append(max(pa * x + pb * y + pc for pa, pb, pc in active) - depth)
                gap = min(gaps)
                minimum = min(minimum, gap)
                count += 1
                if gap < clearance:
                    t = probes[gaps.index(gap)]
                    u0, u1 = parameters[segment_index : segment_index + 2]
                    du = (u1 - u0 + 0.5) % 1 - 0.5
                    conflicts.append(
                        dict(
                            clearance=gap,
                            owner=primitive.owner,
                            rear_parameter=(u0 + du * t) % 1,
                            position=(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t),
                        )
                    )
    return dict(
        checks_passed=not conflicts,
        scope="Complete central foreground A deck versus rear A arches, braces and girders",
        foreground_faces=len(faces),
        rear_segments_checked=count,
        minimum_rear_structure_clearance=minimum if count else None,
        conflicts=conflicts[:12],
        worst_conflict=min(conflicts, key=lambda c: c["clearance"]) if conflicts else None,
    )
