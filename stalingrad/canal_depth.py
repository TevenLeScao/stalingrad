"""Find a continuous depth corridor independently of scene decoration and export."""

import math

import numpy as np
from shapely import STRtree
from shapely.geometry import LineString, MultiPoint, Point, Polygon

from .canal_geometry import CanalMesh, CanalPath, periodic_bspline
from .canal_junctions import polygons, records
from .canal_rules import ITINERARY as ITINERARY
from .canal_rules import ORIGINAL_CROSSINGS
from .canal_rules import Stop as Stop


def in_window(phase, start, end):
    return start <= phase <= end if start <= end else phase >= start or phase <= end


class AbsoluteDepth:
    def __init__(self, source, profile):
        self.source, self.profile = source, profile

    def value(self, s):
        return self.profile.value(s) - self.source.frame(s).origin.y

    def derivative(self, s):
        h = 0.002
        original = (self.source.frame(s + h).origin.y - self.source.frame(s - h).origin.y) / (2 * h)
        return self.profile.derivative(s) - original


class SplineDepth:
    def __init__(self, values, length):
        self.values = values
        self.length = length

    def value(self, s):
        return float(periodic_bspline(self.values, s / self.length))

    def derivative(self, s):
        return float(periodic_bspline(self.values, s / self.length, True) / self.length)


def merge_intervals(intervals):
    merged = []
    for a, b in sorted(intervals):
        if merged and a <= merged[-1][1] + 1e-5:
            merged[-1] = (merged[-1][0], max(b, merged[-1][1]))
        else:
            merged.append((a, b))
    return merged


def iron_segments(reference):
    """Actual bridge members below and beside the opaque metro decks."""
    segments = []
    for mesh in reference.tracks:
        if mesh.railway_index not in (0, 1):
            continue
        for primitive in mesh.primitives:
            if primitive.fill or not primitive.stroke or "simple iron columns" in primitive.owner:
                continue
            for a, b in zip(primitive.points, primitive.points[1:]):
                line = LineString([(a.x, a.z), (b.x, b.z)])
                if line.length > 1e-9:
                    segments.append((a, b, line))
    return segments


