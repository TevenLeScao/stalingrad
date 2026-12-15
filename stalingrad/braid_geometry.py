"""Optional bank and depth transformations; preserve plan geometry and trains."""

import copy
import math
from dataclasses import dataclass

import numpy as np

from .braid_crossings import central_a_crossing, symmetric_self_orders
from .canal_layers import DepthRailway, spaced_reference
from .geometry import Vec3
from .metro_scene import ribbon_builders
from .orbit_paths import catmull
from .ribbon_geometry import RibbonFrame


@dataclass
class MatchedBank:
    source: object

    def __getattr__(self, name):
        return getattr(object.__getattribute__(self, "source"), name)

    def frame(self, station):
        f = self.source.frame(station)
        u = self.source.parameter(station) % 1
        distance = max(0.585 - u, u - 0.725, 0)
        weight = max(0.0, 1 - distance / 0.045)
        weight = weight**3 * (10 - 15 * weight + 6 * weight * weight)
        if not weight:
            return f
        other = self.source.frame(self.source.station_at_parameter((u - 0.5) % 1))
        target = Vec3(-other.across.x, other.across.y, -other.across.z)
        target = (target - f.tangent * target.dot(f.tangent)).unit()
        angle = math.atan2(f.tangent.dot(f.across.cross(target)), f.across.dot(target)) * weight
        across = f.across * math.cos(angle) + f.normal * math.sin(angle)
        return RibbonFrame(f.origin, f.tangent, across, f.tangent.cross(across).unit())

    def point(self, station, offset=0, z=0):
        return self.frame(station).point(offset, z)


@dataclass
class BankAdjusted:
    source: object
    maximum_degrees: float = 6.0
    span: tuple = (0.60, 0.73)
    blend: float = 0.04

    def __post_init__(self):
        if not math.isfinite(self.maximum_degrees) or not 0 <= self.maximum_degrees <= 20:
            raise ValueError("Bank adjustment must be between zero and twenty degrees")
        if (
            not (0 <= self.span[0] < self.span[1] <= 1)
            or not math.isfinite(self.blend)
            or self.blend <= 0
        ):
            raise ValueError("Bank span and blend must be valid positive dimensions")

    def __getattr__(self, name):
        return getattr(object.__getattribute__(self, "source"), name)

    def frame(self, station):
        f = self.source.frame(station)
        u = self.source.parameter(station) % 1
        distance = max(self.span[0] - u, u - self.span[1], 0)
        weight = max(0.0, 1 - distance / self.blend)
        weight = weight**3 * (10 - 15 * weight + 6 * weight * weight)
        if not weight:
            return f
        flat = (math.atan2(-f.across.y, f.normal.y) + math.pi / 2) % math.pi - math.pi / 2
        # Either horizontal face is equally near at a vertical deck. Fade the
        # correction there so choosing the nearer face cannot flip the bank
        # from -maximum_degrees to +maximum_degrees in one mesh cell.
        vertical_distance = math.pi / 2 - abs(flat)
        taper = min(1.0, vertical_distance / math.radians(max(18, 3 * self.maximum_degrees)))
        taper = taper**3 * (10 - 15 * taper + 6 * taper * taper)
        angle = (
            max(-math.radians(self.maximum_degrees), min(math.radians(self.maximum_degrees), flat))
            * weight
            * taper
        )
        across = f.across * math.cos(angle) + f.normal * math.sin(angle)
        return RibbonFrame(f.origin, f.tangent, across, f.tangent.cross(across).unit())

    def point(self, station, offset=0, z=0):
        return self.frame(station).point(offset, z)


def flattened_reference(baseline, bank_degrees=None):
    factor = baseline.reference.depth_scale
    reference = copy.copy(baseline.reference)
    reference.railways = [
        copy.deepcopy(r.source if isinstance(r, DepthRailway) else r) for r in reference.railways
    ]
    reference.railways[1] = (
        MatchedBank(reference.railways[1])
        if bank_degrees is None
        else BankAdjusted(reference.railways[1], maximum_degrees=bank_degrees)
    )
    reference.tracks = list(reference.tracks)
    builders = ribbon_builders(reference.railways, reference.options)
    # Keep the approved outer support positions and train geometry.
    old = baseline.reference.tracks[1]
    builders[1].supports = len(old.support_stations)
    builders[1].support_stations = tuple(old.support_stations)
    reference.tracks[1] = builders[1].build()
    reference.trains = copy.deepcopy(reference.trains)
    # Only B is rebuilt unscaled. The other already-spaced meshes remain unchanged.
    holder = copy.copy(reference)
    holder.tracks = [reference.tracks[1]]
    holder.trains = []
    scaled = spaced_reference(holder, factor)
    reference.tracks[1] = scaled.tracks[0]
    reference.railways = [
        DepthRailway(r, factor) if i < 2 else r for i, r in enumerate(reference.railways)
    ]
    return reference


