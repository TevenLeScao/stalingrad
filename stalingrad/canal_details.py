"""Sparse quay, bathing and lock details from the supplied Villette photographs.

All features are model-space components. Faces serve visibility; explicit
outlines are the pen drawing. No bitmap, white mask or filled shape is exported.
"""

import math
from dataclasses import dataclass

import numpy as np

from .canal_geometry import add_line, surface_quad


@dataclass
class CanalFeature:
    kind: str
    station: float
    footprint: tuple
    zone: str = "water"
    face: int = 1


@dataclass
class Chart:
    path: object
    station: float
    side: int = 1
    rigid: bool = False
    shift: float = 0
    scale: float = 1
    height_lean: float = 0
    face: int = 1
    rigid_frame: object = None

    def point(self, x=0, y=0, z=0):
        x, y, z = x * self.scale, y * self.scale, z * self.scale
        if self.rigid:
            f = self.rigid_frame or self.path.frame(self.station)
            return (
                f.origin
                + f.tangent * (x + self.height_lean * z)
                + f.across * (self.shift + self.side * y)
                + f.normal * (self.face * z)
            )
        point = self.path.point(self.station + x, self.shift + self.side * y, self.face * z)
        return point + self.path.frame(self.station + x).tangent * (self.height_lean * z)


def stroke(mesh, label, chart, points):
    if chart.face < 0:
        label = "underside " + label
    p = add_line(mesh, f"{mesh.owner} / {label}", [chart.point(*p) for p in points])
    p.canal_stations = tuple(
        chart.station if chart.rigid else chart.station + x * chart.scale for x, _, _ in points
    )
    if len(getattr(chart.path, "face_signs", (1,))) == 2:
        p.surface_facing = tuple(
            (chart.rigid_frame or chart.path.frame(s)).normal * chart.face for s in p.canal_stations
        )
    return p


def circle(mesh, label, chart, x, y, radius, z=0.2, opaque=False, n=20):
    points = [
        (x + radius * math.cos(a), y + radius * math.sin(a), z)
        for a in np.linspace(0, math.tau, n + 1)
    ]
    stroke(mesh, label, chart, points)
    if opaque:
        p = mesh.face(
            [chart.point(*p) for p in points[:-1]], "#c3cdc5", stroke=None, two_sided=True
        )
        p.canal_stations = tuple(
            chart.station if chart.rigid else chart.station + x * chart.scale
            for x, _, _ in points[:-1]
        )


def panel(mesh, label, chart, outline, z, opaque=True):
    points = [(*p, z) for p in outline]
    stroke(mesh, label, chart, points + points[:1])
    if opaque:
        before = len(mesh.primitives)
        world = [chart.point(*p) for p in points]
        if chart.rigid:
            mesh.face(world, "#cac4ae", stroke=None, two_sided=True)
        else:
            for i in range(1, len(world) - 1):
                mesh.face(
                    (world[0], world[i], world[i + 1]), "#cac4ae", stroke=None, two_sided=True
                )
        for p in mesh.primitives[before:]:
            p.canal_stations = tuple(
                chart.station if chart.rigid else chart.station + x * chart.scale
                for x, _, _ in points
            )


def solid(mesh, label, chart, outline, bottom, top, lower_outline=None):
    """A real volume: roof, sloping sides and explicit visible pen edges."""
    lower_outline = outline if lower_outline is None else lower_outline
    panel(mesh, label + " top", chart, outline, top)
    lower = [(*p, bottom) for p in lower_outline]
    upper = [(*p, top) for p in outline]
    stroke(mesh, label + " waterline", chart, lower + lower[:1])
    for i in range(len(outline)):
        j = (i + 1) % len(outline)
        corners = [lower[i], lower[j], upper[j], upper[i]]
        before = len(mesh.primitives)
        surface_quad(mesh, [chart.point(*p) for p in corners])
        for primitive in mesh.primitives[before:]:
            primitive.owner = f"{mesh.owner} / {label} sides"
            primitive.canal_stations = tuple(
                chart.station if chart.rigid else chart.station + p[0] * chart.scale
                for p in corners
            )
        stroke(mesh, label + " corners", chart, [lower[i], upper[i]])