def feasible_bands(path, reference, samples=4096, margin=None):
    from .plotter import line_parts

    if margin is None:
        margin = getattr(getattr(path, "profile", None), "clearance_margin", 0.6)
    rules = getattr(path, "crossing_rules", ORIGINAL_CROSSINGS)
    itinerary = rules.stops
    member_margin = rules.member_margin
    faces = getattr(path, "face_signs", (1,))
    arena = rules.arena_depth * max(1, getattr(reference, "depth_scale", 1))
    if rules.expand_arena:
        arena += max(
            abs(p.y)
            for mesh in reference.tracks + reference.trains
            for primitive in mesh.primitives
            for p in primitive.points
        )

    items = records(
        [
            p
            for m in reference.tracks + reference.trains
            if m.railway_index in (0, 1)
            for p in m.primitives
            if ("visibility geometry" in p.owner or "metro train" in p.owner)
        ]
    )
    tree = STRtree([r.polygon for r in items])
    members = iron_segments(reference)
    member_tree = STRtree([line for _, _, line in members])
    # The basin annex has one rigid carrier; constrain that carrier as a whole.
    from .canal_details import CanalHeadPools, Chart
    from .canal_layout import detail_layout

    layout = detail_layout(CanalPath(path.source), reference, 2)
    head = layout.head
    scale = layout.head_scale
    side = layout.inward_side(path)
    shift = side * (path.width_at(head) / 2 + 0.25 - 5.1 * scale)
    annex = CanalMesh(path)
    if getattr(path.detail_options, "head_pools", True):
        for face in faces:
            CanalHeadPools().build(
                annex, Chart(path, head, side=side, scale=scale, shift=shift, rigid=True, face=face)
            )
    annex_ceiling = arena
    for r in records(annex.primitives):
        for index in tree.query(r.polygon):
            other = items[int(index)]
            overlap = r.polygon.intersection(other.polygon)
            da, db, dc = (a - b for a, b in zip(other.plane, r.plane))
            values = [da * x + db * z + dc for p in polygons(overlap) for x, z in p.exterior.coords]
            if values:
                annex_ceiling = min(annex_ceiling, min(values) - 1.0)
        for index in member_tree.query(r.polygon):
            a, b, line = members[int(index)]
            pa, pb, pc = r.plane
            values = [
                a.y + (b.y - a.y) * line.project(Point(x, z)) / line.length - (pa * x + pb * z + pc)
                for part in line_parts(line.intersection(r.polygon))
                for x, z in (part.coords[0], part.coords[-1])
            ]
            if values:
                annex_ceiling = min(annex_ceiling, min(values) - 1.0)
    middle_limits = {}
    for anchor in rules.anchors:
        number = anchor.stop
        x, z = anchor.position

        def score(crossing):
            if (crossing.a, crossing.b) != anchor.tracks:
                return math.inf
            p = reference.railways[crossing.a].center(crossing.ua)
            return (p.x - x) ** 2 + (p.z - z) ** 2

        cross = min(reference.crossings, key=score)
        a = reference.railways[cross.a].center(cross.ua).y
        b = reference.railways[cross.b].center(cross.ub).y
        middle_limits[number] = (min(a, b), max(a, b))
    bands = []
    layers = []
    step = path.length / samples
    for i in range(samples):
        s = i * step
        f0, f1 = path.frame(s - step / 2), path.frame(s + step / 2)
        w0, w1 = path.width_at(s - step / 2) / 2, path.width_at(s + step / 2) / 2
        points = [f0.point(-w0), f1.point(-w1), f1.point(w1), f0.point(w0)]
        if len(faces) == 2:
            points = [
                f.point(side * w, face * path.style.quay_height)
                for f, w in ((f0, w0), (f1, w1))
                for side in (-1, 1)
                for face in faces
            ]
            region = MultiPoint([(p.x, p.z) for p in points]).convex_hull
        else:
            region = Polygon([(p.x, p.z) for p in points])
        if not region.is_valid:
            region = region.buffer(0)
        feature_height = getattr(path, "structure_height_at", lambda _: path.style.quay_height)
        residuals = [
            side * w * f.across.y + height * f.normal.y
            for f, w, station in ((f0, w0, s - step / 2), (f1, w1, s + step / 2))
            for side in (-1, 1)
            for height in (
                (-feature_height(station), feature_height(station))
                if len(faces) == 2
                else (0, feature_height(station))
            )
        ]
        residual_low, residual_high = min(residuals), max(residuals)
        forbidden = []
        for index in tree.query(region):
            record = items[int(index)]
            overlap = record.polygon.intersection(region)
            a, b, c = record.plane
            depths = [
                a * x + b * z + c for poly in polygons(overlap) for x, z in poly.exterior.coords
            ]
            if depths:
                padding = margin + (0 if getattr(path, "in_twist", lambda _: False)(s) else 0.6)
                forbidden.append(
                    (
                        min(depths) - residual_high - padding,
                        max(depths) - residual_low + padding,
                    )
                )
        surface_layers = len(merge_intervals(forbidden))
        # Include real girders in the same layer choice as their decks. A
        # widened bank can reach these even when every opaque surface clears.
        frame = path.frame(s)
        across_plan_squared = frame.across.x**2 + frame.across.z**2
        for index in member_tree.query(region):
            a, b, line = members[int(index)]
            lower, upper = [], []
            for part in line_parts(line.intersection(region)):
                for x, z in (part.coords[0], part.coords[-1]):
                    depth = a.y + (b.y - a.y) * line.project(Point(x, z)) / line.length
                    if getattr(path, "in_twist", lambda _: False)(s):
                        lower.append(depth - residual_high - member_margin)
                        upper.append(depth - residual_low + member_margin)
                        continue
                    lateral = (
                        (x - frame.origin.x) * frame.across.x
                        + (z - frame.origin.z) * frame.across.z
                    ) / across_plan_squared
                    residual = lateral * frame.across.y
                    quay = (
                        path.style.quay_height
                        * (abs(frame.normal.y) if len(faces) == 2 else frame.normal.y)
                        if abs(lateral) >= path.water_width_at(s) / 2
                        else 0.0
                    )
                    lower.append(depth - residual - quay - member_margin)
                    upper.append(
                        depth - residual + (quay if len(faces) == 2 else 0) + member_margin
                    )
            if lower:
                forbidden.append((min(lower), max(upper)))
        merged = merge_intervals(forbidden)
        intervals = []
        cursor = -arena
        for a, b in merged:
            if a > cursor + 0.05:
                intervals.append((cursor, a))
            cursor = max(cursor, b)
        if cursor < arena:
            intervals.append((cursor, arena))
        mode = next(
            (stop.mode for stop in itinerary if in_window(i / samples, stop.start, stop.end)), None
        )
        if merged and mode == "outside":
            intervals = [intervals[0], intervals[-1]] if len(intervals) > 1 else intervals
        if merged and mode == "over":
            intervals = intervals[-1:]
        elif merged and mode == "under":
            intervals = intervals[:1]
        elif surface_layers >= 2 and mode == "middle":
            intervals = [p for p in intervals if p[0] > -arena + 1 and p[1] < arena - 1]
        for stop in itinerary:
            if stop.mode == "middle" and in_window(i / samples, stop.start, stop.end):
                low, high = middle_limits[stop.number]
                low = low - residual_low + margin
                high = high - residual_high - margin
                intervals = [
                    (max(a, low), min(b, high))
                    for a, b in intervals
                    if min(b, high) > max(a, low) + 0.05
                ]
        if abs((s - head + path.length / 2) % path.length - path.length / 2) < 1.5:
            intervals = [
                (a, min(b, annex_ceiling)) for a, b in intervals if min(b, annex_ceiling) > a + 0.05
            ]
        bands.append(intervals)
        layers.append(surface_layers)
    return bands, layers


