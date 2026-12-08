"""Rigid coaches fitted to spatial rail contacts, with bounded articulation."""

import math
from dataclasses import dataclass

from .geometry import Vec3


class TrainFitError(ValueError):
    pass


@dataclass(frozen=True)
class CarPose:
    spatial_station: float
    origin: Vec3
    tangent: Vec3
    across: Vec3
    normal: Vec3
    wheel_stations: tuple[float, float]
    wheel_centers: tuple[Vec3, Vec3]
    length: float
    wheelbase: float

    def transform(self, p):
        return self.origin + self.tangent * p.x + self.across * p.y + self.normal * p.z


def fit_car(railway, spatial_station, length, normal_side, gauge=1.8):
    wheelbase = length * 0.61

    def contacts(span):
        a = railway.spatial_frame(spatial_station - span / 2)
        b = railway.spatial_frame(spatial_station + span / 2)
        return a, b

    def chord(span):
        a, b = contacts(span)
        d = b.origin - a.origin
        return math.sqrt(d.dot(d))

    lo, hi = wheelbase, wheelbase
    for _ in range(12):
        if chord(hi) >= wheelbase:
            break
        hi *= 1.08
    else:
        raise TrainFitError("Curve cannot accommodate this coach wheelbase")
    for _ in range(38):
        mid = (lo + hi) / 2
        if chord(mid) < wheelbase:
            lo = mid
        else:
            hi = mid
    span = (lo + hi) / 2
    a, b = contacts(span)
    tangent = (b.origin - a.origin).unit()
    reference = (a.across + b.across) * normal_side
    across = (reference - tangent * reference.dot(tangent)).unit()
    normal = tangent.cross(across).unit()
    central = railway.spatial_frame(spatial_station)
    if normal.dot(central.normal * normal_side) < 0.75:
        raise TrainFitError("Coach roll changes too far across its wheelbase")
    origin = (a.origin + b.origin) * 0.5 + normal * 0.3
    # The underframe cannot cut through the rail bed between its wheel contacts.
    for j in range(21):
        f = railway.spatial_frame(spatial_station - length / 2 + length * j / 20)
        for y in (-gauge / 2, 0, gauge / 2):
            p = f.point(y)
            q = p - origin
            if abs(q.dot(tangent)) <= length / 2 and abs(q.dot(across)) <= 1.4:
                if q.dot(normal) > 0.18:
                    raise TrainFitError("Coach underframe intersects the rail bed")
    stations = tuple(
        railway.station_at_parameter(railway.spatial_parameter(s))
        for s in (spatial_station - span / 2, spatial_station + span / 2)
    )
    return CarPose(
        spatial_station,
        origin,
        tangent,
        across,
        normal,
        stations,
        (a.origin, b.origin),
        length,
        wheelbase,
    )


def coach_boxes_overlap(a, b, width=2.6, height=2.65, clearance=0.015):
    """Separating-axis test of the actual rectangular passenger bodies."""
    axes_a = (a.tangent, a.across, a.normal)
    axes_b = (b.tangent, b.across, b.normal)
    ca = a.transform(Vec3(0, 0, (height + 0.32) / 2))
    cb = b.transform(Vec3(0, 0, (height + 0.32) / 2))
    delta = cb - ca
    half_a = (a.length / 2, width / 2, (height - 0.32) / 2)
    half_b = (b.length / 2, width / 2, (height - 0.32) / 2)
    axes = list(axes_a) + list(axes_b)
    axes.extend(x.cross(y) for x in axes_a for y in axes_b)
    for axis in axes:
        if axis.dot(axis) < 1e-12:
            continue
        axis = axis.unit()
        ra = sum(h * abs(axis.dot(v)) for h, v in zip(half_a, axes_a))
        rb = sum(h * abs(axis.dot(v)) for h, v in zip(half_b, axes_b))
        if abs(delta.dot(axis)) >= ra + rb + clearance:
            return False
    return True


def coupling_ends(a, b):
    return a.transform(Vec3(a.length / 2, 0, 0.45)), b.transform(Vec3(-b.length / 2, 0, 0.45))


def fit_train(railway, station, cars=3, length=8.3, gap=0.8, width=2.6, height=2.65, normal_side=1):
    if cars < 1 or length <= 0 or gap <= 0:
        raise ValueError("Positive coach count, length and coupling gap required")
    key = (round(station, 9), cars, length, gap, width, height, normal_side)
    cache = getattr(railway, "_train_layouts", None)
    if cache is None:
        railway._train_layouts = cache = {}
    if key in cache:
        return list(cache[key])
    anchor = railway.spatial_at_parameter(railway.parameter(station))
    candidates = [length - 0.5 * i for i in range(7) if length - 0.5 * i >= 5.3]
    for coach_length in candidates:
        try:
            central = fit_car(railway, anchor, coach_length, normal_side)
            poses = [central]
            center_index = cars // 2

            def neighbor(reference, direction):
                valid = []
                for j in range(121):
                    shift = coach_length * (0.7 + j / 120)
                    try:
                        p = fit_car(
                            railway,
                            reference.spatial_station + direction * shift,
                            coach_length,
                            normal_side,
                        )
                    except TrainFitError:
                        continue
                    left, right = (reference, p) if direction > 0 else (p, reference)
                    ends = coupling_ends(left, right)
                    vector = ends[1] - ends[0]
                    distance = math.sqrt(vector.dot(vector))
                    forward = (left.tangent + right.tangent).unit()
                    if not gap <= distance <= 1.25 or vector.dot(forward) <= 0:
                        continue
                    if left.tangent.dot(right.tangent) < math.cos(math.radians(45)):
                        continue
                    if any(coach_boxes_overlap(p, other, width, height) for other in poses):
                        continue
                    valid.append((distance - gap + abs(shift - coach_length - gap) * 0.03, p))
                if not valid:
                    raise TrainFitError("No short, nonintersecting articulated coupling")
                return min(valid, key=lambda item: item[0])[1]

            for _ in range(cars - center_index - 1):
                poses.append(neighbor(poses[-1], 1))
            for _ in range(center_index):
                poses.insert(0, neighbor(poses[0], -1))
            cache[key] = tuple(poses)
            return list(poses)
        except TrainFitError:
            continue
    raise TrainFitError("The requested train cannot fit this part of the orbit")