def register(mesh, kind, chart, footprint, zone="water"):
    mesh.features.append(
        CanalFeature(
            kind,
            chart.station,
            tuple(
                (
                    (chart.station + x * chart.scale) % chart.path.length,
                    chart.shift + chart.side * y * chart.scale,
                )
                for x, y in footprint
            ),
            zone,
            chart.face,
        )
    )


@dataclass
class Swimmer:
    along: float
    across: float
    pose: str = "crawl"

    def build(self, mesh, chart):
        x, y = self.along, self.across
        circle(mesh, "swimmers", chart, x, y, 0.40, z=0.62, opaque=True)
        stroke(
            mesh,
            "swimmer raised head",
            chart,
            [
                (x + 0.4 * math.cos(a), y, 0.24 + 0.6 * math.sin(a))
                for a in np.linspace(0, math.pi, 13)
            ],
        )
        stroke(
            mesh,
            "swimmers",
            chart,
            [(x - 0.65, y + 0.45, 0.17), (x, y + 0.65, 0.17), (x + 0.65, y + 0.45, 0.17)],
        )
        if self.pose == "crawl":
            stroke(
                mesh,
                "swimmers",
                chart,
                [(x - 0.55, y + 0.5, 0.2), (x - 1.05, y - 0.1, 1.0), (x - 0.75, y - 0.65, 0.24)],
            )
            stroke(
                mesh,
                "swimmers",
                chart,
                [(x + 0.55, y + 0.5, 0.2), (x + 1.1, y + 0.9, 0.22), (x + 1.35, y + 0.45, 0.24)],
            )
        else:
            stroke(mesh, "swimmers", chart, [(x - 0.5, y + 0.5, 0.2), (x - 1.1, y + 0.1, 0.24)])
            stroke(mesh, "swimmers", chart, [(x + 0.5, y + 0.5, 0.2), (x + 1.1, y + 0.1, 0.24)])
        stroke(mesh, "swimmer wakes", chart, [(x - 0.8, y + 1.1, 0.06), (x - 0.3, y + 1.2, 0.06)])
        stroke(mesh, "swimmer wakes", chart, [(x + 0.3, y + 1.25, 0.06), (x + 0.8, y + 1.1, 0.06)])
        register(mesh, "swimmer", chart, [(x - 1.35, y - 0.65), (x + 1.35, y + 1.25)])


@dataclass
class PoolLadder:
    along: float
    side: int
    water_edge: float | None = None

    def build(self, mesh, chart):
        x = self.along
        water = (
            chart.path.water_width_at(chart.station + x * chart.scale) / (2 * chart.scale)
            if self.water_edge is None
            else self.water_edge
        )
        attachment = 0.55 if self.water_edge is None else 0.3
        for dx in (-0.42, 0.42):
            pts = [
                (
                    x + dx,
                    self.side * (water + attachment),
                    0.65 if self.water_edge is None else 0.45,
                ),
                (x + dx, self.side * (water + attachment), 1.5),
                (x + dx, self.side * (water + 0.2), 1.7),
                (x + dx, self.side * (water - 0.4), 1.3),
                (x + dx, self.side * (water - 0.9), 0.0),
                (x + dx, self.side * (water - 1.25), -0.4),
            ]
            stroke(mesh, "pool ladders", chart, pts)
        for offset, z in ((0.25, 0.85), (0.65, 0.25), (1.05, -0.25)):
            stroke(
                mesh,
                "pool ladders",
                chart,
                [
                    (x - 0.42, self.side * (water - offset), z),
                    (x + 0.42, self.side * (water - offset), z),
                ],
            )
        register(
            mesh,
            "pool ladder",
            chart,
            [(x - 0.45, self.side * (water - 1.25)), (x + 0.45, self.side * (water + attachment))],
            "bank",
        )


