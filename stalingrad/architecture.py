"""Neoclassical parts of Ledoux's Rotonde, plus a quiet Parisian backdrop."""

import math
from dataclasses import dataclass, field

from . import palette as P
from .geometry import Mesh, Vec3, pose


@dataclass
class Column:
    position: Vec3
    height: float = 5.7
    radius: float = 0.42
    material: str = P.STONE_LIGHT
    iron: bool = False

    def build(self) -> Mesh:
        m = Mesh("IronColumn" if self.iron else "TuscanColumn")
        r, h, p = self.radius, self.height, self.position
        m.box(p + Vec3(0, 0, 0.18), Vec3(r * 3, r * 3, 0.36), self.material)
        m.cylinder(p + Vec3(0, 0, 0.36), r * 1.3, 0.2, self.material, 16)
        # A taper and narrow facets give Tuscan shafts / fluted iron columns.
        n = 16 if self.iron else 20
        for i in range(n):
            a, b = i * math.tau / n, (i + 1) * math.tau / n
            pt = lambda t, z, rr: p + Vec3(rr * math.cos(t), rr * math.sin(t), z)
            f = m.face(
                (
                    pt(a, 0.56, r),
                    pt(b, 0.56, r),
                    pt(b, h - 0.65, r * 0.86),
                    pt(a, h - 0.65, r * 0.86),
                ),
                self.material,
                stroke=None,
            )
            if self.iron and i % 2 == 0:
                m.detail(
                    f,
                    (pt((a + b) / 2, 0.8, r), pt((a + b) / 2, h - 0.8, r * 0.87)),
                    None,
                    P.STEEL_DARK,
                    0.055,
                )
        m.cylinder(p + Vec3(0, 0, h - 0.66), r * 1.15, 0.18, self.material, 16)
        m.cylinder(p + Vec3(0, 0, h - 0.48), r * 1.45, 0.2, self.material, 16)
        m.box(p + Vec3(0, 0, h - 0.13), Vec3(r * 3.2, r * 3.2, 0.26), self.material)
        if self.iron:
            for z in (h * 0.38, h * 0.64):
                m.cylinder(p + Vec3(0, 0, z), r * 1.09, 0.16, self.material, 16)
        return m


@dataclass
class Pediment:
    position: Vec3
    width: float = 23.5
    rise: float = 2.6
    depth: float = 1.3
    angle: float = 0

    def build(self) -> Mesh:
        m, t = Mesh("Pediment"), pose(self.position, self.angle)
        w, h, d = self.width / 2, self.rise, self.depth / 2
        m.face([t(Vec3(-w, d, 0)), t(Vec3(0, d, h)), t(Vec3(w, d, 0))], P.STONE_LIGHT)
        m.face([t(Vec3(w, -d, 0)), t(Vec3(0, -d, h)), t(Vec3(-w, -d, 0))], P.STONE)
        m.face(
            [t(Vec3(-w, -d, 0)), t(Vec3(0, -d, h)), t(Vec3(0, d, h)), t(Vec3(-w, d, 0))], P.STONE
        )
        m.face([t(Vec3(0, -d, h)), t(Vec3(w, -d, 0)), t(Vec3(w, d, 0)), t(Vec3(0, d, h))], P.STONE)
        for y in (-d - 0.12, d + 0.12):
            m.beam(t(Vec3(-w, y, 0)), t(Vec3(0, y, h)), 0.3, 0.27, P.STONE_LIGHT)
            m.beam(t(Vec3(0, y, h)), t(Vec3(w, y, 0)), 0.3, 0.27, P.STONE_LIGHT)
            m.beam(t(Vec3(-w, y, 0)), t(Vec3(w, y, 0)), 0.35, 0.25, P.STONE_LIGHT)
            m.line(
                [
                    t(Vec3(-w + 1.7, y + 0.015, 0.5)),
                    t(Vec3(0, y + 0.015, h - 0.6)),
                    t(Vec3(w - 1.7, y + 0.015, 0.5)),
                ],
                P.STONE_DARK,
                0.075,
            )
        return m


