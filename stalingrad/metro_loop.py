"""The Stalingrad iron viaduct carried around a half-twisted closed ribbon.

The default centreline is a spatial figure eight, with separate depths at the
waist. Frames reverse after one lap, as on a Mobius strip. The grid, trusses
and running rails have a symmetric cross-section, so their geometry closes
without disguising a cut. Columns use the existing Stalingrad iron model.
"""

from __future__ import annotations

import math
from bisect import bisect_right
from dataclasses import dataclass, field

from . import palette as P
from .architecture import Column
from .geometry import Mesh, Vec3
from .ribbon_geometry import RibbonFrame, transform_mesh


@dataclass
class MobiusRailway:
    """Arc-length stations on a vertical, genuinely half-twisted railway."""

    radius_x: float = 21
    radius_z: float = 46
    depth: float = 9
    width: float = 9.4
    phase: float = -0.22
    shape: str = "eight"
    samples: int = 4096
    _stations: list[float] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        if self.shape not in ("eight", "oval"):
            raise ValueError("shape must be 'eight' or 'oval'")
        if min(self.radius_x, self.radius_z, self.width) <= 0:
            raise ValueError("radii and width must be positive")
        if self.depth <= 0 or self.samples < 64:
            raise ValueError("depth must be positive and samples at least 64")
        self._stations = [0.0]
        previous = self.center(0)
        for i in range(1, self.samples + 1):
            current = self.center(math.tau * i / self.samples)
            d = current - previous
            self._stations.append(self._stations[-1] + math.sqrt(d.dot(d)))
            previous = current

    @property
    def length(self) -> float:
        return self._stations[-1]

    def center(self, t: float) -> Vec3:
        if self.shape == "oval":
            return Vec3(
                self.radius_x * math.sin(t),
                self.depth * math.sin(2 * t),
                self.radius_z * math.cos(t),
            )
        return Vec3(
            self.radius_x * math.sin(2 * t), self.depth * math.sin(t), self.radius_z * math.cos(t)
        )

    def derivative(self, t: float) -> Vec3:
        if self.shape == "oval":
            return Vec3(
                self.radius_x * math.cos(t),
                2 * self.depth * math.cos(2 * t),
                -self.radius_z * math.sin(t),
            )
        return Vec3(
            2 * self.radius_x * math.cos(2 * t),
            self.depth * math.cos(t),
            -self.radius_z * math.sin(t),
        )

    def parameter(self, station: float) -> float:
        lap = math.floor(station / self.length)
        local = station - lap * self.length
        i = min(self.samples - 1, max(0, bisect_right(self._stations, local) - 1))
        fraction = (local - self._stations[i]) / (self._stations[i + 1] - self._stations[i])
        return math.tau * (lap + (i + fraction) / self.samples)

    def frame_at_parameter(self, t: float) -> RibbonFrame:
        tangent = self.derivative(t).unit()
        in_plane = Vec3(-tangent.z, 0, tangent.x).unit()
        binormal = tangent.cross(in_plane).unit()
        roll = t / 2 + self.phase
        across = in_plane * math.cos(roll) + binormal * math.sin(roll)
        normal = tangent.cross(across).unit()
        return RibbonFrame(self.center(t), tangent, across, normal)

    def frame(self, station: float) -> RibbonFrame:
        return self.frame_at_parameter(self.parameter(station))

    def width_at(self, station: float) -> float:
        return self.width

    def point(self, station: float, offset: float = 0, z: float = 0) -> Vec3:
        return self.frame(station).point(offset, z)