def solve_lifts(
    reference,
    desired,
    clearance=56,
    samples=2048,
    rule=None,
    *,
    central_order="underside_over",
    blend_length=26.0,
    protected_train_radius=25.0,
):
    """Local compact lifts, protecting both train footprints and self crossings."""
    all_crossings = [c for c in reference.crossings if c.a < 2 and c.b < 2]
    ab = iter(desired)
    self_signs = (
        symmetric_self_orders(reference, rule, central_order=central_order)[0] if rule else {}
    )

    if central_order == "underside_over":
        central, central_sign = central_a_crossing(reference)
        self_signs[central] = central_sign
    signs = [
        next(ab)
        if c.a != c.b
        else self_signs.get(
            c,
            1
            if reference.railways[c.a].center(c.ua).y > reference.railways[c.b].center(c.ub).y
            else -1,
        )
        for c in all_crossings
    ]
    u = np.arange(samples) / samples
    shifts = [np.zeros(samples), np.zeros(samples)]
    kernels = {}
    for c in all_crossings:
        for r, t in ((c.a, c.ua), (c.b, c.ub)):
            key = (r, t)
            if key in kernels:
                continue
            railway = reference.railways[r]
            d = np.abs((u - t + 0.5) % 1 - 0.5)
            radius = min(0.065, blend_length / railway.length)
            kernel = np.where(
                d < radius, ((1 + np.cos(np.minimum(d / radius, 1) * math.pi)) / 2) ** 3, 0.0
            )
            train_distance = np.abs((u - railway.snapshot_u + 0.5) % 1 - 0.5) * railway.length
            x = np.clip((train_distance - protected_train_radius) / 12, 0, 1)
            kernel *= x**3 * (10 - 15 * x + 6 * x * x)
            kernels[key] = kernel
    for iteration in range(2400):
        worst = 0
        for c, sign in zip(all_crossings, signs):
            delta = reference.railways[c.a].center(c.ua).y - reference.railways[c.b].center(c.ub).y
            delta += float(catmull(shifts[c.a], c.ua) - catmull(shifts[c.b], c.ub))
            gap = clearance - sign * delta
            worst = max(worst, gap)
            if gap <= 1e-5:
                continue
            choices = []
            for r, t, direction in ((c.a, c.ua, 1), (c.b, c.ub, -1)):
                response = float(catmull(kernels[(r, t)], t))
                distance = abs((t - reference.railways[r].snapshot_u + 0.5) % 1 - 0.5)
                if response > 1e-5:
                    choices.append((response > 0.99, distance, r, t, direction, response))
            if not choices:
                raise ValueError("A crossing change reaches both protected trains")
            _, _, r, t, direction, response = max(choices)
            shifts[r] += kernels[(r, t)] * sign * direction * gap / response
        if worst < 0.001:
            return shifts
    raise ValueError(f"Crossing lift did not converge: {worst:.3f}")


@dataclass
class LiftedRailway:
    source: object
    shift: np.ndarray

    def __getattr__(self, name):
        return getattr(object.__getattribute__(self, "source"), name)

    def center(self, u):
        return self.source.center(u) + Vec3(0, float(catmull(self.shift, u)), 0)

    def frame(self, station):
        f = self.source.frame(station)
        return RibbonFrame(
            self.center(self.source.parameter(station)), f.tangent, f.across, f.normal
        )

    def point(self, station, offset=0, z=0):
        return self.frame(station).point(offset, z)


def mesh_parameters(reference, samples=4096):
    """Resolve each existing mesh vertex to its carrier, including self crossings."""
    result = []
    for mesh in reference.tracks:
        if mesh.railway_index >= 2:
            result.append(None)
            continue
        r = reference.railways[mesh.railway_index]
        centers = np.array(
            [(p.x, p.y, p.z) for p in (r.center(i / samples) for i in range(samples))]
        )
        # Depth distinguishes the two carriers at a projected self intersection.
        centers[:, 1] /= reference.depth_scale
        rows = []
        for primitive in mesh.primitives:
            stations = getattr(primitive, "metro_stations", getattr(primitive, "stations", None))
            if stations is not None and len(stations) == len(primitive.points):
                rows.append(np.array([r.parameter(station) % 1 for station in stations]))
                continue
            points = np.array([(p.x, p.y / reference.depth_scale, p.z) for p in primitive.points])
            values = []
            for start in range(0, len(points), 128):
                delta = points[start : start + 128, None, :] - centers[None, :, :]
                nearest = np.argmin(np.sum(delta * delta, axis=2), axis=1)
                values.extend(nearest / samples)
            rows.append(np.array(values))
        result.append(rows)
    return result


