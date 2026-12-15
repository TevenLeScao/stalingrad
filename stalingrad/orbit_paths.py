"""Traced orbit curves, weaving depth and closed railway frames."""

from __future__ import annotations

import json
import math
from bisect import bisect_right
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from shapely import STRtree
from shapely.geometry import LineString

from .geometry import Vec3
from .knotting import KnottingError, choose_weaving_orders, dominant_lobes, lobe_report
from .ribbon_geometry import RibbonFrame
from .three_body_phase import pin_snapshot_points

GUIDES = Path(__file__).resolve().parents[1] / "references" / "three_body" / "orbit_guides.json"
ROLL_PROFILE = GUIDES.with_name("roll_orientation.json")


def catmull(points: np.ndarray, u: float, derivative: int = 0) -> np.ndarray:
    n = len(points)
    t = u * n
    i = math.floor(t)
    f = t - i
    p0, p1, p2, p3 = (points[(i + j) % n] for j in (-1, 0, 1, 2))
    a, b, c = -p0 + p2, 2 * p0 - 5 * p1 + 4 * p2 - p3, -p0 + 3 * p1 - 3 * p2 + p3
    if derivative == 1:
        return (a + 2 * b * f + 3 * c * f * f) * 0.5 * n
    if derivative == 2:
        return (2 * b + 6 * c * f) * 0.5 * n * n
    return (2 * p1 + a * f + b * f * f + c * f * f * f) * 0.5


@dataclass(frozen=True)
class OrbitCrossing:
    a: int
    ua: float
    b: int
    ub: float


def reference_crossings(guides: list[np.ndarray]) -> list[OrbitCrossing]:
    segments, locations = [], []
    for orbit, points in enumerate(guides):
        for i in range(len(points)):
            segments.append(LineString((points[i], points[(i + 1) % len(points)])))
            locations.append((orbit, i))
    tree = STRtree(segments)
    result, seen = [], set()
    for i, line in enumerate(segments):
        a, ai = locations[i]
        for j in tree.query(line):
            j = int(j)
            if j <= i:
                continue
            b, bi = locations[j]
            if a == b and ((ai - bi) % len(guides[a]) in (0, 1, len(guides[a]) - 1)):
                continue
            point = line.intersection(segments[j])
            if point.geom_type != "Point":
                continue
            key = (a, b, round(point.x, 1), round(point.y, 1))
            if key in seen:
                continue
            seen.add(key)
            ua = (ai + line.project(point, normalized=True)) / len(guides[a])
            ub = (bi + segments[j].project(point, normalized=True)) / len(guides[b])
            result.append(OrbitCrossing(a, ua, b, ub))
    return result


