"""The square, rectangular basin, quays, fountain and deterministic trees."""

import math
import random
from dataclasses import dataclass, field

from . import palette as P
from .geometry import Mesh, Vec3, pose


@dataclass
class Tree:
    position: Vec3
    height: float = 13
    radius: float = 2.6
    seed: int = 0
    poplar: bool = False

    def build(self) -> Mesh:
        m = Mesh("Poplar" if self.poplar else "PlaneTree")
        rng = random.Random(self.seed)
        p, h, r = self.position, self.height, self.radius
        trunkh = h * 0.43
        m.cylinder(p, r * 0.09, trunkh, "#7c7356", 9, stroke=None)
        for i in range(4):
            a = i * math.pi / 2 + rng.uniform(-0.3, 0.3)
            m.beam(
                p + Vec3(0, 0, trunkh * 0.68),
                p + Vec3(r * 0.5 * math.cos(a), r * 0.5 * math.sin(a), trunkh + 1),
                0.14,
                0.13,
                "#7c7356",
                stroke=None,
            )
        rings, sides = 7, 12
        base = h * 0.29
        crown = h - base
        nodes = []
        phase = rng.random() * math.tau
        for j in range(rings + 1):
            lat = math.pi * j / rings
            z = base + crown * (1 - math.cos(lat)) / 2
            rr = r * math.sin(lat) * (1.05 if not self.poplar else 0.82)
            nodes.append(
                [
                    p
                    + Vec3(
                        rr * math.cos(i * math.tau / sides + phase) * rng.uniform(0.84, 1.13),
                        rr * math.sin(i * math.tau / sides + phase) * rng.uniform(0.84, 1.13),
                        z + (rng.uniform(-0.35, 0.35) if j not in (0, rings) else 0),
                    )
                    for i in range(sides)
                ]
            )
        for j in range(rings):
            for i in range(sides):
                ni = (i + 1) % sides
                # Outward winding on the bottom-to-top canopy rings.
                vertices = (nodes[j][i], nodes[j][ni], nodes[j + 1][ni], nodes[j + 1][i])
                color = P.LEAVES[rng.randrange(len(P.LEAVES))]
                if j in (0, rings - 1):
                    m.face(vertices, color, stroke=None, two_sided=True)
                else:
                    m.face(vertices[:3], color, stroke=None, two_sided=True)
                    m.face(
                        (vertices[0], vertices[2], vertices[3]),
                        P.LEAVES[rng.randrange(len(P.LEAVES))],
                        stroke=None,
                        two_sided=True,
                    )
        return m


@dataclass
class TreeRow:
    start: Vec3
    end: Vec3
    count: int = 10
    height: float = 12
    radius: float = 2.5
    seed: int = 10
    poplar: bool = False

    def build(self) -> Mesh:
        if self.count < 1:
            raise ValueError("A tree row must contain at least one tree")
        m = Mesh("TreeRow")
        rng = random.Random(self.seed)
        for i in range(self.count):
            fraction = i / (self.count - 1) if self.count > 1 else 0.5
            pos = self.start + (self.end - self.start) * fraction
            m.extend(
                Tree(
                    pos,
                    self.height * rng.uniform(0.9, 1.1),
                    self.radius * rng.uniform(0.9, 1.08),
                    self.seed * 100 + i,
                    self.poplar,
                ).build()
            )
        return m


