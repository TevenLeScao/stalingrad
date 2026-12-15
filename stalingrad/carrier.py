"""Front-A carrier banking, exact station records and physical depth lifts."""

import copy
import math
from dataclasses import dataclass

import numpy as np

from .canal_layers import DepthRailway, spaced_reference
from .geometry import Vec3
from .metro_scene import ribbon_builders
from .orbit_paths import catmull
from .ribbon_geometry import RibbonFrame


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


def banked_reference(source, bank_degrees=6.0):
    factor = source.depth_scale
    reference = copy.copy(source)
    reference.railways = [
        copy.deepcopy(r.source if isinstance(r, DepthRailway) else r) for r in reference.railways
    ]
    reference.railways[1] = BankAdjusted(reference.railways[1], maximum_degrees=bank_degrees)
    reference.tracks = list(reference.tracks)
    builders = ribbon_builders(reference.railways, reference.options)
    # Keep the approved outer support positions and train geometry.
    old = source.tracks[1]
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