class BathingPools:
    """Three rectangular swimming cells, narrow pontoons, barriers and bathers."""

    def build(self, mesh, chart):
        half = (
            min(
                chart.path.water_width_at(chart.station + x * chart.scale) / 2
                for x in np.linspace(-13, 13, 27)
            )
            / chart.scale
        )
        lane = half - 0.5
        mesh.landmarks["bathing pools"] = chart.station
        # Two continuous narrow floating walks, segmented along the curve.
        for x in np.arange(-13, 13, 1):
            for side in (-1, 1):
                points = [
                    (x, side * lane, 0.45),
                    (x + 1, side * lane, 0.45),
                    (x + 1, side * (lane + 0.43), 0.45),
                    (x, side * (lane + 0.43), 0.45),
                ]
                before = len(mesh.primitives)
                surface_quad(mesh, [chart.point(*p) for p in points])
                for p in mesh.primitives[before:]:
                    p.canal_stations = (
                        chart.station + x * chart.scale,
                        chart.station + (x + 1) * chart.scale,
                    )
        for side in (-1, 1):
            for y in (side * lane, side * (lane + 0.43)):
                stroke(
                    mesh,
                    "swimming pontoons",
                    chart,
                    [(x, y, 0.45) for x in np.linspace(-13, 13, 64)],
                )
        for x in (-13, -4.4, 4.4, 13):
            panel(
                mesh,
                "swimming pontoons",
                chart,
                [(x - 0.42, -lane), (x + 0.42, -lane), (x + 0.42, lane), (x - 0.42, lane)],
                0.45,
            )
            # Repeated raised safety barriers read differently from rail ties.
            stroke(
                mesh, "pool safety barriers", chart, [(x - 0.3, -lane, 1.25), (x - 0.3, lane, 1.25)]
            )
            for y in np.arange(-lane, lane + 0.1, 0.95):
                stroke(
                    mesh, "pool safety barriers", chart, [(x - 0.3, y, 0.45), (x - 0.3, y, 1.25)]
                )
        for i, x in enumerate((-8.7, 0, 8.7)):
            Swimmer(x - 0.9, -0.75, "crawl").build(mesh, chart)
            Swimmer(x + 1.0, 0.55, "breaststroke").build(mesh, chart)
            PoolLadder(x + 2.6, -1 if i % 2 else 1, water_edge=lane).build(mesh, chart)
        # Life rings hung beside the pool entrances, drawn as real ring strokes.
        for x, side in ((-12, -1), (12, 1)):
            y = side * (half + 0.9)
            circle(mesh, "life rings", chart, x, y, 0.64, z=1.2)
            circle(mesh, "life rings", chart, x, y, 0.30, z=1.22)
        register(mesh, "bathing enclosure", chart, [(-13, -half), (13, half)], "water")