@dataclass
class Fountain:
    position: Vec3 = field(default_factory=lambda: Vec3(0, 30, 0))
    size: float = 15
    jets: int = 16

    def build(self) -> Mesh:
        m, p = Mesh("Fountain"), self.position
        half = (self.size - 1) / 2
        segments = 14
        # Tiled shallow water and segmented curbs give correct far-edge overlap.
        # There is no enormous hidden floor face under the water surface.
        for i in range(segments):
            xa = -half + 2 * half * i / segments
            xb = -half + 2 * half * (i + 1) / segments
            for j in range(segments):
                ya = -half + 2 * half * j / segments
                yb = -half + 2 * half * (j + 1) / segments
                m.face(
                    [
                        p + Vec3(xa, ya, 0.38),
                        p + Vec3(xb, ya, 0.38),
                        p + Vec3(xb, yb, 0.38),
                        p + Vec3(xa, yb, 0.38),
                    ],
                    "#698879",
                    stroke=None,
                )
            for side in (-1, 1):
                pos = (xa + xb) / 2
                for q, size in (
                    (Vec3(side * (half + 0.4), pos, 0.52), Vec3(0.65, xb - xa, 0.55)),
                    (Vec3(pos, side * (half + 0.4), 0.52), Vec3(xb - xa, 0.65, 0.55)),
                ):
                    m.box(p + q, size, P.STONE_LIGHT, stroke=None)
                for q, size in (
                    (Vec3(side * (half + 0.5), pos, 0.18), Vec3(1, xb - xa, 0.36)),
                    (Vec3(pos, side * (half + 0.5), 0.18), Vec3(xb - xa, 1, 0.36)),
                ):
                    m.box(p + q, size, P.STONE_DARK, stroke=None)
        m.cylinder(p + Vec3(0, 0, 0.45), 2.8, 0.6, P.STONE_LIGHT, 40)
        m.cylinder(p + Vec3(0, 0, 1.07), 2.1, 0.02, P.RECESS, 40)
        m.ring(p, 2.1, 2.9, 1.09, 1.09, P.STONE_LIGHT, 48)
        for i in range(self.jets):
            a = i * math.tau / self.jets
            start = p + Vec3(5.6 * math.cos(a), 5.6 * math.sin(a), 0.4)
            end = p + Vec3(2.8 * math.cos(a + 0.25), 2.8 * math.sin(a + 0.25), 0.6)
            curve = []
            for j in range(15):
                t = j / 14
                curve.append(start * (1 - t) + end * t + Vec3(0, 0, 2.8 * math.sin(math.pi * t)))
            m.line(curve, "#e6ebd5", 0.12, bias=0.08)
            m.line([q + Vec3(0.06, 0.06, 0) for q in curve], "#a9c5b5", 0.045)
        return m


@dataclass
class Canal:
    width: float = 38
    start: float = 44
    end: float = 122
    quay_width: float = 17
    water_level: float = -0.65

    @property
    def water_outline(self) -> tuple[Vec3, ...]:
        x = self.width / 2
        return (
            Vec3(-x, self.start, self.water_level),
            Vec3(x, self.start, self.water_level),
            Vec3(x, self.end, self.water_level),
            Vec3(-x, self.end, self.water_level),
        )

    def ground(self) -> Mesh:
        m = Mesh("BassinDeLaVillette", "ground")
        m.face(self.water_outline, P.WATER, stroke=P.STEEL_DARK, shade=False)
        return m

    def build(self) -> Mesh:
        m = Mesh("CanalQuays")
        x = self.width / 2
        # The raised rectangular banks and strips beside the basin.
        for side in (-1, 1):
            # Thin sections keep the banks from covering water reflections.
            for i in range(13):
                y = self.start + (self.end - self.start) * (i + 0.5) / 13
                m.box(
                    Vec3(side * (x + self.quay_width / 2), y, -0.3),
                    Vec3(self.quay_width, (self.end - self.start) / 13, 0.6),
                    P.PAVING,
                    stroke=None,
                )
                m.box(
                    Vec3(side * (x + 0.25), y, 0.12),
                    Vec3(0.5, (self.end - self.start) / 13, 0.32),
                    P.STONE_LIGHT,
                    stroke=None,
                )
            # Waterside cobbles and lamp rhythm.
            for y in range(int(self.start) + 5, int(self.end), 11):
                m.line(
                    [
                        Vec3(side * (x + 0.65), y, 0.03),
                        Vec3(side * (x + self.quay_width - 0.8), y, 0.03),
                    ],
                    P.STONE_DARK,
                    0.04,
                )
                m.extend(LampPost(Vec3(side * (x + 2.5), y, 0), 4.6).build())
        # Broad descending stairs at the head; side handrails.
        for i in range(10):
            y = 38.4 + i * 0.59
            z = 0.25 - i * 0.09
            m.box(Vec3(0, y, z), Vec3(16, 0.60, 0.18), P.STONE_LIGHT, stroke=None)
            m.line([Vec3(-8, y - 0.28, z + 0.1), Vec3(8, y - 0.28, z + 0.1)], P.STONE_DARK, 0.055)
        for side in (-1, 1):
            m.beam(
                Vec3(side * 8.3, 38.3, 1.05), Vec3(side * 8.3, 44, 0.2), 0.09, 0.09, P.STEEL_DARK
            )
        # Diagonal spillway ribs echo the pale sloped structure in reference 3.
        for side in (-1, 1):
            for j in range(5):
                xx = side * (10.7 + j * 1.4)
                m.beam(Vec3(xx, 39.1, 0.30), Vec3(xx, 45.5, -0.55), 0.65, 0.3, P.STONE_LIGHT)
        return m


