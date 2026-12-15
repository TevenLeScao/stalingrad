"""Named strand occurrences and one consistent order for the central knot."""

import math
from dataclasses import dataclass, replace

import numpy as np


@dataclass(frozen=True)
class KnotStrand:
    name: str
    track: int
    start: float
    end: float

    def contains(self, parameter):
        return self.start <= parameter % 1 <= self.end


@dataclass(frozen=True)
class ThreeWayGroup:
    name: str
    top_to_bottom: tuple[str, ...]
    links: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class KnotConnection:
    name: str
    track: int
    start: float
    end: float
    source: str
    target: str

    def contains(self, parameter):
        u = parameter % 1
        if u < self.start:
            u += 1
        return self.start < u < self.end


@dataclass(frozen=True)
class KnotJunction:
    strands: tuple[KnotStrand, ...]
    top_to_bottom: tuple[str, ...]
    groups: tuple[ThreeWayGroup, ...]
    depth_spacing: float = 80.0
    blend_length: float = 4.0

    def __post_init__(self):
        names = [s.name for s in self.strands]
        if (
            len(set(names)) != len(names)
            or set(names) != set(self.top_to_bottom)
            or len(names) != len(self.top_to_bottom)
        ):
            raise ValueError("Every junction strand must have exactly one layer rank")
        for strand in self.strands:
            if strand.track not in (0, 1) or not 0 <= strand.start < strand.end <= 1:
                raise ValueError("Junction strand intervals must be valid metro carrier ranges")
            for other in self.strands:
                if (
                    strand is not other
                    and strand.track == other.track
                    and max(strand.start, other.start) < min(strand.end, other.end)
                ):
                    raise ValueError(
                        "Occurrences of the same track must have distinct carrier ranges"
                    )
        ranks = {name: i for i, name in enumerate(self.top_to_bottom)}
        if len({g.name for g in self.groups}) != len(self.groups):
            raise ValueError("Junction group names must be unique")
        for group in self.groups:
            if len(set(group.top_to_bottom)) != len(group.top_to_bottom) or any(
                name not in ranks for name in group.top_to_bottom
            ):
                raise ValueError("Three-way groups must refer to distinct named strands")
            for source, target in group.links:
                if source not in group.top_to_bottom or target not in group.top_to_bottom:
                    raise ValueError("Junction links must join members of their local group")
                a = next(s for s in self.strands if s.name == source)
                b = next(s for s in self.strands if s.name == target)
                if a.track != b.track or a.end >= b.start:
                    raise ValueError("Junction links must follow distinct ranges of one carrier")
                if any(
                    s.track == a.track
                    and s not in (a, b)
                    and max(a.end, s.start) < min(b.start, s.end)
                    for s in self.strands
                ):
                    raise ValueError("A junction link passes through another strand occurrence")
            if list(group.top_to_bottom) != sorted(group.top_to_bottom, key=ranks.get):
                raise ValueError("A three-way group contradicts the junction layer order")
        if not all(math.isfinite(v) and v > 0 for v in (self.depth_spacing, self.blend_length)):
            raise ValueError("Junction depth spacing and blends must be positive")

    def with_order(self, order):
        """Edit one order; derive every local three-way order from it."""
        order = tuple(order)
        if set(order) != {s.name for s in self.strands} or len(order) != len(self.strands):
            raise ValueError("Every junction strand must occur exactly once in the new order")
        groups = tuple(
            replace(g, top_to_bottom=tuple(sorted(g.top_to_bottom, key=order.index)))
            for g in self.groups
        )
        return replace(self, top_to_bottom=order, groups=groups)

    def connections(self):
        result = []
        seen = set()
        by_name = {s.name: s for s in self.strands}
        for group in self.groups:
            for i, (source, target) in enumerate(group.links):
                if (source, target) in seen:
                    continue
                seen.add((source, target))
                a, b = by_name[source], by_name[target]
                result.append(
                    KnotConnection(
                        f"connection {source} to {target}", a.track, a.end, b.start, source, target
                    )
                )
        return tuple(result)

    def connection(self, track, parameter):
        return next(
            (c for c in self.connections() if c.track == track and c.contains(parameter)), None
        )

    def occurrence(self, track, parameter):
        return next((s for s in self.strands if s.track == track and s.contains(parameter)), None)

    def rank(self, strand):
        return self.top_to_bottom.index(strand.name)

    def crossing_sign(self, crossing):
        a = self.occurrence(crossing.a, crossing.ua)
        b = self.occurrence(crossing.b, crossing.ub)
        if a is None or b is None or a == b:
            return None
        return 1 if self.rank(a) < self.rank(b) else -1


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