class LockChamber:
    """A narrow water chamber inside the broad canal, bounded by two gates."""

    length = 14.0
    wall_height = 2.2
    maximum_height = 4.6

    def build(self, mesh, chart):
        end = self.length / 2
        outside = (
            min(
                chart.path.water_width_at(chart.station + x) / 2 for x in np.linspace(-end, end, 29)
            )
            - 0.05
        )
        inside = outside * 0.54
        name = f"lock chamber {sum(f.kind == 'lock chamber' and f.face == chart.face for f in mesh.features) + 1}"
        mesh.landmarks[name] = chart.station
        for side in (-1, 1):
            outline = [
                (-end, side * inside),
                (end, side * inside),
                (end, side * outside),
                (-end, side * outside),
            ]
            # Follow the curved carrier in short facets. A single long side
            # face would cut across its depth profile at the next crossing.
            samples = np.linspace(-end, end, 57)
            for x0, x1 in zip(samples, samples[1:]):
                before = len(mesh.primitives)
                for corners in (
                    [
                        (x0, side * inside, self.wall_height),
                        (x1, side * inside, self.wall_height),
                        (x1, side * outside, self.wall_height),
                        (x0, side * outside, self.wall_height),
                    ],
                    [
                        (x0, side * inside, 0.03),
                        (x1, side * inside, 0.03),
                        (x1, side * inside, self.wall_height),
                        (x0, side * inside, self.wall_height),
                    ],
                    [
                        (x0, side * outside, 0.03),
                        (x1, side * outside, 0.03),
                        (x1, side * outside, self.wall_height),
                        (x0, side * outside, self.wall_height),
                    ],
                ):
                    surface_quad(mesh, [chart.point(*p) for p in corners])
                for primitive in mesh.primitives[before:]:
                    primitive.owner = f"{mesh.owner} / {name} stone walls"
                    primitive.canal_stations = (chart.station + x0, chart.station + x1)
            for y in (side * inside, side * outside):
                for z in (0.03, self.wall_height):
                    stroke(mesh, name + " stone wall edges", chart, [(x, y, z) for x in samples])
            for x in (-end, end):
                corners = [
                    (x, side * inside, 0.03),
                    (x, side * outside, 0.03),
                    (x, side * outside, self.wall_height),
                    (x, side * inside, self.wall_height),
                ]
                stroke(mesh, name + " stone wall ends", chart, corners + corners[:1])
            stroke(
                mesh,
                name + " coping",
                chart,
                [
                    (x, side * (inside + 0.2), self.wall_height + 0.04)
                    for x in np.linspace(-end, end, 32)
                ],
            )
            for x in np.arange(-end + 1, end, 1.8):
                stroke(
                    mesh,
                    name + " masonry joints",
                    chart,
                    [
                        (x, side * inside, 0.1),
                        (x, side * inside, self.wall_height),
                        (x, side * outside, self.wall_height),
                    ],
                )
        for x in (-end + 0.5, end - 0.5):
            for side in (-1, 1):
                hinge = (x, side * inside)
                tip = (x + 0.8, 0.0)
                outline = [hinge, tip, (tip[0] + 0.26, tip[1]), (hinge[0] + 0.26, hinge[1])]
                solid(mesh, name + " mitre gates", chart, outline, 0.05, 1.95)
                for fraction in (0.32, 0.67):
                    xx = x + 0.8 * fraction
                    yy = side * inside * (1 - fraction)
                    stroke(mesh, name + " gate uprights", chart, [(xx, yy, 0.12), (xx, yy, 1.95)])
                stroke(
                    mesh,
                    name + " gate diagonal bracing",
                    chart,
                    [(x, side * inside, 0.15), (x + 0.8, 0, 1.9)],
                )
                y = side * (inside + outside) / 2
                solid(
                    mesh,
                    name + " capstan",
                    chart,
                    [
                        (x - 0.3, y - 0.3),
                        (x + 0.3, y - 0.3),
                        (x + 0.3, y + 0.3),
                        (x - 0.3, y + 0.3),
                    ],
                    self.wall_height,
                    self.wall_height + 0.7,
                )
                stroke(
                    mesh, name + " winding handles", chart, [(x - 0.7, y, 3.0), (x + 0.7, y, 3.0)]
                )
            register(mesh, "lock gate pair", chart, [(x, -inside), (x + 1.06, inside)])
        # Raised arch, deck thickness, posts and diagonal ironwork from the photo.
        bridge_x = -end + 1.0
        span = outside + 0.7
        arc = [
            (y, 0.65 + 2.9 * math.cos(y / span * math.pi / 2)) for y in np.linspace(-span, span, 41)
        ]
        for (y0, z0), (y1, z1) in zip(arc, arc[1:]):
            before = len(mesh.primitives)
            surface_quad(
                mesh,
                [
                    chart.point(bridge_x - 0.55, y0, z0),
                    chart.point(bridge_x + 0.55, y0, z0),
                    chart.point(bridge_x + 0.55, y1, z1),
                    chart.point(bridge_x - 0.55, y1, z1),
                ],
            )
            for primitive in mesh.primitives[before:]:
                primitive.canal_stations = (
                    chart.station + bridge_x - 0.55,
                    chart.station + bridge_x + 0.55,
                )
        for side in (-1, 1):
            xx = bridge_x + side * 0.55
            for height, label in (
                (0, "footbridge deck"),
                (-0.32, "footbridge underside"),
                (1.0, "footbridge handrail"),
            ):
                stroke(mesh, name + " " + label, chart, [(xx, y, z + height) for y, z in arc])
            posts = np.linspace(-span, span, 13)
            for y0, y1 in zip(posts, posts[1:]):
                z0 = 0.65 + 2.9 * math.cos(y0 / span * math.pi / 2)
                z1 = 0.65 + 2.9 * math.cos(y1 / span * math.pi / 2)
                stroke(
                    mesh,
                    name + " footbridge posts",
                    chart,
                    [(xx, y0, z0 - 0.32), (xx, y0, z0 + 1.0)],
                )
                stroke(
                    mesh,
                    name + " footbridge diagonal ironwork",
                    chart,
                    [(xx, y0, z0), (xx, y1, z1 + 1.0)],
                )
        register(mesh, "lock chamber", chart, [(-end, -outside), (end, outside)])