def swept_member(
    mesh: Mesh,
    railway: MobiusRailway,
    a: float,
    b: float,
    offset: float,
    z: float,
    width: float,
    height: float,
    color: str,
    *,
    hatch: bool = False,
) -> None:
    """A curved rectangular member, using the ribbon frame at both ends."""
    corners = []
    for station in (a, b):
        f = railway.frame(station)
        corners.extend(
            f.point(offset + y * width / 2, z + h * height / 2) for h in (-1, 1) for y in (-1, 1)
        )
    axis = (railway.point(a, offset, z), railway.point(b, offset, z))
    for indices in (
        (0, 2, 3, 1),
        (4, 5, 7, 6),
        (0, 1, 5, 4),
        (2, 6, 7, 3),
        (0, 4, 6, 2),
        (1, 3, 7, 5),
    ):
        face = mesh.face((corners[i] for i in indices), color, stroke=None)
        face.plot_axis = axis
        face.plot_width = max(width, height)
        if hatch and indices in ((0, 4, 6, 2), (1, 3, 7, 5)):
            side = -1 if indices[0] == 0 else 1
            step = 0.56
            for j in range(1, math.ceil((b - a) / step)):
                s = a + j * step
                end = min(b, s + 0.22)
                mesh.detail(
                    face,
                    [
                        railway.point(s, offset + side * width / 2, z - height / 2),
                        railway.point(end, offset + side * width / 2, z + height / 2),
                    ],
                    None,
                    P.STEEL_DARK,
                    0.045,
                )


@dataclass
class LoopBridgeSection:
    railway: MobiusRailway
    start: float
    end: float
    panels: int = 4
    hatch: bool = True

    def build(self) -> Mesh:
        m = Mesh("Loop / X-braced iron spans")
        r = self.railway
        half = r.width / 2
        low, high = -1.18, 1.18
        for side in (-1, 1):
            y = side * (half + 0.08)
            for i in range(self.panels):
                a = self.start + (self.end - self.start) * i / self.panels
                b = self.start + (self.end - self.start) * (i + 1) / self.panels
                # A symmetric truss lets a half twist join upper and lower chords.
                for z in (low, high):
                    for j in range(3):
                        u, v = a + (b - a) * j / 3, a + (b - a) * (j + 1) / 3
                        swept_member(m, r, u, v, y, z, 0.25, 0.23, P.STEEL, hatch=self.hatch)
                # Rigid straight diagonals preserve the source viaduct's X motif.
                m.beam(r.point(a, y, low), r.point(a, y, high), 0.19, 0.20, P.STEEL_LIGHT)
                m.beam(r.point(a, y, low), r.point(b, y, high), 0.20, 0.20, P.STEEL)
                m.beam(r.point(a, y, high), r.point(b, y, low), 0.15, 0.16, P.STEEL_LIGHT)
                for z in (low, high):
                    f = r.frame(a)
                    t = lambda p: f.point(y + side * 0.18 + p.y, z + p.z) + f.tangent * p.x
                    plate = m.face(
                        [
                            t(Vec3(-0.29, 0, -0.24)),
                            t(Vec3(0.29, 0, -0.24)),
                            t(Vec3(0.29, 0, 0.24)),
                            t(Vec3(-0.29, 0, 0.24)),
                        ],
                        P.STEEL_DARK,
                        two_sided=True,
                        stroke=None,
                    )
                    for dx in (-0.15, 0.15):
                        for dz in (-0.12, 0.12):
                            m.detail(
                                plate,
                                [
                                    t(Vec3(dx - 0.028, 0, dz - 0.028)),
                                    t(Vec3(dx + 0.028, 0, dz - 0.028)),
                                    t(Vec3(dx + 0.028, 0, dz + 0.028)),
                                    t(Vec3(dx - 0.028, 0, dz + 0.028)),
                                ],
                                P.STEEL_LIGHT,
                            )
        return m