def junction_depths(reference, junction, samples=2048):
    """Set whole strand bands together, with smooth original-depth approaches."""
    u = np.arange(samples) / samples
    shifts = [np.zeros(samples), np.zeros(samples)]
    for strand in junction.strands:
        railway = reference.railways[strand.track]
        original = np.array([railway.center(float(t)).y for t in u])
        distance = np.maximum(np.maximum(strand.start - u, u - strand.end), 0) * railway.length
        t = np.clip(1 - distance / junction.blend_length, 0, 1)
        weight = t**3 * (10 - 15 * t + 6 * t * t)
        target = ((len(junction.strands) - 1) / 2 - junction.rank(strand)) * junction.depth_spacing
        anchor = railway.snapshot_u
        unwrapped = anchor + (u - anchor + 0.5) % 1 - 0.5
        protected = np.zeros(samples, dtype=bool)
        for train in reference.trains:
            if train.railway_index != strand.track:
                continue
            bounds = [
                railway.spatial_parameter(pose.spatial_station + side * pose.length / 2)
                for pose in train.car_poses
                for side in (-1, 1)
            ]
            bounds = [anchor + (v - anchor + 0.5) % 1 - 0.5 for v in bounds]
            if bounds:
                margin = 2 / railway.length
                protected |= (unwrapped >= min(bounds) - margin) & (
                    unwrapped <= max(bounds) + margin
                )
        if np.any(weight[protected] > 1e-8):
            raise ValueError("Junction depth bands would move an approved train footprint")
        shifts[strand.track] += weight * (target - original)
    for connection in junction.connections():
        railway = reference.railways[connection.track]
        mask = (u > connection.start) & (u < connection.end)
        if not np.any(mask):
            continue
        start = railway.station_at_parameter(connection.start)
        end = railway.station_at_parameter(connection.end)
        stations = np.array([railway.station_at_parameter(float(t)) for t in u[mask]])
        t = np.clip((stations - start) / (end - start), 0, 1)
        weight = t**3 * (10 - 15 * t + 6 * t * t)
        source_rank = junction.top_to_bottom.index(connection.source)
        target_rank = junction.top_to_bottom.index(connection.target)
        source_depth = ((len(junction.strands) - 1) / 2 - source_rank) * junction.depth_spacing
        target_depth = ((len(junction.strands) - 1) / 2 - target_rank) * junction.depth_spacing
        original = np.array([railway.center(float(t)).y for t in u[mask]])
        anchor = railway.snapshot_u
        protected = np.zeros(samples, dtype=bool)
        unwrapped = anchor + (u - anchor + 0.5) % 1 - 0.5
        for train in reference.trains:
            if train.railway_index != connection.track:
                continue
            bounds = [
                railway.spatial_parameter(pose.spatial_station + side * pose.length / 2)
                for pose in train.car_poses
                for side in (-1, 1)
            ]
            bounds = [anchor + (v - anchor + 0.5) % 1 - 0.5 for v in bounds]
            if bounds:
                protected |= (unwrapped >= min(bounds) - 2 / railway.length) & (
                    unwrapped <= max(bounds) + 2 / railway.length
                )
        if np.any(protected & mask):
            raise ValueError("A junction connection would move an approved train footprint")
        shifts[connection.track][mask] = (
            (1 - weight) * source_depth + weight * target_depth - original
        )
    return shifts


def audit_junction_orders(reference, junction):
    rows = []
    for crossing in reference.crossings:
        sign = junction.crossing_sign(crossing)
        if sign is None:
            continue
        a = reference.railways[crossing.a].center(crossing.ua)
        b = reference.railways[crossing.b].center(crossing.ub)
        rows.append(
            dict(
                tracks=(crossing.a, crossing.b),
                parameters=(crossing.ua, crossing.ub),
                gap=sign * (a.y - b.y),
            )
        )
    return dict(
        checks_passed=bool(rows) and all(r["gap"] > 0 for r in rows),
        top_to_bottom=junction.top_to_bottom,
        three_way_groups=[
            dict(name=g.name, top_to_bottom=g.top_to_bottom) for g in junction.groups
        ],
        crossings=rows,
    )


def validate_junction_coverage(reference, junction):
    """A junction may not silently omit one side of a neighbouring crossing."""
    registered = 0
    outside = 0
    for crossing in reference.crossings:
        if crossing.a > 1 or crossing.b > 1:
            continue
        a = junction.occurrence(crossing.a, crossing.ua)
        b = junction.occurrence(crossing.b, crossing.ub)
        if junction.connection(crossing.a, crossing.ua) or junction.connection(
            crossing.b, crossing.ub
        ):
            raise ValueError(
                "A junction connection contains a crossing; split it into named occurrences"
            )
        if (a is None) != (b is None):
            raise ValueError("Junction scope omits a neighbouring crossing strand")
        if a is None:
            outside += 1
        elif a == b:
            raise ValueError("A self-crossing must use distinct junction strand occurrences")
        else:
            registered += 1
    return dict(
        checks_passed=True,
        registered_crossings=registered,
        outside_crossings=outside,
        connections=len(junction.connections()),
    )
