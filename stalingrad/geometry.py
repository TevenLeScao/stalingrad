"""Small, dependency-free 3D geometry vocabulary for editable vector drawings.

Coordinates are approximate metres: X across the square, +Y towards the basin,
Z up. Meshes remain in world space until the SVG renderer chooses a camera.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable, Iterable


@dataclass(frozen=True)
class Vec3:
    x: float
    y: float
    z: float = 0.0

    def __add__(self, b: Vec3) -> Vec3:
        return Vec3(self.x + b.x, self.y + b.y, self.z + b.z)

    def __sub__(self, b: Vec3) -> Vec3:
        return Vec3(self.x - b.x, self.y - b.y, self.z - b.z)

    def __mul__(self, n: float) -> Vec3:
        return Vec3(self.x * n, self.y * n, self.z * n)

    def dot(self, b: Vec3) -> float:
        return self.x * b.x + self.y * b.y + self.z * b.z

    def cross(self, b: Vec3) -> Vec3:
        return Vec3(
            self.y * b.z - self.z * b.y, self.z * b.x - self.x * b.z, self.x * b.y - self.y * b.x
        )

    def unit(self) -> Vec3:
        length = math.sqrt(self.dot(self))
        return self * (1 / length) if length > 1e-10 else Vec3(0, 0, 1)


@dataclass
class Primitive:
    points: tuple[Vec3, ...]
    fill: str | None
    stroke: str | None = "#424741"
    width: float = 0.075
    normal: Vec3 | None = None
    two_sided: bool = False
    shade: bool = True
    owner: str = "Structure"
    stage: str = "world"
    bias: float = 0.0
    opacity: float = 1.0
    details: list[Primitive] = field(default_factory=list)
    plot_axis: tuple[Vec3, Vec3] | None = None
    plot_width: float = 0.0

    @property
    def center(self) -> Vec3:
        n = len(self.points)
        return Vec3(
            sum(p.x for p in self.points) / n,
            sum(p.y for p in self.points) / n,
            sum(p.z for p in self.points) / n,
        )


class Mesh:
    def __init__(self, owner: str, stage: str = "world"):
        self.owner, self.stage = owner, stage
        self.primitives: list[Primitive] = []

    def face(
        self,
        points: Iterable[Vec3],
        color: str,
        *,
        stroke: str | None = "#424741",
        width: float = 0.075,
        normal: Vec3 | None = None,
        two_sided: bool = False,
        shade: bool = True,
        bias: float = 0,
        opacity: float = 1,
    ) -> Primitive:
        pts = tuple(points)
        if len(pts) < 3:
            raise ValueError("A face requires at least three vertices")
        if normal is None:
            # Search past collinear vertices, e.g. an arch's vertical jamb.
            for i in range(1, len(pts) - 1):
                cross = (pts[i] - pts[0]).cross(pts[i + 1] - pts[0])
                if cross.dot(cross) > 1e-12:
                    normal = cross.unit()
                    break
        p = Primitive(
            pts,
            color,
            stroke,
            width,
            normal,
            two_sided,
            shade,
            self.owner,
            self.stage,
            bias,
            opacity,
        )
        self.primitives.append(p)
        return p

    def line(
        self,
        points: Iterable[Vec3],
        color: str = "#424741",
        width: float = 0.08,
        *,
        bias: float = 0.04,
        opacity: float = 1,
    ) -> Primitive:
        p = Primitive(
            tuple(points),
            None,
            color,
            width,
            owner=self.owner,
            stage=self.stage,
            bias=bias,
            opacity=opacity,
        )
        self.primitives.append(p)
        return p

    def detail(
        self,
        parent: Primitive,
        points: Iterable[Vec3],
        color: str | None,
        stroke: str | None = None,
        width: float = 0.055,
    ) -> Primitive:
        """A coplanar window/line belongs to its face for correct occlusion."""
        p = Primitive(
            tuple(points), color, stroke, width, parent.normal, True, False, self.owner, self.stage
        )
        parent.details.append(p)
        return p

    def box(
        self,
        center: Vec3,
        size: Vec3,
        color: str,
        *,
        transform: Callable[[Vec3], Vec3] | None = None,
        stroke: str | None = "#424741",
        width: float = 0.075,
        shade: bool = True,
    ) -> list[Primitive]:
        x, y, z = size.x / 2, size.y / 2, size.z / 2
        points = [
            center + Vec3(a * x, b * y, c * z) for c in (-1, 1) for b in (-1, 1) for a in (-1, 1)
        ]
        if transform:
            points = [transform(p) for p in points]
        faces = ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5))
        return [
            self.face([points[i] for i in f], color, stroke=stroke, width=width, shade=shade)
            for f in faces
        ]

    def cylinder(
        self,
        center: Vec3,
        radius: float,
        height: float,
        color: str,
        sides: int = 16,
        *,
        stroke: str | None = None,
        caps: bool = True,
    ) -> None:
        bottom = [
            center
            + Vec3(
                radius * math.cos(i * math.tau / sides), radius * math.sin(i * math.tau / sides), 0
            )
            for i in range(sides)
        ]
        top = [p + Vec3(0, 0, height) for p in bottom]
        for i in range(sides):
            j = (i + 1) % sides
            self.face((bottom[i], bottom[j], top[j], top[i]), color, stroke=stroke)
        if caps:
            self.face(top, color, stroke=stroke)
            self.face(reversed(bottom), color, stroke=stroke)

    def ring(
        self,
        center: Vec3,
        inner: float,
        outer: float,
        z_outer: float,
        z_inner: float,
        color: str,
        sides: int = 64,
        stroke: str | None = None,
    ) -> None:
        for i in range(sides):
            a, b = i * math.tau / sides, (i + 1) * math.tau / sides
            point = lambda r, t, z: center + Vec3(r * math.cos(t), r * math.sin(t), z)
            self.face(
                (
                    point(outer, a, z_outer),
                    point(outer, b, z_outer),
                    point(inner, b, z_inner),
                    point(inner, a, z_inner),
                ),
                color,
                stroke=stroke,
            )

    def beam(
        self,
        a: Vec3,
        b: Vec3,
        width: float,
        height: float,
        color: str,
        stroke: str | None = "#424741",
    ) -> None:
        axis = (b - a).unit()
        right = axis.cross(Vec3(0, 0, 1))
        if right.dot(right) < 0.01:
            right = Vec3(1, 0, 0)
        right = right.unit() * (width / 2)
        up = axis.cross(right).unit() * (height / 2)
        pts = [p + right * i + up * j for p in (a, b) for j in (-1, 1) for i in (-1, 1)]
        for indices in (
            (0, 2, 3, 1),
            (4, 5, 7, 6),
            (0, 1, 5, 4),
            (2, 6, 7, 3),
            (0, 4, 6, 2),
            (1, 3, 7, 5),
        ):
            face = self.face((pts[i] for i in indices), color, stroke=stroke, width=0.05)
            face.plot_axis = (a, b)
            face.plot_width = max(width, height)

    def extend(self, other: Mesh) -> None:
        self.primitives.extend(other.primitives)


def pose(origin: Vec3, angle: float = 0) -> Callable[[Vec3], Vec3]:
    c, s = math.cos(angle), math.sin(angle)
    return lambda p: origin + Vec3(c * p.x - s * p.y, s * p.x + c * p.y, p.z)


@dataclass(frozen=True)
class Camera:
    azimuth: float = 90
    elevation: float = 30
    target: Vec3 = Vec3(0, 20, 0)

    def __post_init__(self) -> None:
        if not -90 <= self.elevation <= 90:
            raise ValueError("Elevation must be between -90 and 90 degrees")

    @property
    def direction(self) -> Vec3:
        a, e = math.radians(self.azimuth), math.radians(self.elevation)
        return Vec3(math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e))

    def project(self, p: Vec3) -> tuple[float, float, float]:
        a = math.radians(self.azimuth)
        right = Vec3(math.sin(a), -math.cos(a), 0)
        up = right.cross(self.direction)
        p = p - self.target
        return p.dot(right), -p.dot(up), p.dot(self.direction)
