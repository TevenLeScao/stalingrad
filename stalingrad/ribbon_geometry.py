"""Shared local frames and component transforms for ribbon structures."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Protocol

from .geometry import Mesh, Primitive, Vec3


@dataclass(frozen=True)
class RibbonFrame:
    origin: Vec3
    tangent: Vec3
    across: Vec3
    normal: Vec3

    def point(self, across: float = 0, normal: float = 0) -> Vec3:
        return self.origin + self.across * across + self.normal * normal


class RibbonPath(Protocol):
    width: float
    length: float

    def frame(self, station: float) -> RibbonFrame: ...
    def point(self, station: float, offset: float = 0, z: float = 0) -> Vec3: ...
    def width_at(self, station: float) -> float: ...


def transform_mesh(
    source: Mesh, transform: Callable[[Vec3], Vec3], owner: str | None = None
) -> Mesh:
    """Copy a component; recompute face normals and move attached pen details."""
    result = Mesh(owner or source.owner)

    def copy(p: Primitive) -> Primitive:
        points = tuple(transform(q) for q in p.points)
        if p.fill:
            q = result.face(
                points,
                p.fill,
                stroke=p.stroke,
                width=p.width,
                two_sided=p.two_sided,
                shade=p.shade,
                bias=p.bias,
                opacity=p.opacity,
            )
        else:
            q = result.line(points, p.stroke, p.width, bias=p.bias, opacity=p.opacity)
        q.owner = owner or p.owner
        q.stage = p.stage
        q.plot_width = p.plot_width
        if p.plot_axis:
            q.plot_axis = tuple(transform(v) for v in p.plot_axis)
        for detail in p.details:
            # Details stay attached, never become standalone occlusion surfaces.
            q.details.append(
                Primitive(
                    tuple(transform(v) for v in detail.points),
                    detail.fill,
                    detail.stroke,
                    detail.width,
                    q.normal,
                    True,
                    False,
                    q.owner,
                    q.stage,
                    detail.bias,
                    detail.opacity,
                )
            )
        return q

    for primitive in source.primitives:
        copy(primitive)
    return result