class Barge:
    def build(self, mesh, chart, *, from_below=False):
        first_primitive = len(mesh.primitives)
        outline = [
            (-6, -0.95),
            (-4.7, -1.5),
            (4.2, -1.5),
            (6, 0),
            (4.2, 1.5),
            (-4.7, 1.5),
            (-6, 0.95),
        ]
        solid(
            mesh,
            "barge hull",
            chart,
            outline,
            -0.55 if from_below else 0.04,
            1.4,
            lower_outline=[(x * 0.93, y * 0.76) for x, y in outline],
        )
        cabin = [(-2.3, -1.1), (2.6, -1.1), (2.6, 1.1), (-2.3, 1.1)]
        solid(mesh, "barge cabin", chart, cabin, 1.4, 3.5)
        roof = [(-2.6, -1.25), (2.85, -1.25), (2.85, 1.25), (-2.6, 1.25)]
        solid(mesh, "barge cabin roof", chart, roof, 3.5, 3.75)
        for side in (-1, 1):
            y = side * 1.11
            for x in (-1.8, -0.3, 1.2):
                stroke(
                    mesh,
                    "barge cabin side glazing",
                    chart,
                    [
                        (x, y, 2.0),
                        (x + 1.05, y, 2.0),
                        (x + 1.05, y, 3.12),
                        (x, y, 3.12),
                        (x, y, 2.0),
                    ],
                )
                stroke(
                    mesh, "barge window mullions", chart, [(x + 0.52, y, 2.0), (x + 0.52, y, 3.12)]
                )
            stroke(
                mesh,
                "barge gunwale",
                chart,
                [(-4.4, side * 1.48, 1.5), (4.1, side * 1.48, 1.5), (5.9, 0, 1.5)],
            )
            for x in (-4.3, 3.7):
                stroke(
                    mesh,
                    "barge deck railing",
                    chart,
                    [(x, side * 1.35, 1.4), (x, side * 1.35, 2.1)],
                )
            stroke(
                mesh,
                "barge deck railing",
                chart,
                [(3, side * 1.35, 2.1), (4.1, side * 1.35, 2.1), (5.8, 0, 2.1)],
            )
        stroke(
            mesh,
            "barge forward glazing",
            chart,
            [
                (2.61, -0.88, 2.0),
                (2.61, 0.88, 2.0),
                (2.61, 0.88, 3.1),
                (2.61, -0.88, 3.1),
                (2.61, -0.88, 2.0),
            ],
        )
        solid(
            mesh,
            "barge rear cockpit",
            chart,
            [(-5.2, -0.75), (-3.2, -0.75), (-3.2, 0.75), (-5.2, 0.75)],
            1.4,
            1.9,
        )
        if not from_below:
            stroke(mesh, "barge mast", chart, [(-3.1, 0, 1.5), (-3.1, 0, 4.1)])
        for side in (-1, 1):
            for z in (0.4, 0.85):
                y = side * (1.5 * (0.76 + 0.24 * (z - 0.04) / 1.36) + 0.02)
                stroke(mesh, "barge hull strakes", chart, [(-4.4, y, z), (3.8, y, z)])
            for x in (-4.2, 3.6):
                stroke(
                    mesh,
                    "barge hanging fenders",
                    chart,
                    [
                        (x + 0.32 * math.cos(a), side * 1.65, 0.9 + 0.42 * math.sin(a))
                        for a in np.linspace(0, math.tau, 25)
                    ],
                )
                stroke(
                    mesh,
                    "barge fender ropes",
                    chart,
                    [(x, side * 1.65, 1.3), (x, side * 1.48, 1.8)],
                )
        for x in (-1.3, 1.15):
            panel(
                mesh,
                "barge roof hatches",
                chart,
                [(x - 0.48, -0.42), (x + 0.48, -0.42), (x + 0.48, 0.42), (x - 0.48, 0.42)],
                3.78,
                opaque=False,
            )
            stroke(mesh, "barge hatch hinges", chart, [(x, -0.42, 3.8), (x, 0.42, 3.8)])
        chimney_side = -1 if from_below and chart.rigid_frame is not None else 1
        chimney_right = -1.4 if from_below else -1.65
        chimney_top = 4.8 if from_below else 4.35
        solid(
            mesh,
            "barge chimney",
            chart,
            [
                (-2.0, chimney_side * 0.35),
                (chimney_right, chimney_side * 0.35),
                (chimney_right, chimney_side * 0.7),
                (-2.0, chimney_side * 0.7),
            ],
            3.75,
            chimney_top,
        )
        stroke(
            mesh,
            "barge chimney hood",
            chart,
            [
                (-2.1, chimney_side * 0.3, chimney_top + 0.05),
                (chimney_right + 0.1, chimney_side * 0.3, chimney_top + 0.05),
                (chimney_right + 0.1, chimney_side * 0.75, chimney_top + 0.05),
                (-2.1, chimney_side * 0.75, chimney_top + 0.05),
                (-2.1, chimney_side * 0.3, chimney_top + 0.05),
            ],
        )
        for x in (-4.6, 4.3):
            circle(mesh, "barge deck bollards", chart, x, 0, 0.22, z=1.65)
            stroke(mesh, "barge bollard handles", chart, [(x - 0.4, 0, 1.75), (x + 0.4, 0, 1.75)])
        if chart.rigid_frame is None:
            stroke(mesh, "barge mooring rope", chart, [(-5.5, 0.9, 1.5), (-7, 2.0, 0.15)])
        elif not from_below:
            for x, width in ((-6.8, 1.9), (-7.6, 1.4), (-8.4, 0.9)):
                stroke(
                    mesh,
                    "barge exterior wakes",
                    chart,
                    [(x, -width, 0.03), (x - 0.2, 0, 0.03), (x, width, 0.03)],
                )
        if from_below:
            bottom = [(x * 0.93, y * 0.76) for x, y in outline]
            panel(mesh, "barge submerged hull bottom", chart, bottom, -0.55)
            stroke(mesh, "barge keel", chart, [(-4.8, 0, -0.65), (4.8, 0, -0.65)])
            for x in (-4.1, -2.5, -0.9, 0.9, 2.5, 4.1):
                stroke(
                    mesh, "barge hull bottom seams", chart, [(x, -0.95, -0.58), (x, 0.95, -0.58)]
                )
            solid(
                mesh,
                "barge rudder",
                chart,
                [(-5.5, -0.18), (-4.9, -0.18), (-4.9, 0.18), (-5.5, 0.18)],
                -1.15,
                -0.56,
            )
            stroke(
                mesh,
                "barge propeller",
                chart,
                [
                    (-4.7, 0.38 * math.cos(a), -0.9 + 0.38 * math.sin(a))
                    for a in np.linspace(0, math.tau, 25)
                ],
            )
            for primitive in mesh.primitives[first_primitive:]:
                if not primitive.fill and hasattr(primitive, "surface_facing"):
                    del primitive.surface_facing
        register(
            mesh,
            "barge",
            chart,
            [(-6, -1.5), (6, 1.5)],
            "annex" if chart.rigid_frame is not None else "water",
        )
        mesh.landmarks["barge"] = chart.station


