"""Geometric invariants checked before publishing an orbital metro drawing."""

import math
from collections import defaultdict

from .geometry import Vec3
from .knotting import KnottingError, audit_knotting
from .metro_meshes import RibbonMesh, TrainMesh
from .orbit_paths import reference_crossings
from .three_body_phase import TimedThreeBodyOrbit, shared_snapshot
from .train_geometry import coach_boxes_overlap


class InvariantViolation(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise InvariantViolation(message)


def distance(a, b):
    d = a - b
    return math.sqrt(d.dot(d))


def check_closed_shell(faces):
    """A coach shell is planar, consistently wound, closed and outward facing."""
    vertices = {q for p in faces for q in p.points}
    center = sum(vertices, Vec3(0, 0, 0)) * (1 / len(vertices))
    edges = defaultdict(list)
    for p in faces:
        require(p.normal is not None, "Coach face has no normal")
        n = (p.points[1] - p.points[0]).cross(p.points[2] - p.points[0]).unit()
        require(n.dot(p.normal) > 0.999999, "Coach face winding disagrees with its normal")
        require(p.normal.dot(p.center - center) > 1e-7, "Coach face points into the body")
        for q in p.points:
            require(abs((q - p.points[0]).dot(p.normal)) < 1e-7, "Coach face is not planar")
        for a, b in zip(p.points, p.points[1:] + p.points[:1]):
            ka = tuple(round(v, 7) for v in (a.x, a.y, a.z))
            kb = tuple(round(v, 7) for v in (b.x, b.y, b.z))
            edges[tuple(sorted((ka, kb)))].append((ka, kb))
    for directed in edges.values():
        require(len(directed) == 2, "Coach shell has an open edge")
        require(
            directed[0] == tuple(reversed(directed[1])),
            "Coach shell has inconsistent edge orientation",
        )


def audit_system(railways, meshes, *, anchor_targets=None, require_weaving=True):
    report = {
        "loops": len(railways),
        "checks_passed": True,
        "frame_step_limit_degrees": 12,
        "max_frame_step_degrees": 0.0,
        "max_wheel_contact_error": 0.0,
        "max_rail_gauge_error": 0.0,
        "max_deck_width_error": 0.0,
        "max_nc1_anchor_error": 0.0,
        "max_coupling_length": 0.0,
        "coach_shells": 0,
        "arch_panels": 0,
        "max_train_bank_change_degrees": 0.0,
        "max_train_heading_change_degrees": 0.0,
        "lateral_truss_rows": 0,
        "closed_frame_period": "one circuit",
    }
    nc1 = anchor_targets is None
    if nc1:
        snapshot = shared_snapshot()
        positions = TimedThreeBodyOrbit().positions(snapshot["time"])
        anchor_targets = tuple(
            Vec3(float(x), 0, float(z)) for x, z in positions * snapshot["image_scale"] / 10
        )
    require(len(anchor_targets) == len(railways), "Anchor targets must match the body count")
    if require_weaving:
        try:
            weaving = audit_knotting(railways)
        except KnottingError as error:
            raise InvariantViolation(str(error)) from error
        report["knotting_closed_returns_checked"] = weaving["closed_returns_checked"]
        report["uniformly_layered_lobes"] = weaving["uniformly_layered_lobes"]
        report["minimum_crossing_clearance"] = weaving["minimum_crossing_clearance"]
    else:
        crossings = reference_crossings([path.guide for path in railways])
        clearances = [
            abs(railways[c.a].center(c.ua).y - railways[c.b].center(c.ub).y) for c in crossings
        ]
        require(all(v >= 9.99 for v in clearances), "Crossing has insufficient depth clearance")
        report["minimum_crossing_clearance"] = round(min(clearances), 9) if clearances else None
    report["weaving_required"] = require_weaving
    report["max_anchor_error"] = 0.0
    require(
        sorted(r.snapshot_body for r in railways) == list(range(len(railways))),
        "Trajectory bodies are not assigned once each",
    )
    for r in railways:
        a, b = r.frame(0), r.frame(r.length)
        require(distance(a.origin, b.origin) < 1e-7, "Orbit centerline does not close")
        for name in ("tangent", "across", "normal"):
            require(
                getattr(a, name).dot(getattr(b, name)) > 1 - 1e-9,
                "Architecture frame changes face at the loop seam",
            )
        anchor = r.center(r.snapshot_u)
        target = anchor_targets[r.snapshot_body]
        error = math.hypot(anchor.x - target.x, anchor.z - target.z)
        report["max_anchor_error"] = max(report["max_anchor_error"], error)
        if nc1:
            report["max_nc1_anchor_error"] = max(report["max_nc1_anchor_error"], error)
        require(error < 1e-7, "Metro anchor no longer matches the shared trajectory phase")
        n = max(512, math.ceil(r.spatial_length / 0.25))
        previous = r.spatial_frame(0)
        for i in range(1, n + 1):
            f = r.spatial_frame(r.spatial_length * i / n)
            require(abs(f.tangent.dot(f.across)) < 1e-9, "Frame axes are not perpendicular")
            require(
                distance(f.tangent.cross(f.across), f.normal) < 1e-8, "Frame is not right handed"
            )
            for name in ("tangent", "across", "normal"):
                cosine = max(-1, min(1, getattr(previous, name).dot(getattr(f, name))))
                angle = math.degrees(math.acos(cosine))
                report["max_frame_step_degrees"] = max(report["max_frame_step_degrees"], angle)
                require(angle < 12, "Track frame changes orientation abruptly")
            previous = f
    for mesh in meshes:
        index = mesh.railway_index
        r = railways[index]
        if isinstance(mesh, RibbonMesh):
            if getattr(mesh, "has_trusses", False):
                by_bay = defaultdict(dict)
                for p in mesh.primitives:
                    if (
                        p.owner.endswith("/ side arches")
                        and getattr(p, "arch_side", None) is not None
                    ):
                        by_bay[p.panel[0]][p.panel[1]] = p
                require(bool(by_bay), "Track has no arched truss rows")
                for rows in by_bay.values():
                    require(set(rows) == {-1, 1}, "Track is missing a lateral truss row")
                    left, right = rows[-1], rows[1]
                    require(left.stations == right.stations, "Lateral truss spans are misaligned")
                    for a, b, s in zip(left.points, right.points, left.stations):
                        f = r.frame(s)
                        delta = b - a
                        require(
                            abs(delta.dot(f.across) - r.width_at(s)) < 1e-7,
                            "Arched rows are not on opposite deck edges",
                        )
                        require(abs(delta.dot(f.normal)) < 1e-7, "Arched rows have unequal heights")
                report["lateral_truss_rows"] += 2
            for suffix, expected, key in (
                ("/ running rails", mesh.gauge, "max_rail_gauge_error"),
                ("/ girder outlines", r.width, "max_deck_width_error"),
            ):
                lines = [p for p in mesh.primitives if p.owner.endswith(suffix)]
                require(
                    len(lines) == 2, "Railway must have exactly two continuous edge or rail curves"
                )
                for p in lines:
                    require(
                        distance(p.points[0], p.points[-1]) < 1e-7, "Railway curve does not close"
                    )
                for a, b in zip(lines[0].points, lines[1].points):
                    error = abs(distance(a, b) - expected)
                    report[key] = max(report[key], error)
                    require(error < 1e-7, "Rail gauge or deck width changes along the loop")
            for s, foot in mesh.pillar_records:
                f = r.frame(s)
                require(
                    (foot - f.origin).dot(f.normal) * mesh.metro_side < 0,
                    "Pillar lies on the metro face",
                )
            for s, vertices in mesh.header_records:
                f = r.frame(s)
                heights = [(q - f.origin).dot(f.normal) * mesh.metro_side for q in vertices]
                require(abs(max(heights)) < 1e-7, "Pillar capital does not meet the deck")
                require(min(heights) < 0, "Pillar capital is on the metro face")
        for p in mesh.primitives:
            if p.owner.endswith("/ side arches") and getattr(p, "arch_side", None) is not None:
                require(p.two_sided, "Open truss is incorrectly back-face culled")
                posts = [
                    q
                    for q in mesh.primitives
                    if q.owner.endswith("/ side arches")
                    and len(q.points) == 2
                    and q.panel == p.panel
                ]
                require(len(posts) == 2, "Arch bay does not own both end posts")
                for end in (p.points[0], p.points[-1]):
                    require(
                        min(distance(end, q.points[-1]) for q in posts) < 1e-7,
                        "Arch end is detached from its post",
                    )
                for post in posts:
                    require(post.two_sided, "Open truss post is incorrectly back-face culled")
                    require(
                        distance(post.side_facing[0], r.frame(post.stations[0]).across * p.panel[1])
                        < 1e-8,
                        "Arch and post use different visibility rules",
                    )
                    require(
                        getattr(post, "normal_facing", None) is None
                        and getattr(p, "normal_facing", None) is None,
                        "Camera direction incorrectly controls structural gravity",
                    )
                heights = []
                for point, s in zip(p.points, p.stations):
                    f = r.frame(s)
                    height = (point - f.origin).dot(f.normal) * mesh.metro_side
                    require(
                        height > 0.05,
                        "Arch has turned below the deck instead of onto the train face",
                    )
                    heights.append(height)
                require(
                    heights[len(heights) // 2] > max(heights[0], heights[-1]) + 1e-7,
                    "Arched top chord does not rise above its end posts",
                )
                report["arch_panels"] += 1
            if p.owner.endswith("/ truss bracing"):
                require(p.two_sided, "Open truss brace is incorrectly back-face culled")
                for point, s in zip(p.points, p.stations):
                    f = r.frame(s)
                    require(
                        (point - f.origin).dot(f.normal) * mesh.metro_side >= -1e-7,
                        "Truss brace extends beneath the deck",
                    )
        if isinstance(mesh, TrainMesh):
            for shell in mesh.body_shells:
                check_closed_shell(shell)
                report["coach_shells"] += 1
            for s, contacts in mesh.wheel_contacts:
                rails = (r.point(s, -mesh.gauge / 2), r.point(s, mesh.gauge / 2))
                for point in contacts:
                    error = min(distance(point, q) for q in rails)
                    report["max_wheel_contact_error"] = max(
                        report["max_wheel_contact_error"], error
                    )
                    require(error < 1e-7, "Metro wheel misses its running rail")
            for i, a in enumerate(mesh.car_poses):
                require(
                    abs(distance(*a.wheel_centers) - a.wheelbase) < 1e-6,
                    "Rigid coach wheelbase changes length",
                )
                for b in mesh.car_poses[i + 1 :]:
                    require(not coach_boxes_overlap(a, b), "Metro coaches intersect")
            for (a, b), (left, right) in zip(
                zip(mesh.car_poses, mesh.car_poses[1:]), mesh.couplings
            ):
                report["max_train_bank_change_degrees"] = max(
                    report["max_train_bank_change_degrees"],
                    math.degrees(math.acos(max(-1, min(1, a.normal.dot(b.normal))))),
                )
                report["max_train_heading_change_degrees"] = max(
                    report["max_train_heading_change_degrees"],
                    math.degrees(math.acos(max(-1, min(1, a.tangent.dot(b.tangent))))),
                )
                length = distance(left, right)
                require(
                    0.8 - 1e-6 <= length <= 1.25 + 1e-6, "Metro coupling is too long or compressed"
                )
                require(
                    abs((left - a.origin).dot(a.tangent) - a.length / 2) < 1e-7,
                    "Coupling is detached from the left coach",
                )
                require(
                    abs((right - b.origin).dot(b.tangent) + b.length / 2) < 1e-7,
                    "Coupling is detached from the right coach",
                )
                require(
                    a.tangent.dot(b.tangent) >= math.cos(math.radians(45)),
                    "Adjacent coaches change direction too abruptly",
                )
                report["max_coupling_length"] = max(report["max_coupling_length"], length)
    for name in (
        "max_anchor_error",
        "max_frame_step_degrees",
        "max_wheel_contact_error",
        "max_coupling_length",
        "max_rail_gauge_error",
        "max_deck_width_error",
        "max_nc1_anchor_error",
    ):
        report[name] = round(report[name], 9)
    return report
