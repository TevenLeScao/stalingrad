"""Curved elevated Métro: modular iron spans, tracks, and detailed cars."""

import math
from dataclasses import dataclass, field

from . import palette as P
from .architecture import Column
from .geometry import Mesh, Vec3, pose


@dataclass
class Railway:
    length: float = 164
    deck_height: float = 8.3
    width: float = 7.2
    curvature: float = 0.0028
    y_offset: float = -61

    def point(self, distance: float, offset: float = 0, z: float = 0) -> Vec3:
        """Distance parameter is X; lateral offsets follow the curve's normal."""
        slope = 2 * self.curvature * distance
        normal = Vec3(-slope, 1, 0).unit()
        return Vec3(distance, self.y_offset + self.curvature * distance**2, z) + normal * offset

    def tangent(self, distance: float) -> float:
        return math.atan(2 * self.curvature * distance)

    def build(self) -> Mesh:
        m = Mesh("Railway")
        half = self.length / 2
        # Short deck tiles make depth sorting reliable along the curve.
        for i in range(math.ceil(self.length / 2)):
            a = -half + 2 * i
            b = min(half, a + 2)
            if a >= b:
                continue
            for y in (-self.width / 2, self.width / 2):
                m.beam(
                    self.point(a, y, self.deck_height - 0.25),
                    self.point(b, y, self.deck_height - 0.25),
                    0.26,
                    0.58,
                    P.STEEL_DARK,
                )
            m.face(
                [
                    self.point(a, -self.width / 2, self.deck_height),
                    self.point(b, -self.width / 2, self.deck_height),
                    self.point(b, self.width / 2, self.deck_height),
                    self.point(a, self.width / 2, self.deck_height),
                ],
                "#58635b",
                stroke=None,
            )
            # Underside, transverse floor beams and tie sleepers.
            m.face(
                [
                    self.point(a, self.width / 2, self.deck_height - 0.5),
                    self.point(b, self.width / 2, self.deck_height - 0.5),
                    self.point(b, -self.width / 2, self.deck_height - 0.5),
                    self.point(a, -self.width / 2, self.deck_height - 0.5),
                ],
                P.STEEL_DARK,
                stroke=None,
            )
            m.beam(
                self.point(a, -3.6, self.deck_height - 0.65),
                self.point(a, 3.6, self.deck_height - 0.65),
                0.23,
                0.28,
                P.STEEL,
            )
        for i in range(round(self.length / 0.85)):
            x = -half + i * 0.85
            m.beam(
                self.point(x, -2.5, self.deck_height + 0.1),
                self.point(x, 2.5, self.deck_height + 0.1),
                0.23,
                0.16,
                "#9b8d6d",
                stroke=None,
            )
        # Two running tracks: four rails and outside conductor rails.
        for y in (-2.4, -0.96, 0.96, 2.4, -2.8, 2.8):
            for i in range(round(self.length / 3)):
                a = -half + i * 3
                b = min(half, a + 3)
                m.beam(
                    self.point(a, y, self.deck_height + 0.23),
                    self.point(b, y, self.deck_height + 0.23),
                    0.10,
                    0.16,
                    P.STEEL_LIGHT,
                    stroke=None,
                )
        return m


@dataclass
class BridgeSection:
    railway: Railway
    start: float
    end: float
    panels: int = 5

    def build(self) -> Mesh:
        m = Mesh("BridgeSection")
        r, a, b = self.railway, self.start, self.end
        lower = r.deck_height - 0.7
        top = lambda t: r.deck_height + 1.65 + 0.6 * math.sin(math.pi * t)
        for side in (-1, 1):
            y = side * (r.width / 2 + 0.08)
            for i in range(self.panels):
                u, v = i / self.panels, (i + 1) / self.panels
                x1, x2 = a + (b - a) * u, a + (b - a) * v
                p1, p2 = r.point(x1, y, lower), r.point(x2, y, lower)
                q1, q2 = r.point(x1, y, top(u)), r.point(x2, y, top(v))
                m.beam(p1, p2, 0.23, 0.24, P.STEEL)
                m.beam(q1, q2, 0.24, 0.22, P.STEEL_LIGHT)
                m.beam(p1, q1, 0.16, 0.18, P.STEEL_LIGHT)
                m.beam(p1, q2, 0.17, 0.19, P.STEEL)
                m.beam(q1, p2, 0.12, 0.14, P.STEEL_LIGHT)
                # Riveted gusset plates at each node (real geometry).
                for zz in (lower, top(u)):
                    center = r.point(x1, y, zz)
                    t = pose(center, r.tangent(x1))
                    f = m.face(
                        [
                            t(Vec3(-0.28, side * 0.13, -0.20)),
                            t(Vec3(0.28, side * 0.13, -0.20)),
                            t(Vec3(0.28, side * 0.13, 0.20)),
                            t(Vec3(-0.28, side * 0.13, 0.20)),
                        ],
                        P.STEEL_DARK,
                        two_sided=True,
                        stroke=None,
                    )
                    for dx in (-0.15, 0.15):
                        m.detail(
                            f,
                            [
                                t(Vec3(dx - 0.035, side * 0.14, -0.035)),
                                t(Vec3(dx + 0.035, side * 0.14, -0.035)),
                                t(Vec3(dx + 0.035, side * 0.14, 0.035)),
                                t(Vec3(dx - 0.035, side * 0.14, 0.035)),
                            ],
                            P.STEEL_LIGHT,
                        )
            m.beam(r.point(b, y, lower), r.point(b, y, top(1)), 0.18, 0.20, P.STEEL_LIGHT)
        # Braced cross beams visible from below and on the aerial view.
        for x in (a, (a + b) / 2, b):
            m.beam(r.point(x, -3.4, lower), r.point(x, 3.4, lower), 0.22, 0.32, P.STEEL)
        m.beam(r.point(a, -3.2, lower - 0.08), r.point(b, 3.2, lower - 0.08), 0.14, 0.12, P.STEEL)
        m.beam(r.point(a, 3.2, lower - 0.08), r.point(b, -3.2, lower - 0.08), 0.14, 0.12, P.STEEL)
        return m


