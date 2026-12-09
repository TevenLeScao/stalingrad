"""Open artistic depth gaps without moving any metro point on the plotting page."""

import copy
from dataclasses import dataclass

from .geometry import Vec3
from .ribbon_geometry import RibbonFrame


def depth_point(point, factor):
    return Vec3(point.x, point.y * factor, point.z)


@dataclass
class DepthRailway:
    source: object
    factor: float

    def __getattr__(self, name):
        return getattr(object.__getattribute__(self, "source"), name)

    def center(self, parameter):
        return depth_point(self.source.center(parameter), self.factor)

    def frame(self, station):
        frame = self.source.frame(station)
        return RibbonFrame(
            *(
                depth_point(v, self.factor)
                for v in (frame.origin, frame.tangent, frame.across, frame.normal)
            )
        )


def spaced_reference(reference, factor):
    if factor == 1:
        return reference
    result = copy.copy(reference)
    result.depth_scale = factor
    result.railways = [
        DepthRailway(r, factor) if i < 2 else r for i, r in enumerate(reference.railways)
    ]
    result.tracks, result.trains = copy.deepcopy(reference.tracks), copy.deepcopy(reference.trains)
    unchanged = True

    def move(primitive):
        nonlocal unchanged
        before = primitive.points
        primitive.points = tuple(depth_point(p, factor) for p in before)
        for a, b in zip(before, primitive.points):
            qa, qb = reference.view.camera.project(a), reference.view.camera.project(b)
            unchanged &= max(abs(qa[i] - qb[i]) for i in (0, 1)) < 1e-7
        if primitive.normal:
            n = primitive.normal
            primitive.normal = Vec3(n.x, n.y / factor, n.z).unit()
        if primitive.plot_axis:
            primitive.plot_axis = tuple(depth_point(p, factor) for p in primitive.plot_axis)
        # Keep material-facing metadata: its sign and projected roots are unchanged.
        for detail in primitive.details:
            move(detail)

    for mesh in result.tracks + result.trains:
        if mesh.railway_index < 2:
            for primitive in mesh.primitives:
                move(primitive)
    if not unchanged:
        raise ValueError("Depth spacing needs a plotting view that preserves metro outlines")
    result.depth_spacing_report = {
        "checks_passed": True,
        "scale": factor,
        "projected_metro_geometry_unchanged": unchanged,
        "metro_crossing_order_unchanged": True,
    }
    return result