def solve_middle_depth(path, reference, samples=4096):
    bands, layers = feasible_bands(path, reference, samples)
    if any(not b for b in bands):
        missing = [i / samples for i, b in enumerate(bands) if not b]
        raise ValueError(f"No middle layer at phases {missing[:8]}")
    start = max(range(samples), key=lambda i: path.source.frame(path.length * i / samples).origin.z)
    ordered = bands[start:] + bands[:start]
    costs = [np.array([abs((a + b) / 2) * 0.0001 for a, b in ordered[0]])]
    back = []
    for i in range(1, samples):
        previous, current = ordered[i - 1], ordered[i]
        values = np.full(len(current), math.inf)
        parents = np.full(len(current), -1, dtype=int)
        for j, (a, b) in enumerate(current):
            center = max(a + 0.15, min(b - 0.15, 0.0))
            for k, (c, d) in enumerate(previous):
                if min(b, d) < max(a, c):
                    continue
                old = max(c + 0.15, min(d - 0.15, 0.0))
                value = costs[-1][k] + (center - old) ** 2 * 0.01
                if value < values[j]:
                    values[j], parents[j] = value, k
        if not np.isfinite(values).any():
            raise ValueError(
                f"Itinerary cannot continue at phase {(start + i) % samples / samples:.4f}"
            )
        costs.append(values)
        back.append(parents)
    index = int(np.argmin(costs[-1]))
    selected = [index]
    for parents in reversed(back):
        index = int(parents[index])
        selected.append(index)
    selected.reverse()
    bounds = np.array([ordered[i][j] for i, j in enumerate(selected)])
    bounds = np.roll(bounds, start, axis=0)
    # Protect both the spline support and the larger faceted export cells.
    # Otherwise an interpolated face can cut a girder between safe samples.
    radius = max(2, math.ceil(path.style.step * samples / path.length) + 2)
    support = range(-radius, radius + 1)
    low = np.maximum.reduce([np.roll(bounds[:, 0], k) for k in support]) + 0.1
    high = np.minimum.reduce([np.roll(bounds[:, 1], k) for k in support]) - 0.1
    if np.any(low > high):
        phases = (np.flatnonzero(low > high)[:8] / samples).tolist()
        raise ValueError(f"The middle corridor is too narrow for a smooth depth curve at {phases}")
    values = np.clip(np.zeros(samples), low, high)
    for _ in range(1800):
        values = np.clip(
            0.4 * values + 0.3 * np.roll(values, 1) + 0.3 * np.roll(values, -1), low, high
        )
    # A short flat plateau removes the inherited station-speed discrepancy at
    # the geometric seam without relaxing endpoint or tangent closure.
    seam = np.r_[np.arange(0, 10), np.arange(samples - 10, samples)]
    plateau = max(low[seam]) + 0.2
    if plateau > min(high[seam]):
        raise ValueError("No closed depth plateau at the itinerary seam")
    values[seam] = plateau
    return SplineDepth(values, path.length), {
        "samples": samples,
        "multiple_layer_samples": int(sum(n >= 2 for n in layers)),
        "itinerary": [
            {"stop": s.number, "phase": s.phase, "mode": s.mode, "description": s.description}
            for s in getattr(path, "crossing_rules", ORIGINAL_CROSSINGS).stops
        ],
    }