@dataclass
class MetroCar:
    position: Vec3
    angle: float = 0
    length: float = 13.6
    width: float = 2.6
    height: float = 3.15
    cab: int = 0  # -1 rear cab, +1 front cab, 0 intermediate
    number: int = 0

    def build(self) -> Mesh:
        m, t = Mesh(f"MetroCar-{self.number + 1:02d}"), pose(self.position, self.angle)
        half, w, h = self.length / 2, self.width / 2, self.height
        # Rubber-tired bogies, skirt and coupling hardware.
        # Short sections avoid a long chassis face painting over a distant door.
        chassis_segments = 18
        chassis_length = self.length - 0.6
        for i in range(chassis_segments):
            x = -chassis_length / 2 + chassis_length * (i + 0.5) / chassis_segments
            m.box(
                Vec3(x, 0, 0.05),
                Vec3(chassis_length / chassis_segments, self.width - 0.15, 0.45),
                P.STEEL_DARK,
                transform=t,
                stroke=None,
            )
        for x in (-half + 2.5, half - 2.5):
            m.box(Vec3(x, 0, -0.35), Vec3(2.3, 2, 0.6), "#293c39", transform=t)
            for side in (-1, 1):
                for xx in (x - 0.65, x + 0.65):
                    m.box(Vec3(xx, side * 1, -0.43), Vec3(0.7, 0.35, 0.75), "#263430", transform=t)
        # Side faces are segmented and windows are attached to those faces.
        count = 18
        for side in (-1, 1):
            y = side * w
            for i in range(count):
                xa = -half + 0.25 + (self.length - 0.5) * i / count
                xb = -half + 0.25 + (self.length - 0.5) * (i + 1) / count
                f = m.face(
                    [
                        t(Vec3(xa, y, 0.3)),
                        t(Vec3(xb, y, 0.3)),
                        t(Vec3(xb, y, h - 0.32)),
                        t(Vec3(xa, y, h - 0.32)),
                    ],
                    "#e1e5d9",
                    normal=t(Vec3(0, side, 0)) - self.position,
                    stroke=None,
                )
                rect = lambda x1, x2, z1, z2: [
                    t(Vec3(x1, y, z1)),
                    t(Vec3(x2, y, z1)),
                    t(Vec3(x2, y, z2)),
                    t(Vec3(x1, y, z2)),
                ]
                m.detail(f, rect(xa, xb, 0.48, 1.28), P.TEAL)
                # Three double doors per car; six tall door panes.
                doors = (2, 3, 8, 9, 14, 15)
                door = i in doors
                z1 = 0.75 if door else 1.43
                z2 = h - 0.52
                margin = 0.10 if door else 0.07
                m.detail(f, rect(xa + margin, xb - margin, z1, z2), P.GLASS)
                m.detail(
                    f,
                    [
                        t(Vec3(xa + margin + 0.04, y, z1 + 0.12)),
                        t(Vec3(xa + margin + 0.04, y, z2 - 0.08)),
                    ],
                    None,
                    "#779e97",
                    0.055,
                )
                if door:
                    for x in (xa + 0.025, xb - 0.025):
                        m.detail(
                            f, [t(Vec3(x, y, 0.45)), t(Vec3(x, y, h - 0.4))], None, P.TEAL, 0.055
                        )
                    m.detail(f, rect(xb - 0.14, xb - 0.10, 0.94, 1.09), "#dde5d5")
                else:
                    m.detail(f, rect(xa, xb, 0.31, 0.40), "#abbcb2")
            m.beam(
                t(Vec3(-half + 0.15, y, h - 0.35)),
                t(Vec3(half - 0.15, y, h - 0.35)),
                0.11,
                0.10,
                P.TEAL,
                stroke=None,
            )
        # Roof has three facets and vents rather than a flat slab.
        cross = ((-w, h - 0.3), (-w * 0.7, h), (w * 0.7, h), (w, h - 0.3))
        for i in range(count):
            xa = -half + 0.2 + (self.length - 0.4) * i / count
            xb = -half + 0.2 + (self.length - 0.4) * (i + 1) / count
            for j in range(3):
                yy, zz = cross[j]
                yy2, zz2 = cross[j + 1]
                m.face(
                    [
                        t(Vec3(xa, yy, zz)),
                        t(Vec3(xb, yy, zz)),
                        t(Vec3(xb, yy2, zz2)),
                        t(Vec3(xa, yy2, zz2)),
                    ],
                    "#cbd3c6",
                    stroke=None,
                )
        for x in (-3.8, 0, 3.8):
            m.box(Vec3(x, 0, h + 0.08), Vec3(1.4, 1, 0.18), "#91a69e", transform=t)
            for i in range(4):
                m.line(
                    [
                        t(Vec3(x - 0.5 + i * 0.33, -0.4, h + 0.18)),
                        t(Vec3(x - 0.5 + i * 0.33, 0.4, h + 0.18)),
                    ],
                    P.STEEL_DARK,
                    0.045,
                )
        for end in (-1, 1):
            xx = end * half
            f = m.face(
                [
                    t(Vec3(xx, -w, 0.3)),
                    t(Vec3(xx, w, 0.3)),
                    t(Vec3(xx, w, h - 0.3)),
                    t(Vec3(xx, w * 0.7, h)),
                    t(Vec3(xx, -w * 0.7, h)),
                    t(Vec3(xx, -w, h - 0.3)),
                ],
                P.TEAL,
                normal=t(Vec3(end, 0, 0)) - self.position,
                stroke=None,
            )
            rect = lambda y1, y2, z1, z2: [
                t(Vec3(xx, y1, z1)),
                t(Vec3(xx, y2, z1)),
                t(Vec3(xx, y2, z2)),
                t(Vec3(xx, y1, z2)),
            ]
            if end == self.cab:
                m.detail(f, rect(-w + 0.2, w - 0.2, 1.35, h - 0.42), P.GLASS)
                m.detail(f, [t(Vec3(xx, 0, 1.35)), t(Vec3(xx, 0, h - 0.42))], None, P.TEAL, 0.075)
                for yy in (-0.85, 0.85):
                    m.detail(f, rect(yy - 0.12, yy + 0.12, 0.75, 0.94), "#f3e7b4")
                m.detail(f, rect(-0.45, 0.45, h - 0.33, h - 0.14), "#dedbb8")
            else:
                m.detail(f, rect(-0.55, 0.55, 0.7, h - 0.45), P.STEEL_DARK)
                m.detail(f, rect(-0.4, 0.4, 1.55, h - 0.65), P.GLASS)
            m.box(Vec3(xx + end * 0.12, 0, 0.0), Vec3(0.35, 0.5, 0.18), P.STEEL_DARK, transform=t)
        return m