def lift_profiles(
    guides: list[np.ndarray],
    clearance: float = 10,
    samples: int = 2048,
    *,
    promote_knotting=True,
    anchor_parameters=None,
    return_report=False,
    coordinate_scale=0.1,
):
    u = np.arange(samples) / samples
    profiles = [
        18 * np.sin(math.tau * u + 1.7 * i) + 9 * np.sin(3 * math.tau * u - 0.8 * i)
        for i in range(len(guides))
    ]
    crossings = reference_crossings(guides)
    signs = []
    for c in crossings:
        diff = float(catmull(profiles[c.a], c.ua) - catmull(profiles[c.b], c.ub))
        signs.append(1 if diff > 0 else -1)
    kernels = {}
    for c in crossings:
        for orbit, t in ((c.a, c.ua), (c.b, c.ub)):
            key = (orbit, t)
            if key not in kernels:
                d = np.abs((u - t + 0.5) % 1 - 0.5)
                kernels[key] = np.exp(-0.5 * (d / 0.014) ** 2)
    for iteration in range(180):
        worst = 0.0
        for c, sign in zip(crossings, signs):
            diff = float(catmull(profiles[c.a], c.ua) - catmull(profiles[c.b], c.ub))
            error = clearance - sign * diff
            worst = max(worst, error)
            if error > 1e-5:
                profiles[c.a] += kernels[(c.a, c.ua)] * sign * error * 0.53
                profiles[c.b] -= kernels[(c.b, c.ub)] * sign * error * 0.53
        if worst < 0.001:
            break
    report = {"reversed_crossings": [], "initially_uniform_lobes": 0}
    if promote_knotting:
        baseline = [p.copy() for p in profiles]
        lengths = [
            float(
                np.linalg.norm(np.diff(np.vstack((g, g[0])), axis=0), axis=1).sum()
                * coordinate_scale
            )
            for g in guides
        ]
        locations = [catmull(guides[c.a], c.ua) * coordinate_scale for c in crossings]
        costs = []
        for i, c in enumerate(crossings):
            distance = min(
                (
                    float(np.linalg.norm(locations[i] - p))
                    for j, p in enumerate(locations)
                    if i != j
                ),
                default=1000.0,
            )
            if anchor_parameters is None:
                train_distance = 1000
            else:
                train_distance = max(
                    abs((t - anchor_parameters[r] + 0.5) % 1 - 0.5) * lengths[r]
                    for r, t in ((c.a, c.ua), (c.b, c.ub))
                )
            delta = float(catmull(profiles[c.a], c.ua) - catmull(profiles[c.b], c.ub))
            costs.append(clearance + abs(delta) + 25 / (distance + 1) + 200 / (train_distance + 1))
        orders, changed, lobes, before = choose_weaving_orders(crossings, len(guides), signs, costs)
        report["initially_uniform_lobes"] = len(before)
        report["reversed_crossings"] = changed
        report["reversed_details"] = [
            {
                "crossing": i,
                "tracks": [crossings[i].a + 1, crossings[i].b + 1],
                "plan_position": locations[i].tolist(),
            }
            for i in changed
        ]
        # Compact C5 bumps change depth locally. Their support is zero across
        # the whole train footprint, preserving approved anchors and rail fits.
        compact = {}
        freedom = {}
        for c in crossings:
            for r, t in ((c.a, c.ua), (c.b, c.ub)):
                key = (r, t)
                if key in compact:
                    continue
                radius = min(0.12, 26 / lengths[r])
                d = np.abs((u - t + 0.5) % 1 - 0.5)
                kernel = np.where(
                    d < radius, ((1 + np.cos(np.minimum(d / radius, 1) * math.pi)) / 2) ** 3, 0.0
                )
                if anchor_parameters is not None:
                    distance_to_train = (
                        np.abs((u - anchor_parameters[r] + 0.5) % 1 - 0.5) * lengths[r]
                    )
                    interpolation_margin = 2 * lengths[r] / samples
                    x = np.clip((distance_to_train - 18 - interpolation_margin) / 10, 0, 1)
                    kernel *= x * x * x * (10 - 15 * x + 6 * x * x)
                    freedom[key] = abs((t - anchor_parameters[r] + 0.5) % 1 - 0.5) * lengths[r]
                else:
                    freedom[key] = 1000
                compact[key] = kernel
        for iteration in range(600):
            worst = 0.0
            for c, sign in zip(crossings, orders):
                delta = float(catmull(profiles[c.a], c.ua) - catmull(profiles[c.b], c.ub))
                error = clearance - sign * delta
                worst = max(worst, error)
                if error <= 1e-6:
                    continue
                choices = []
                for r, t, direction in ((c.a, c.ua, 1), (c.b, c.ub, -1)):
                    kernel = compact[(r, t)]
                    response = float(catmull(kernel, t))
                    if response > 1e-5:
                        choices.append(
                            (response > 0.999, freedom[(r, t)], r, t, direction, response)
                        )
                if not choices:
                    raise KnottingError(
                        "Required crossing change falls inside all protected train footprints"
                    )
                _, _, r, t, direction, response = max(choices)
                profiles[r] += compact[(r, t)] * (sign * direction * error / response)
            if worst < 0.001:
                break
        actual = [
            1 if float(catmull(profiles[c.a], c.ua) - catmull(profiles[c.b], c.ub)) > 0 else -1
            for c in crossings
        ]
        if dominant_lobes(lobes, actual) or worst >= 0.001:
            raise KnottingError("Smooth depth solve did not satisfy the weaving constraints")
        report["closed_returns_checked"] = len(lobes)
        report["uniformly_layered_lobes"] = 0
        report["lobes"] = lobe_report(lobes, actual)
        if anchor_parameters is not None:
            report["max_anchor_depth_change"] = max(
                abs(float(catmull(a, t) - catmull(b, t)))
                for a, b, t in zip(profiles, baseline, anchor_parameters)
            )
            report["protected_train_radius_in_plan"] = 18
    if return_report:
        return profiles, crossings, report
    return profiles, crossings