@dataclass
class Portico:
    position: Vec3
    angle: float = 0
    width: float = 24
    columns: int = 6

    def build(self) -> Mesh:
        m, t = Mesh("Portico"), pose(self.position, self.angle)
        for level in range(3):
            # Box coordinates are local before the portico's rotation.
            m.box(
                Vec3(0, 0, 0.12 + level * 0.18),
                Vec3(self.width + 1.2 - level * 0.4, 4.4 - level * 0.4, 0.24),
                P.STONE,
                transform=t,
            )
        for i in range(self.columns):
            x = -self.width / 2 + 1.2 + i * (self.width - 2.4) / (self.columns - 1)
            m.extend(Column(t(Vec3(x, 1, 0.5)), 6.1, 0.46).build())
        for z, h, w, depth in (
            (6.6, 0.4, self.width + 1, 3.6),
            (7.1, 0.6, self.width + 1.4, 3.9),
            (7.55, 0.25, self.width + 2, 4.4),
        ):
            m.box(Vec3(0, 0, z), Vec3(w, depth, h), P.STONE_LIGHT, transform=t)
        m.extend(Pediment(t(Vec3(0, 1.9, 7.7)), self.width + 2, 2.65, 1, self.angle).build())
        return m


def window_details(
    m: Mesh,
    f,
    t,
    x: float,
    z: float,
    w: float,
    h: float,
    y: float,
    *,
    bars: int = 2,
    balcony: bool = False,
) -> None:
    rect = lambda xa, xb, za, zb: [
        t(Vec3(xa, y, za)),
        t(Vec3(xb, y, za)),
        t(Vec3(xb, y, zb)),
        t(Vec3(xa, y, zb)),
    ]
    m.detail(f, rect(x - w / 2 - 0.12, x + w / 2 + 0.12, z - 0.1, z + h + 0.12), P.STONE_DARK)
    m.detail(f, rect(x - w / 2, x + w / 2, z, z + h), P.RECESS)
    for i in range(1, bars + 1):
        xx = x - w / 2 + w * i / (bars + 1)
        m.detail(f, [t(Vec3(xx, y, z)), t(Vec3(xx, y, z + h))], None, P.STONE_DARK, 0.07)
    for zz in (z + h * 0.35, z + h * 0.7):
        m.detail(
            f, [t(Vec3(x - w / 2, y, zz)), t(Vec3(x + w / 2, y, zz))], None, P.STONE_DARK, 0.06
        )
    if balcony:
        for zz in (z - 0.1, z + 0.6):
            m.detail(
                f, [t(Vec3(x - w * 0.7, y, zz)), t(Vec3(x + w * 0.7, y, zz))], None, P.INK, 0.055
            )
        for i in range(8):
            xx = x - w * 0.7 + w * 1.4 * i / 7
            m.detail(f, [t(Vec3(xx, y, z - 0.1)), t(Vec3(xx, y, z + 0.6))], None, P.INK, 0.045)


@dataclass
class Arcade:
    position: Vec3
    radius: float = 11.5
    bays: int = 20

    def build(self) -> Mesh:
        m, r = Mesh("RotondeArcade"), self.radius
        pt = lambda a, z, rr=r: self.position + Vec3(rr * math.cos(a), rr * math.sin(a), z)
        half = math.pi / self.bays
        opening = half * 0.79
        for i in range(self.bays):
            a = i * math.tau / self.bays
            # Dark recessed inner wall is visible through actual arch openings.
            left, right = a - half, a + half
            inner = m.face(
                [
                    pt(left, 8, 10.15),
                    pt(right, 8, 10.15),
                    pt(right, 15, 10.15),
                    pt(left, 15, 10.15),
                ],
                P.STONE_DARK,
                stroke=None,
            )
            t = lambda p, aa=a: (
                self.position
                + Vec3(
                    10.17 * math.cos(aa) - p.x * math.sin(aa),
                    10.17 * math.sin(aa) + p.x * math.cos(aa),
                    p.z,
                )
            )
            window_details(m, inner, t, 0, 9.1, 1.25, 3.3, 0, bars=2, balcony=True)
            # Spandrels follow a semicircle in the tangent plane.
            for j in range(12):
                aa = a - opening + 2 * opening * j / 12
                bb = a - opening + 2 * opening * (j + 1) / 12
                archz = lambda angle: (
                    11.5 + math.sqrt(max(0, (r * opening) ** 2 - (r * (angle - a)) ** 2))
                )
                za, zb = archz(aa), archz(bb)
                f = m.face(
                    [pt(aa, za), pt(bb, zb), pt(bb, 15.1), pt(aa, 15.1)], P.STONE, stroke=None
                )
                m.detail(f, [pt(aa, za), pt(bb, zb)], None, P.STONE_DARK, 0.11)
                # Intrados: thickness gives every arch a visible underside.
                m.face(
                    [pt(aa, za, 10.7), pt(bb, zb, 10.7), pt(bb, zb), pt(aa, za)],
                    P.STONE_DARK,
                    stroke=None,
                    two_sided=True,
                )
            for aa, bb in ((a - half, a - opening), (a + opening, a + half)):
                m.face([pt(aa, 8), pt(bb, 8), pt(bb, 15.1), pt(aa, 15.1)], P.STONE, stroke=None)
            column_angle = a + half
            m.extend(Column(pt(column_angle, 8, 11.7), 3.8, 0.29).build())
        return m


