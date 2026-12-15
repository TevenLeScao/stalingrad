"""Prepare a canal plan, then decorate and validate it without solving it again."""

import copy
import math
from dataclasses import dataclass, replace

import numpy as np
from shapely import STRtree
from shapely.geometry import LineString, Point

from .canal_depth import ITINERARY as ITINERARY
from .canal_depth import AbsoluteDepth, SplineDepth, solve_middle_depth
from .canal_geometry import CanalMesh
from .canal_junctions import polygons, records
from .canal_layout import CanalLayout
from .canal_profile import CanalDetailOptions, CanalProfile
from .canal_profile import MiddleCanalPath as MiddleCanalPath
from .canal_rules import ORIGINAL_CROSSINGS


def audit_separation(reference, canal, shell_only=False):
    """Test actual intersecting surfaces, not only their centreline samples."""
    other = records(
        [
            p
            for m in reference.tracks + reference.trains
            if m.railway_index in (0, 1)
            for p in m.primitives
            if ("visibility geometry" in p.owner or "metro train" in p.owner)
        ]
    )
    tree = STRtree([r.polygon for r in other])
    own = records(
        [
            p
            for p in canal.primitives
            if p.fill and (not shell_only or getattr(p, "canal_shell", False))
        ]
    )
    checked = 0
    bad = []
    minimum = math.inf
    for r in own:
        for index in tree.query(r.polygon):
            q = other[int(index)]
            overlap = r.polygon.intersection(q.polygon)
            if overlap.area < 1e-8:
                continue
            da, db, dc = (a - b for a, b in zip(r.plane, q.plane))
            delta = [
                da * x + db * z + dc for poly in polygons(overlap) for x, z in poly.exterior.coords
            ]
            if not delta:
                continue
            gap = max(min(delta), -max(delta))
            checked += 1
            minimum = min(minimum, gap)
            if gap < 0.15:
                bad.append((gap, r.stations))
    return {
        "checks_passed": not bad,
        "surface_pairs_checked": checked,
        "minimum_surface_clearance": float(minimum),
        "conflicts": [(float(g), tuple(s)) for g, s in bad[:12]],
    }


def audit_members(reference, canal):
    """Check actual sparse iron members rather than a hypothetical bounding box."""
    from .plotter import line_parts

    water = records([p for p in canal.primitives if p.fill])
    tree = STRtree([r.polygon for r in water])
    count = 0
    minimum = math.inf
    for mesh in reference.tracks:
        if mesh.railway_index not in (0, 1):
            continue
        for p in mesh.primitives:
            if p.fill or not p.stroke or "simple iron columns" in p.owner:
                continue
            for a, b in zip(p.points, p.points[1:]):
                line = LineString([(a.x, a.z), (b.x, b.z)])
                if line.length < 1e-9:
                    continue
                for index in tree.query(line):
                    r = water[int(index)]
                    pa, pb, pc = r.plane
                    for part in line_parts(line.intersection(r.polygon)):
                        values = []
                        for x, z in (part.coords[0], part.coords[-1]):
                            t = line.project(Point(x, z)) / line.length
                            values.append(pa * x + pb * z + pc - (a.y + (b.y - a.y) * t))
                        gap = max(min(values), -max(values))
                        if gap < 0.12:
                            raise ValueError(
                                f"An iron member intersects the canal: {p.owner}, "
                                f"stations {r.stations}, clearance {gap:.3f}"
                            )
                        minimum = min(minimum, gap)
                        count += 1
    return {
        "checks_passed": True,
        "member_intersections_checked": count,
        "minimum_member_clearance": float(minimum),
    }


@dataclass
class CanalPlan:
    path: MiddleCanalPath
    depth: SplineDepth
    layout: CanalLayout
    report: dict
    ribbon: CanalMesh | None = None


class InvalidCachedDepth(ValueError):
    pass