@dataclass
class OrbitRailway:
    guide: np.ndarray
    depth_profile: np.ndarray
    index: int = 0
    width: float = 5.2
    samples: int = 4096
    shape: str = "orbit"
    orientation_anchor: float = 0
    twist_turns: int = 1
    roll_controls: tuple[float, ...] = ()
    ink_roll_angle: float = 0.0
    ink_roll_region: tuple[float, float] = ()
    ink_roll_train_fade: float = 18.0
    plan_origin: tuple[float, float] = (1074.0, 980.0)
    plan_scale: float = 0.1
    plan_y_direction: int = -1
    _stations: list[float] = field(init=False, repr=False)
    _spatial_stations: list[float] = field(init=False, repr=False)
    _across: np.ndarray = field(init=False, repr=False)

    def __post_init__(self):
        if not all(math.isfinite(v) and v > 0 for v in (self.width, self.plan_scale)):
            raise ValueError("Railway width and coordinate scale must be positive and finite")
        if self.plan_y_direction not in (-1, 1):
            raise ValueError("Plan y direction must be +1 or -1")
        self._stations = [0.0]
        self._spatial_stations = [0.0]
        previous = self.center(0)
        for i in range(1, self.samples + 1):
            current = self.center(i / self.samples)
            d = current - previous
            # Measure bays and sleepers in the orbit's plan. Hidden changes in
            # depth must not bunch the visible track furniture together.
            self._stations.append(self._stations[-1] + math.hypot(d.x, d.z))
            self._spatial_stations.append(self._spatial_stations[-1] + math.sqrt(d.dot(d)))
            previous = current
        self._build_transport_frames()

    @property
    def length(self):
        return self._stations[-1]

    def parameter(self, station):
        lap = math.floor(station / self.length)
        s = station - lap * self.length
        i = min(self.samples - 1, max(0, bisect_right(self._stations, s) - 1))
        f = (s - self._stations[i]) / (self._stations[i + 1] - self._stations[i])
        return lap + (i + f) / self.samples

    def station_at_parameter(self, u):
        lap = math.floor(u)
        v = (u - lap) * self.samples
        i = min(self.samples - 1, int(math.floor(v)))
        return (
            lap * self.length
            + self._stations[i]
            + (v - i) * (self._stations[i + 1] - self._stations[i])
        )

    @property
    def spatial_length(self):
        return self._spatial_stations[-1]

    def spatial_at_parameter(self, u):
        lap = math.floor(u)
        v = (u - lap) * self.samples
        i = min(self.samples - 1, int(math.floor(v)))
        return (
            lap * self.spatial_length
            + self._spatial_stations[i]
            + (v - i) * (self._spatial_stations[i + 1] - self._spatial_stations[i])
        )

    def spatial_parameter(self, distance):
        lap = math.floor(distance / self.spatial_length)
        local = distance - lap * self.spatial_length
        i = min(self.samples - 1, max(0, bisect_right(self._spatial_stations, local) - 1))
        f = (local - self._spatial_stations[i]) / (
            self._spatial_stations[i + 1] - self._spatial_stations[i]
        )
        return lap + (i + f) / self.samples

    def spatial_frame(self, distance):
        return self.frame(self.station_at_parameter(self.spatial_parameter(distance)))

    def set_roll_controls(self, controls):
        values = tuple(float(v) for v in controls)
        if len(values) not in (0, 5) or not all(math.isfinite(v) for v in values):
            raise ValueError("Roll controls are phase, sin(1), cos(1), sin(2), cos(2) in radians")
        self.roll_controls = values
        if hasattr(self, "_train_layouts"):
            self._train_layouts.clear()

    def roll_angle(self, u):
        if not self.roll_controls and not self.ink_roll_angle:
            return 0.0
        phase, a, b, c, d = self.roll_controls or (0.0,) * 5
        q = self.spatial_at_parameter(u) / self.spatial_length
        angle = (
            phase
            + a * math.sin(math.tau * q)
            + b * math.cos(math.tau * q)
            + c * math.sin(2 * math.tau * q)
            + d * math.cos(2 * math.tau * q)
        )
        if self.ink_roll_angle:
            blend = 1.0
            if self.ink_roll_region:
                p = self.center(u)
                rx, rz = self.ink_roll_region
                radius = math.hypot(p.x / rx, p.z / rz)
                # Full face reversal in the knot; smooth shoulders outside it.
                blend = max(0.0, min(1.0, (1.35 - radius) / 0.6))
                blend = blend**3 * (10 - 15 * blend + 6 * blend * blend)
            anchor = self.spatial_at_parameter(self.snapshot_u)
            distance = abs(
                (q * self.spatial_length - anchor + self.spatial_length / 2) % self.spatial_length
                - self.spatial_length / 2
            )
            protect = max(0.0, min(1.0, (distance - 22) / self.ink_roll_train_fade))
            protect = protect**3 * (10 - 15 * protect + 6 * protect * protect)
            angle += self.ink_roll_angle * blend * protect
        return angle

    def set_ink_roll(self, angle, region=(), *, train_fade=18.0):
        if (
            not math.isfinite(angle)
            or not math.isfinite(train_fade)
            or train_fade <= 0
            or (
                region and (len(region) != 2 or not all(math.isfinite(v) and v > 0 for v in region))
            )
        ):
            raise ValueError(
                "Central banking needs a finite angle, positive train fade and valid optional region radii"
            )
        self.ink_roll_angle = float(angle)
        self.ink_roll_region = tuple(float(v) for v in region)
        self.ink_roll_train_fade = float(train_fade)
        if hasattr(self, "_train_layouts"):
            self._train_layouts.clear()

    def center(self, u):
        x, y = catmull(self.guide, u)
        depth = float(catmull(self.depth_profile, u))
        return Vec3(
            (float(x) - self.plan_origin[0]) / (1 / self.plan_scale),
            depth,
            self.plan_y_direction * (float(y) - self.plan_origin[1]) / (1 / self.plan_scale),
        )

    def _tangent(self, u):
        dx, dy = catmull(self.guide, u, 1)
        depth = float(catmull(self.depth_profile, u, 1))
        return Vec3(
            float(dx) / (1 / self.plan_scale),
            depth,
            self.plan_y_direction * float(dy) / (1 / self.plan_scale),
        ).unit()

    def _legacy_across(self, u):
        tangent = self._tangent(u)
        planar = Vec3(-tangent.z, 0, tangent.x).unit()
        binormal = tangent.cross(planar).unit()
        phase = 0.25 + 1.4 * self.index
        roll = math.pi * u + phase + 0.2 * math.sin(2 * math.tau * u + phase)
        return planar * math.cos(roll) + binormal * math.sin(roll)

    @staticmethod
    def _rotate(v, axis, angle):
        c, s = math.cos(angle), math.sin(angle)
        return v * c + axis.cross(v) * s + axis * (axis.dot(v) * (1 - c))

    def _build_transport_frames(self):
        """Minimum-rotation transport, seam correction, and one full turn."""
        tangents = [self._tangent(i / self.samples) for i in range(self.samples + 1)]
        across = [self._legacy_across(0)]
        for a, b in zip(tangents, tangents[1:]):
            cosine = a.dot(b)
            if cosine < -0.99:
                raise ValueError("Track tangent reverses inside one frame sample")
            axis = a.cross(b)
            v = across[-1]
            v = v + axis.cross(v) + axis.cross(axis.cross(v)) * (1 / (1 + cosine))
            across.append((v - b * v.dot(b)).unit())
        start, end = across[0], across[-1]
        holonomy = math.atan2(tangents[0].dot(start.cross(end)), start.dot(end))
        corrected = [
            self._rotate(w, t, -holonomy * s / self.spatial_length)
            for w, t, s in zip(across, tangents, self._spatial_stations)
        ]
        arrays = np.array([[v.x, v.y, v.z] for v in corrected[:-1]])
        u = self.orientation_anchor
        tangent = self._tangent(u)
        b = catmull(arrays, u)
        base = Vec3(*map(float, b))
        base = (base - tangent * base.dot(tangent)).unit()
        target = self._legacy_across(u)
        angle = math.atan2(tangent.dot(base.cross(target)), base.dot(target))
        phase = (
            angle - math.tau * self.twist_turns * self.spatial_at_parameter(u) / self.spatial_length
        )
        values = [
            self._rotate(w, t, phase + math.tau * self.twist_turns * s / self.spatial_length)
            for w, t, s in zip(corrected, tangents, self._spatial_stations)
        ]
        self._across = np.array([[v.x, v.y, v.z] for v in values[:-1]])
        # Pin the approved train orientation as well as its physical anchor.
        for _ in range(2):
            b = catmull(self._across, u)
            v = Vec3(*map(float, b))
            v = (v - tangent * v.dot(tangent)).unit()
            correction = math.atan2(tangent.dot(v.cross(target)), v.dot(target))
            self._across = np.array(
                [
                    [q.x, q.y, q.z]
                    for q in (
                        self._rotate(Vec3(*map(float, w)), t, correction)
                        for w, t in zip(self._across, tangents)
                    )
                ]
            )

    def frame(self, station):
        u = self.parameter(station)
        tangent = self._tangent(u)
        w = catmull(self._across, u)
        across = Vec3(*map(float, w))
        across = (across - tangent * across.dot(tangent)).unit()
        if self.roll_controls or self.ink_roll_angle:
            angle = self.roll_angle(u)
            normal = tangent.cross(across).unit()
            across = (across * math.cos(angle) + normal * math.sin(angle)).unit()
        return RibbonFrame(self.center(u), tangent, across, tangent.cross(across).unit())

    def width_at(self, station):
        return self.width

    def point(self, station, offset=0, z=0):
        return self.frame(station).point(offset, z)


