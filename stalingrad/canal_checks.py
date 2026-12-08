"""Contracts for closed canal geometry and exported visible bank coverage."""

import math

import numpy as np
from shapely import union_all
from shapely.geometry import LineString

from .metro_export import validate_plot
from .plotter import HiddenLineSolver
from .projection import Projection
from .svg import parse_polyline_path


class CanalViolation(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise CanalViolation(message)


def distance(a, b):
    return math.sqrt((a - b).dot(a - b))


def audit_canal(mesh, camera):
    path = mesh.path
    first, last = path.frame(0), path.frame(path.length)
    require(distance(first.origin, last.origin) < 1e-7, "Canal centreline is open")
    for axis in ("tangent", "across", "normal"):
        require(
            getattr(first, axis).dot(getattr(last, axis)) > 1 - 1e-9,
            "Canal frame changes at its closing seam",
        )
    report = {
        "checks_passed": True,
        "closed_bank_curves": 0,
        "max_seam_error": 0.0,
        "minimum_water_width": math.inf,
        "minimum_quay_width": math.inf,
        "maximum_inner_bend_fraction": 0.0,
        "features": {},
        "max_bank_seam_tangent_degrees": 0.0,
    }
    for name, primitive in mesh.boundaries.items():
        pts = primitive.points
        require(len(pts) > 20, f"{name} has no complete sampled boundary")
        error = distance(pts[0], pts[-1])
        require(error < 1e-7, f"{name} is open at the seam")
        require(
            all(distance(a, b) > 1e-9 for a, b in zip(pts, pts[1:])),
            f"{name} has zero-length edges",
        )
        report["closed_bank_curves"] += 1
        report["max_seam_error"] = max(report["max_seam_error"], error)
        side = -1 if name.startswith("left") else 1
        z = 0 if name.endswith("water bank") else path.style.quay_height

        def point(s):
            width = path.width_at(s) if name.endswith("outer quay") else path.water_width_at(s)
            return path.point(s, side * width / 2, z)

        eps = 1e-4
        a = (point(0) - point(-eps)).unit()
        b = (point(eps) - point(0)).unit()
        angle = math.degrees(math.acos(max(-1, min(1, a.dot(b)))))
        # The inherited Catmull centreline is C1, rather than C2. Its offset
        # banks can have a tiny curvature-derived heading change at a knot.
        # 0.5 degrees over one 0.65-unit panel is far below the 0.3 mm pen.
        require(angle < 0.5, f"{name} has a tangent kink at its seam")
        report["max_bank_seam_tangent_degrees"] = max(
            report["max_bank_seam_tangent_degrees"], angle
        )
    require(report["closed_bank_curves"] == 6, "Both water banks and both quay edges are required")
    for s in np.linspace(0, path.length, 1024, endpoint=False):
        f = path.frame(s)
        require(abs(f.tangent.dot(f.across)) < 1e-8, "Canal frame is not perpendicular")
        require(
            f.tangent.cross(f.across).dot(f.normal) > 1 - 1e-8, "Canal frame is not right-handed"
        )
        width, quay = path.water_width_at(s), path.quay_width_at(s)
        require(width > 1.8 and quay > 0.4, "A bend collapses a canal bank or quay")
        fraction = path.width_at(s) / 2 * path.curvature_at(s)
        require(fraction < 0.72, "Quays fold around the inside of a tight curl")
        # The plotting camera must see water width, not an edge-on collapsed strip.
        a, b = camera.project(f.point(-width / 2)), camera.project(f.point(width / 2))
        require(
            math.hypot(a[0] - b[0], a[1] - b[1]) > width * 0.72,
            "The water face rolls edge-on in the composition",
        )
        report["minimum_water_width"] = min(report["minimum_water_width"], width)
        report["minimum_quay_width"] = min(report["minimum_quay_width"], quay)
        report["maximum_inner_bend_fraction"] = max(report["maximum_inner_bend_fraction"], fraction)
    for feature in mesh.features:
        require(math.isfinite(feature.station), "Feature station is not finite")
        report["features"][feature.kind] = report["features"].get(feature.kind, 0) + 1
        for station, lateral in feature.footprint:
            require(
                math.isfinite(station) and math.isfinite(lateral), "Feature has invalid coordinates"
            )
            if feature.zone == "water":
                require(
                    abs(lateral) <= path.water_width_at(station) / 2 + 0.03,
                    f"{feature.kind} leaves the water",
                )
            elif feature.zone == "bank":
                require(
                    abs(lateral) <= path.width_at(station) / 2 + 0.03,
                    f"{feature.kind} lies beyond the quay",
                )
    for p in mesh.primitives:
        coordinates = getattr(p, "water_coordinates", None)
        if coordinates:
            for point, (station, lateral, z) in zip(p.points, coordinates):
                require(
                    abs(lateral) <= path.water_width_at(station) / 2 - 0.54,
                    "A water ripple reaches the quay",
                )
                require(
                    distance(point, path.point(station, lateral, z)) < 1e-7,
                    "A water ripple leaves its curved water surface",
                )
            require(
                max(q.z for q in p.points) - min(q.z for q in p.points) < 1e-6,
                "A water ripple is not aligned",
            )
    if any(kind.startswith("paired head basins") for kind in report["features"]):
        basins = getattr(mesh, "head_basins", [])
        require(len(basins) == 2, "The Rotonde head requires both side basins")
        require(
            all(abs(a[0] + b[0]) < 1e-9 and abs(a[1] - b[1]) < 1e-9 for a, b in zip(*basins)),
            "Rotonde-side basins must form a mirrored pair",
        )
        report["Rotonde_side_basins"] = 2
    report.update(
        {
            "closure_tolerance": 1e-7,
            "bank_seam_tangent_tolerance_degrees": 0.5,
            "width_policy": "Smooth curvature-limited narrowing, continuous through the seam",
            "break_policy": "Only real geometric occlusion or sub-pen fragments may break a visible bank",
        }
    )
    return report


def audit_visible_banks(svg, renderer, view, page, canal, minimum=0.55):
    """Compare the SVG with independently solved visible boundary intervals.

    This catches an exporter dropping a substantial, visible part of a bank.
    A small tolerance covers coordinate simplification and the 0.3 mm pen.
    It never reconnects genuine passages behind another ribbon.
    """
    root = validate_plot(svg, min_fragment=minimum)
    primitives = renderer.primitives
    projection = Projection.fit(primitives, view.camera, page.drawing_rect)
    solver = HiddenLineSolver(renderer._surfaces(primitives, view.camera))
    exported = {}
    for group in root.iter():
        owner = group.attrib.get("data-structure")
        if owner:
            exported[owner] = [
                LineString(parse_polyline_path(child.attrib["d"])) for child in group
            ]
    report = {"checks_passed": True, "boundaries": {}}
    # Flat banks can project the water edge and quay lip onto the same pen
    # line. Cleanup may keep either owner; verify the actual ink coordinates.
    boundary_ink = [
        line for boundary in canal.boundaries.values() for line in exported.get(boundary.owner, [])
    ]
    ink_coverage = union_all(boundary_ink).buffer(0.085)
    for name, primitive in canal.boundaries.items():
        expected = []
        projected = []
        for point in primitive.points:
            x, y, d = view.camera.project(point)
            projected.append((x, y, d + 0.045))
        for a, b in zip(projected, projected[1:]):
            for segment in solver.segment(a, b):
                expected.append(LineString([projection.to_page(x, y) for x, y in segment]))
        actual = exported.get(primitive.owner, [])
        visible_length = sum(line.length for line in expected)
        if not actual and visible_length < minimum:
            report["boundaries"][name] = {
                "fully_occluded": True,
                "visible_length_mm": 0.0,
                "longest_unexplained_gap_mm": 0.0,
            }
            continue
        require(boundary_ink, f"Export omitted the {name}")
        missing = union_all(expected).difference(ink_coverage)
        from .plotter import line_parts

        gaps = line_parts(missing)
        longest = max((p.length for p in gaps), default=0)
        require(actual or longest <= max(0.65, minimum + 0.1), f"Export omitted the {name}")
        require(
            longest <= max(0.65, minimum + 0.1),
            f"Unexplained visible gap in {name}: {longest:.2f} mm",
        )
        report["boundaries"][name] = {
            "longest_unexplained_gap_mm": longest,
            "visible_length_mm": sum(line.length for line in actual),
        }
    return report