def prepare_fixed_itinerary(
    reference,
    *,
    profile=CanalProfile(),
    details=CanalDetailOptions(),
    depth_data=None,
    itinerary=None,
    member_margin=None,
    rules=ORIGINAL_CROSSINGS,
):
    from .canal_geometry import CanalPath
    from .canal_junctions import JunctionDepth
    from .canal_layout import detail_layout

    path = MiddleCanalPath(reference.railways[2], profile=profile)
    # Compatibility arguments are normalized into one explicit rule object.
    if itinerary is not None:
        rules = replace(rules, stops=tuple(itinerary), expand_arena=True)
    if member_margin is not None:
        rules = replace(rules, member_margin=member_margin)
    path.crossing_rules = rules
    path.lock_phases = details.lock_phases
    path.detail_options = details
    path.depth_profile = AbsoluteDepth(
        path.source, JunctionDepth(path.length, [(0, path.length, 0)])
    )
    if depth_data is None:
        depth, report = solve_middle_depth(path, reference)
    else:
        try:
            values = np.asarray(depth_data["values"], dtype=float)
            report = depth_data["report"]
            stops = [(r["stop"], r["phase"], r["mode"]) for r in report["itinerary"]]
            if (
                values.shape != (4096,)
                or not np.isfinite(values).all()
                or not math.isfinite(depth_data["length"])
                or abs(depth_data["length"] - path.length) > 1e-7
                or report["samples"] != 4096
                or stops != [(s.number, s.phase, s.mode) for s in rules.stops]
                or report.get(
                    "crossing_rules", rules.signature() if rules == ORIGINAL_CROSSINGS else None
                )
                != rules.signature()
            ):
                raise ValueError("Depth data does not match the canal")
        except (KeyError, TypeError, ValueError) as error:
            raise InvalidCachedDepth("Cached depth does not match the canal plan") from error
        depth = SplineDepth(values, path.length)
        report = copy.deepcopy(report)
    report["crossing_rules"] = rules.signature()
    path.depth_profile = AbsoluteDepth(path.source, depth)
    layout = detail_layout(CanalPath(path.source), reference, 2)
    return CanalPlan(path, depth, layout, report)


def assemble_fixed_itinerary(reference, plan, *, details=CanalDetailOptions()):
    from .canal_checks import audit_canal
    from .canal_scene import CanalScene, assemble_canal
    from .svg import View

    path = plan.path
    if details.lock_phases != path.lock_phases:
        raise ValueError("Prepare a new canal plan when lock positions change")
    canal = assemble_canal(
        path,
        plan.layout,
        lock_stations=[phase * path.length for phase in details.lock_phases],
        level_lock_stations=[phase * path.length for phase in details.level_lock_phases],
        water_lean=details.water_lean,
        lock_lean=details.lock_lean,
        boat_scale=details.boat_scale,
        boat_outside=details.boat_outside,
        boat_phase=details.boat_phase,
        boat_from_below=details.boat_from_below,
        head_pools=details.head_pools,
        base=plan.ribbon,
    )
    separation = audit_separation(reference, canal)
    if not separation["checks_passed"]:
        raise ValueError("The fixed middle itinerary intersects a metro surface")
    members = audit_members(reference, canal)
    view = View("LE CANAL / DEUX ECLUSES", reference.view.camera)
    report = copy.deepcopy(plan.report)
    for stop in report["itinerary"]:
        stop["canal_depth"] = plan.depth.value(stop["phase"] * path.length)
    reports = {
        "reference_metro_audit": reference.reports["invariant_report"],
        "canal_geometry_report": audit_canal(canal, view.camera),
        "canal_crossing_report": separation,
        "canal_member_report": members,
        "canal_junction_report": report,
    }
    if hasattr(reference, "depth_spacing_report"):
        reports["depth_spacing_report"] = reference.depth_spacing_report
    meshes = [m for m in reference.tracks + reference.trains if m.railway_index != 2] + [canal]
    return CanalScene(reference, canal, meshes, view, reference.page, reference.options, reports, 3)