def load_orbits(width=5.2, *, optimized=True):
    data = json.loads(GUIDES.read_text())
    guides = []
    for route in data["routes"]:
        points = np.array(route["points"], dtype=float)
        frequency = np.fft.rfftfreq(len(points)) * len(points)
        gaussian = np.exp(-0.5 * (frequency / 48) ** 2)
        points = np.fft.irfft(
            np.fft.rfft(points, axis=0) * gaussian[:, None], n=len(points), axis=0
        )
        guides.append(points)
    snapshot = pin_snapshot_points(guides)
    depths, crossings, knotting = lift_profiles(
        guides, anchor_parameters=[r["curve_u"] for r in snapshot["routes"]], return_report=True
    )
    railways = [
        OrbitRailway(g, d, index=i, width=width, orientation_anchor=route["curve_u"])
        for i, (g, d, route) in enumerate(zip(guides, depths, snapshot["routes"]))
    ]
    for r, route in zip(railways, snapshot["routes"]):
        r.snapshot_u = route["curve_u"]
        r.snapshot_body = route["body_index"]
        r.metro_side = route["normal_side"]
        r.knotting_report = knotting
    if optimized and ROLL_PROFILE.exists():
        profile = json.loads(ROLL_PROFILE.read_text())
        for r, controls in zip(railways, profile["controls"]):
            r.set_roll_controls(controls)
        for r, length in zip(railways, profile.get("coach_lengths", [])):
            r.orientation_coach_length = float(length)
        for r, parameters in zip(railways, profile.get("support_parameters", [])):
            r.orientation_support_parameters = tuple(float(u) for u in parameters)
            r.orientation_support_bay = float(profile.get("support_bay", 7.5))
    return railways, crossings