@dataclass
class Rotonde:
    position: Vec3 = field(default_factory=lambda: Vec3(0, -31, 0))
    radius: float = 11.5
    bays: int = 20

    def build(self) -> Mesh:
        m, p, r = Mesh("Rotonde"), self.position, self.radius
        m.box(p + Vec3(0, 0, 0.25), Vec3(30, 28, 0.5), P.STONE_DARK)
        # Four faces, broken into bays so windows remain attached to stone.
        for angle, width, depth in (
            (0, 28, 12),
            (math.pi, 28, 12),
            (math.pi / 2, 24, 14),
            (-math.pi / 2, 24, 14),
        ):
            t = pose(p, angle)
            for i in range(7):
                xa = -width / 2 + width * i / 7
                xb = -width / 2 + width * (i + 1) / 7
                f = m.face(
                    [
                        t(Vec3(xa, depth, 0.5)),
                        t(Vec3(xb, depth, 0.5)),
                        t(Vec3(xb, depth, 7.1)),
                        t(Vec3(xa, depth, 7.1)),
                    ],
                    P.STONE,
                    normal=t(Vec3(0, 1, 0)) - p,
                    stroke=None,
                )
                window_details(m, f, t, (xa + xb) / 2, 1.1, 1.35, 4.8, depth, bars=2)
                for zz in (1, 2.3, 3.6, 4.9, 6.2):
                    m.detail(
                        f,
                        [t(Vec3(xa, depth, zz)), t(Vec3(xb, depth, zz))],
                        None,
                        P.STONE_DARK,
                        0.028,
                    )
            m.box(
                Vec3(0, 0, 7.15),
                Vec3(width + 0.6, depth * 2 + 0.3, 0.35),
                P.STONE_LIGHT,
                transform=t,
            )
        # Four porticoes are separate, reusable structures.
        for angle, offset, width in (
            (0, 14, 24),
            (math.pi, 14, 24),
            (math.pi / 2, 16, 20),
            (-math.pi / 2, 16, 20),
        ):
            t = pose(p, angle)
            m.extend(Portico(t(Vec3(0, offset, 0)), angle, width, 6).build())
        # Square lower roof surrounding the cylinder.
        m.face(
            [
                p + Vec3(-14, -12, 7.5),
                p + Vec3(14, -12, 7.5),
                p + Vec3(14, 12, 7.5),
                p + Vec3(-14, 12, 7.5),
            ],
            P.ZINC,
            stroke=None,
        )
        m.extend(Arcade(p, r, self.bays).build())
        for z, height, rr in (
            (7.7, 0.4, r + 0.35),
            (14.8, 0.45, r + 0.18),
            (20.1, 0.36, r + 0.2),
            (20.55, 0.22, r + 0.7),
            (20.8, 0.33, r + 0.8),
        ):
            m.cylinder(p + Vec3(0, 0, z), rr, height, P.STONE_LIGHT, 80, stroke=None, caps=False)
        # Attic drum: one small square window per bay, carved stone joints.
        for i in range(self.bays * 3):
            a, b = i * math.tau / (self.bays * 3), (i + 1) * math.tau / (self.bays * 3)
            pt = lambda aa, zz: p + Vec3(r * math.cos(aa), r * math.sin(aa), zz)
            f = m.face(
                [pt(a, 15.15), pt(b, 15.15), pt(b, 20.55), pt(a, 20.55)], P.STONE, stroke=None
            )
            if i % 3 == 1:
                aa = (a + b) / 2
                t = lambda q, aa=aa: (
                    p
                    + Vec3(
                        r * math.cos(aa) - q.x * math.sin(aa),
                        r * math.sin(aa) + q.x * math.cos(aa),
                        q.z,
                    )
                )
                window_details(m, f, t, 0, 17.6, 0.72, 1.15, 0, bars=0)
            for zz in (16.1, 17.15, 18.2, 19.25):
                m.detail(f, [pt(a, zz), pt(b, zz)], None, P.STONE_DARK, 0.025)
        # An annular zinc roof and open central courtyard, not a solid disk.
        m.ring(p, 3.6, r + 0.6, 21.12, 21.55, P.ZINC, 80)
        m.ring(p, 3.6, 3.95, 21.55, 21.55, P.STONE_LIGHT, 64)
        for i in range(40):
            a, b = i * math.tau / 40, (i + 1) * math.tau / 40
            pt = lambda aa, z: p + Vec3(3.6 * math.cos(aa), 3.6 * math.sin(aa), z)
            m.face([pt(b, 8), pt(a, 8), pt(a, 21.55), pt(b, 21.55)], P.STONE_DARK, stroke=None)
        m.cylinder(p + Vec3(0, 0, 7.8), 3.55, 0.04, P.RECESS, 40)
        for i in range(40):
            a = i * math.tau / 40
            m.line(
                [
                    p + Vec3(4 * math.cos(a), 4 * math.sin(a), 21.55),
                    p + Vec3((r + 0.6) * math.cos(a), (r + 0.6) * math.sin(a), 21.14),
                ],
                "#8c9d94",
                0.038,
            )
        return m