@dataclass
class MetroTrain:
    railway: Railway
    center: float = -7
    cars: int = 5
    car_length: float = 13.6
    gap: float = 0.5
    track_offset: float = -1.68

    def build(self) -> Mesh:
        m = Mesh("MetroTrain")
        for i in range(self.cars):
            x = self.center + (i - (self.cars - 1) / 2) * (self.car_length + self.gap)
            p = self.railway.point(x, self.track_offset, self.railway.deck_height + 1.15)
            cab = -1 if i == 0 else (1 if i == self.cars - 1 else 0)
            m.extend(
                MetroCar(p, self.railway.tangent(x), self.car_length, cab=cab, number=i).build()
            )
        return m


@dataclass
class ElevatedMetro:
    railway: Railway = field(default_factory=Railway)
    spans: int = 11
    train: bool = True

    def build(self) -> Mesh:
        m = Mesh("ElevatedMetro")
        r = self.railway
        span = r.length / self.spans
        for i in range(self.spans):
            a = -r.length / 2 + i * span
            m.extend(BridgeSection(r, a, a + span).build())
        for i in range(self.spans + 1):
            x = -r.length / 2 + i * span
            for side in (-1, 1):
                m.extend(
                    Column(
                        r.point(x, side * 2.85, 0.0),
                        r.deck_height - 0.68,
                        0.42,
                        P.STEEL_LIGHT,
                        iron=True,
                    ).build()
                )
                m.beam(
                    r.point(x, side * 2.85, r.deck_height - 1.5),
                    r.point(x, side * 3.6, r.deck_height - 0.65),
                    0.3,
                    0.3,
                    P.STEEL,
                )
        m.extend(r.build())
        if self.train:
            m.extend(MetroTrain(r).build())
        return m