@dataclass
class LampPost:
    position: Vec3
    height: float = 5.6

    def build(self) -> Mesh:
        m, p = Mesh("LampPost"), self.position
        m.cylinder(p, 0.18, 0.25, P.STEEL_DARK, 8)
        m.cylinder(p + Vec3(0, 0, 0.25), 0.06, self.height - 0.55, P.STEEL_DARK, 6)
        m.box(p + Vec3(0, 0, self.height - 0.05), Vec3(0.55, 0.55, 0.65), "#ddd9b4")
        m.cylinder(p + Vec3(0, 0, self.height + 0.3), 0.43, 0.12, P.STEEL_DARK, 8)
        return m


@dataclass
class Square:
    seed: int = 7

    def ground(self) -> Mesh:
        m = Mesh("PlaceDeLaBatailleDeStalingrad", "ground")
        base = m.face(
            [
                Vec3(-88, -85, -0.08),
                Vec3(88, -85, -0.08),
                Vec3(88, 123, -0.08),
                Vec3(-88, 123, -0.08),
            ],
            "#dfd8c3",
            stroke=None,
            shade=False,
        )
        base.owner = "SiteBase"
        m.face(
            [Vec3(-87, -75, 0), Vec3(87, -75, 0), Vec3(87, -39, 0), Vec3(-87, -39, 0)],
            "#b7b6a4",
            stroke=None,
            shade=False,
        )
        m.face(
            [Vec3(-45, -18, 0.01), Vec3(45, -18, 0.01), Vec3(35, 40, 0.01), Vec3(-35, 40, 0.01)],
            P.PAVING,
            stroke=None,
            shade=False,
        )
        for side in (-1, 1):
            m.face(
                [
                    Vec3(side * 38, -19, 0.02),
                    Vec3(side * 49, -19, 0.02),
                    Vec3(side * 42, 40, 0.02),
                    Vec3(side * 32, 40, 0.02),
                ],
                "#969870",
                stroke=None,
                two_sided=True,
                shade=False,
            )
            for x in (side * 28, side * 35):
                m.face(
                    [
                        Vec3(x - 2, 48, 0.01),
                        Vec3(x + 2, 48, 0.01),
                        Vec3(x + 2, 121, 0.01),
                        Vec3(x - 2, 121, 0.01),
                    ],
                    "#8d9470",
                    stroke=None,
                    shade=False,
                )
        # Large paving rectangles and promenade lines.
        for y in (-12, -2, 8, 18, 28, 38):
            extent = 45 - (y + 18) * 10 / 58
            m.line([Vec3(-extent, y, 0.04), Vec3(extent, y, 0.04)], "#b9ac8d", 0.045)
        for x in range(-30, 31, 10):
            m.line([Vec3(x, -18, 0.04), Vec3(x, 22, 0.04)], "#b9ac8d", 0.045)
        for side in (-1, 1):
            for y in range(-72, -38, 5):
                m.line([Vec3(side * 85, y, 0.03), Vec3(side * 80, y, 0.03)], "#e5e0c8", 0.35)
        return m

    def build(self) -> Mesh:
        m = Mesh("SquareFurniture")
        for side in (-1, 1):
            for y in (-12, 2, 16, 30):
                m.extend(LampPost(Vec3(side * 29, y, 0)).build())
                t = pose(Vec3(side * 32, y, 0), math.pi / 2)
                for zz, yy in ((0.6, 0), (1.2, -0.3)):
                    m.box(Vec3(0, yy, zz), Vec3(2.6, 0.6, 0.12), "#8e805d", transform=t)
                for xx in (-1, 1):
                    m.box(Vec3(xx, 0, 0.3), Vec3(0.12, 0.55, 0.6), P.STEEL_DARK, transform=t)
        return m