@dataclass
class ParisBlock:
    position: Vec3
    width: float = 24
    depth: float = 13
    height: float = 22
    angle: float = 0
    seed: int = 1

    def build(self) -> Mesh:
        m, t = Mesh("ParisBlock"), pose(self.position, self.angle)
        w, d, h = self.width, self.depth, self.height
        colors = ("#cfccb9", "#d9d1b9", "#c8c4b2", "#c4c7b9")
        color = colors[self.seed % len(colors)]
        for ang, length, depth in (
            (0, w, d / 2),
            (math.pi, w, d / 2),
            (math.pi / 2, d, w / 2),
            (-math.pi / 2, d, w / 2),
        ):
            ft = pose(self.position, self.angle + ang)
            bays = max(2, round(length / 3.4))
            for i in range(bays):
                xa, xb = -length / 2 + length * i / bays, -length / 2 + length * (i + 1) / bays
                f = m.face(
                    [
                        ft(Vec3(xa, depth, 0)),
                        ft(Vec3(xb, depth, 0)),
                        ft(Vec3(xb, depth, h)),
                        ft(Vec3(xa, depth, h)),
                    ],
                    color,
                    normal=ft(Vec3(0, 1, 0)) - self.position,
                    stroke=None,
                )
                for floor in range(5):
                    window_details(
                        m,
                        f,
                        ft,
                        (xa + xb) / 2,
                        1.2 + floor * (h - 2) / 5,
                        1.2,
                        2.35,
                        depth,
                        bars=1,
                        balcony=floor in (1, 4),
                    )
                for zz in (h * 0.25, h * 0.78, h - 0.3):
                    m.detail(
                        f, [ft(Vec3(xa, depth, zz)), ft(Vec3(xb, depth, zz))], None, "#aaa990", 0.10
                    )
        roof = [
            Vec3(-w / 2, -d / 2, h),
            Vec3(w / 2, -d / 2, h),
            Vec3(w / 2, d / 2, h),
            Vec3(-w / 2, d / 2, h),
        ]
        upper = [Vec3(v.x * 0.83, v.y * 0.65, h + 3.6) for v in roof]
        for i in range(4):
            j = (i + 1) % 4
            m.face([t(roof[i]), t(roof[j]), t(upper[j]), t(upper[i])], "#74867f", stroke=None)
        m.face([t(v) for v in upper], "#92a098", stroke=None)
        for i in range(max(2, int(w / 5))):
            xx = -w / 2 + 3 + i * 5
            m.box(Vec3(xx, 0, h + 4), Vec3(0.7, 1.4, 1.4), P.STONE_DARK, transform=t)
            m.box(Vec3(xx, 0, h + 4.8), Vec3(1, 1.7, 0.22), P.STONE, transform=t)
            for side in (-1, 1):
                m.box(Vec3(xx, side * d * 0.37, h + 1.15), Vec3(1.8, 1.3, 1.9), color, transform=t)
                f = m.face(
                    [
                        t(Vec3(xx - 0.55, side * d * 0.37 + side * 0.66, h + 0.7)),
                        t(Vec3(xx + 0.55, side * d * 0.37 + side * 0.66, h + 0.7)),
                        t(Vec3(xx + 0.55, side * d * 0.37 + side * 0.66, h + 1.8)),
                        t(Vec3(xx - 0.55, side * d * 0.37 + side * 0.66, h + 1.8)),
                    ],
                    P.RECESS,
                    two_sided=True,
                    shade=False,
                )
        return m