def lifted_reference(reference, shifts, parameters):
    result = copy.copy(reference)
    result.railways = [
        LiftedRailway(r, shifts[i]) if i < 2 else r for i, r in enumerate(reference.railways)
    ]
    result.tracks = copy.deepcopy(reference.tracks)
    for mesh, rows in zip(result.tracks, parameters):
        if rows is None:
            continue
        shift = shifts[mesh.railway_index]
        mesh.braid_cleanable = True
        for primitive, stations in zip(mesh.primitives, rows):
            primitive.braid_source_points = tuple(primitive.points)
            primitive.braid_parameters = tuple(stations)
            primitive.points = tuple(
                p + Vec3(0, float(catmull(shift, u)), 0) for p, u in zip(primitive.points, stations)
            )
            if primitive.details or primitive.plot_axis:
                if max(abs((u - stations[0] + 0.5) % 1 - 0.5) for u in stations) > 1e-8:
                    raise ValueError("Attached rigid details require one exact carrier station")
                delta = Vec3(0, float(catmull(shift, stations[0])), 0)
                if primitive.plot_axis:
                    primitive.plot_axis = tuple(point + delta for point in primitive.plot_axis)

                def move_detail(detail):
                    detail.points = tuple(point + delta for point in detail.points)
                    if detail.plot_axis:
                        detail.plot_axis = tuple(point + delta for point in detail.plot_axis)
                    for child in detail.details:
                        move_detail(child)

                for detail in primitive.details:
                    move_detail(detail)
            if primitive.fill:
                primitive.normal = (
                    (primitive.points[1] - primitive.points[0])
                    .cross(primitive.points[2] - primitive.points[0])
                    .unit()
                )
    # The compact lift is identically zero over every coach footprint.
    result.trains = reference.trains
    result.reports = dict(reference.reports)
    result.reports["source_invariant_report"] = reference.reports["invariant_report"]
    result.reports["invariant_report"] = {
        "checks_passed": False,
        "scope": "Modified geometry requires explicit crossing and shell audits",
    }
    return result


def resolve_passage_layers(
    reference,
    shifts,
    parameters,
    *,
    clearance=0.5,
    blend_length=26.0,
    protected_train_radius=25.0,
    whole_bridge=False,
    camera=None,
    gap=0.2,
    central_radius=6.0,
):
    """Settle complete rear carriers against all selected upper assemblies."""
    from .bridge_layers import audit_whole_bridge_layers
    from .metro_occlusion import audit_central_a_shell

    shifts = [values.copy() for values in shifts]
    samples = np.arange(len(shifts[0])) / len(shifts[0])
    corrections = []
    for iteration in range(16):
        changed = lifted_reference(reference, shifts, parameters)
        report = audit_central_a_shell(changed, clearance=clearance)
        assembly = (
            audit_whole_bridge_layers(
                changed,
                camera or reference.view.camera,
                clearance=clearance,
                gap=gap,
                central_radius=central_radius,
            )
            if whole_bridge
            else None
        )
        if report["checks_passed"] and (assembly is None or assembly["checks_passed"]):
            report["carrier_corrections"] = corrections
            if assembly is not None:
                report["whole_bridge"] = assembly
            return changed, report
        candidates = []
        if not report["checks_passed"] and report.get("worst_conflict"):
            candidates.append(dict(report["worst_conflict"], rear=0))
        if (
            assembly is not None
            and not assembly["checks_passed"]
            and assembly.get("worst_conflict")
        ):
            candidates.append(assembly["worst_conflict"])
        if not candidates:
            raise ValueError(f"Cannot resolve passage geometry: {report}, {assembly}")
        worst = min(candidates, key=lambda c: c["clearance"])
        track = worst["rear"]
        railway = reference.railways[track]
        station = worst["rear_parameter"]
        radius = min(0.065, blend_length / railway.length)
        distance = np.abs((samples - station + 0.5) % 1 - 0.5)
        kernel = np.where(
            distance < radius,
            ((1 + np.cos(np.minimum(distance / radius, 1) * math.pi)) / 2) ** 3,
            0.0,
        )
        train_distance = np.abs((samples - railway.snapshot_u + 0.5) % 1 - 0.5) * railway.length
        protect = np.clip((train_distance - protected_train_radius) / 12, 0, 1)
        kernel *= protect**3 * (10 - 15 * protect + 6 * protect * protect)
        response = float(catmull(kernel, station))
        if response < 1e-5:
            raise ValueError("Rear carrier correction reaches the protected train")
        amount = (clearance - worst["clearance"] + 0.5) / response
        shifts[track] -= kernel * amount
        corrections.append(
            dict(
                rear_track=track,
                rear_parameter=station,
                depth_adjustment=-amount,
                previous_gap=worst["clearance"],
            )
        )
    raise ValueError("Complete passage separation did not converge")


def resolve_central_a_shell(
    reference, shifts, parameters, *, clearance=0.5, blend_length=26.0, protected_train_radius=25.0
):
    """Compatibility entry point for the physical central A-shell audit."""
    return resolve_passage_layers(
        reference,
        shifts,
        parameters,
        clearance=clearance,
        blend_length=blend_length,
        protected_train_radius=protected_train_radius,
    )