@dataclass
class TwistedElevatedMetro:
    railway: MobiusRailway = field(default_factory=MobiusRailway)
    spans: int = 16
    panels: int = 4
    supports: int = 8
    columns: bool = True
    hatch: bool = True

    def build(self) -> Mesh:
        if self.spans < 4 or self.panels < 1 or self.supports < 0:
            raise ValueError("at least four spans, one panel, and nonnegative supports required")
        r = self.railway
        m = Mesh("TwistedElevatedMetro")
        bay_count = self.spans * self.panels
        bay = r.length / bay_count
        for i in range(self.spans):
            m.extend(
                LoopBridgeSection(
                    r,
                    i * r.length / self.spans,
                    (i + 1) * r.length / self.spans,
                    self.panels,
                    self.hatch,
                ).build()
            )

        # Open structural lattice: daylight between the girders is actual space.
        # It makes the underside legible as it rolls to become the outer face.
        grid = Mesh("Loop / open deck and transverse beams")
        for i in range(bay_count * 3):
            a, b = i * bay / 3, (i + 1) * bay / 3
            for y in (-r.width / 2, -2.55, 0, 2.55, r.width / 2):
                swept_member(
                    grid,
                    r,
                    a,
                    b,
                    y,
                    0,
                    0.25,
                    0.38,
                    P.STEEL,
                    hatch=self.hatch and abs(y) > r.width / 2 - 0.1,
                )
        for i in range(bay_count):
            s = i * bay
            f = r.frame(s)
            local = Mesh(grid.owner)
            local.box(
                Vec3(0, 0, 0),
                Vec3(0.29, r.width, 0.42),
                P.STEEL,
                transform=lambda p: f.origin + f.tangent * p.x + f.across * p.y + f.normal * p.z,
                stroke=None,
            )
            grid.extend(local)
            if i % self.panels == 0:
                a, b = s, s + bay
                grid.beam(
                    r.point(a, -r.width / 2, -0.12),
                    r.point(b, r.width / 2, -0.12),
                    0.15,
                    0.16,
                    P.STEEL,
                )
                grid.beam(
                    r.point(a, r.width / 2, -0.12),
                    r.point(b, -r.width / 2, -0.12),
                    0.15,
                    0.16,
                    P.STEEL,
                )
        m.extend(grid)

        if r.shape == "eight":
            # Short bearing plates at the crossing restore the source bridge's
            # solid deck here. The rest remains open lattice. These real surfaces
            # hide the rear passage and make the over/under relationship readable.
            plate = Mesh("Loop / crossing bearing plates")
            steps = bay_count * 3
            for i in range(steps):
                a, b = r.length * i / steps, r.length * (i + 1) / steps
                t = r.parameter((a + b) / 2)
                if min(abs(t - math.pi / 2), abs(t - 3 * math.pi / 2)) > 0.16:
                    continue
                for side in (-1, 1):
                    pts = [
                        r.point(a, -r.width / 2, side * 0.23),
                        r.point(b, -r.width / 2, side * 0.23),
                        r.point(b, r.width / 2, side * 0.23),
                        r.point(a, r.width / 2, side * 0.23),
                    ]
                    if side < 0:
                        pts.reverse()
                    face = plate.face(pts, P.STEEL, stroke=None)
                    if self.hatch:
                        for y in (-4.0, -3.5, -3.0, -0.5, 0, 0.5, 3.0, 3.5, 4.0):
                            plate.detail(
                                face,
                                [r.point(a, y, side * 0.235), r.point(b, y, side * 0.235)],
                                None,
                                P.STEEL_DARK,
                                0.04,
                            )
            m.extend(plate)

        tracks = Mesh("Loop / sleepers and continuous double-sided rails")
        # Both normal sides carry the same trackwork. One lap turns top into
        # underside; the second returns a train to its original orientation.
        ties = round(r.length / 1.6)
        for i in range(ties):
            s = r.length * (i + 0.5) / ties
            f = r.frame(s)
            for side in (-1, 1):
                tracks.box(
                    Vec3(0, 0, side * 0.31),
                    Vec3(0.18, 6.1, 0.12),
                    "#968c72",
                    transform=lambda p: (
                        f.origin + f.tangent * p.x + f.across * p.y + f.normal * p.z
                    ),
                    stroke=None,
                )
        for i in range(bay_count * 3):
            a, b = i * bay / 3, (i + 1) * bay / 3
            for side in (-1, 1):
                for y in (-2.4, -0.96, 0.96, 2.4, -2.85, 2.85):
                    swept_member(tracks, r, a, b, y, side * 0.47, 0.105, 0.12, P.STEEL_LIGHT)
        m.extend(tracks)

        if self.columns:
            for i in range(self.supports):
                s = r.length * (i + 0.25) / self.supports
                f = r.frame(s)
                for side in (-1, 1):
                    # Columns rotate with the bridge instead of referring to
                    # a common ground plane, echoing the print's reversed gravity.
                    source = Column(
                        Vec3(0, side * 3.25, -7.5), 6.3, 0.35, P.STEEL_LIGHT, iron=True
                    ).build()
                    transform = lambda p: (
                        f.origin + f.tangent * p.x + f.across * p.y + f.normal * p.z
                    )
                    m.extend(transform_mesh(source, transform, "Loop / iron columns"))
        return m