class RotondeHeadPools:
    """Paired long side basins beside a round-ended sloping central apron.

    Reference 3 defines the nose and the two flanking pavilion/pool strips. These
    are the Rotonde-side reflecting basins, distinct from the summer bathing cells.
    """

    def build(self, mesh, chart):
        mesh.landmarks["Rotonde-side paired basins"] = chart.station
        mesh.head_basins = []
        for side in (-1, 1):
            outline = [
                (side * 6.2, 24),
                (side * 13.0, 24),
                (side * 13.0, 8.0),
                (side * 11.8, 6.8),
                (side * 6.2, 6.8),
            ]
            mesh.head_basins.append(tuple(outline))
            panel(mesh, "Rotonde-side reflecting basins", chart, outline, 0.10)
            # Quiet water strokes, kept wholly in the two elongated side pools.
            for y in np.arange(9, 23, 2.1):
                stroke(
                    mesh,
                    "side-basin reflections",
                    chart,
                    [(side * 6.8, y, 0.13), (side * 8.5, y, 0.13)],
                )
                stroke(
                    mesh,
                    "side-basin reflections",
                    chart,
                    [(side * 10.1, y + 0.5, 0.13), (side * 12.0, y + 0.5, 0.13)],
                )
            panel(
                mesh,
                "long quay pavilions",
                chart,
                [(side * 13.8, 8), (side * 16.2, 8), (side * 16.2, 24), (side * 13.8, 24)],
                1.2,
            )
            for y in np.arange(9, 24, 3):
                panel(
                    mesh,
                    "pavilion piers",
                    chart,
                    [
                        (side * 13.2, y - 0.45),
                        (side * 13.8, y - 0.45),
                        (side * 13.8, y + 0.45),
                        (side * 13.2, y + 0.45),
                    ],
                    0.8,
                )
            for y in (11, 18, 24):
                circle(mesh, "quay treetops", chart, side * 15.2, y, 1.15, z=3.9, opaque=True, n=12)
                stroke(
                    mesh,
                    "quay treetop branches",
                    chart,
                    [
                        (side * 15.2 - 1, y, 3.92),
                        (side * 15.2, y + 0.5, 3.92),
                        (side * 15.2 + 0.8, y - 0.5, 3.92),
                    ],
                )

        nose = [(4.7 * math.cos(a), 8.0 - 1.8 * math.sin(a)) for a in np.linspace(0, math.pi, 25)]
        apron = nose + [(-4.7, 25), (4.7, 25)]
        panel(mesh, "round-ended central apron", chart, apron, 0.78)
        # Eight broad stone ribs along the sloping water-facing nose.
        lower = []
        for a in np.linspace(0, math.pi, 9):
            top = (4.7 * math.cos(a), 8.0 - 1.8 * math.sin(a), 0.78)
            bottom = (5.4 * math.cos(a), 7.7 - 2.6 * math.sin(a), 0.12)
            stroke(mesh, "apron sloping stone ribs", chart, [top, bottom])
            lower.append(bottom)
        stroke(mesh, "apron lower waterline", chart, lower)
        for y in (13.5, 14.4, 15.3):
            stroke(mesh, "Rotonde-side broad steps", chart, [(-4.2, y, 0.82), (4.2, y, 0.82)])

        register(mesh, "paired head basins", chart, [(-16.5, 5), (16.5, 25)], "annex")


def add_quay_furniture(mesh, path, stations, *, face=1):
    for station in stations:
        if path.quay_width_at(station) < 1.4:
            continue
        chart = Chart(path, float(station), face=face)
        for side in (-1, 1):
            y = side * (path.water_width_at(station) / 2 + path.quay_width_at(station) * 0.64)
            circle(mesh, "mooring bollards", chart, 0, y, 0.38, z=0.85, opaque=True, n=12)
            stroke(mesh, "mooring bollards", chart, [(-0.6, y, 0.9), (0.6, y, 0.9)])
