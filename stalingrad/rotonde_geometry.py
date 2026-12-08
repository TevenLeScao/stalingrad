"""Symmetric, datum-driven Rotonde geometry and analytical architectural strokes.

Dimensions are a schematic model, not a measured survey. Within that model,
the four porticoes are congruent, openings share the column bay grid, and every
arc lands on the top of its two capitals. Opaque tessellation is kept separate
from the lines that a plotting machine should draw.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from shapely import union_all
from shapely.geometry import Polygon, box
from shapely.geometry.polygon import orient

from .geometry import Mesh, Vec3
from .plotter import PlotterRenderer, Surface, plane_from_points

STONE = "#ddd3b9"
RECESS = "#646c64"
ROOF = "#a5b2ad"
TAU = math.tau
CURVE_SAMPLES = 240
WALL_SAMPLES = 80
CORE_HALF = 14.0
COLUMN_X = (-10.0, -6.0, -2.0, 2.0, 6.0, 10.0)
WINDOW_X = tuple((a + b) / 2 for a, b in zip(COLUMN_X, COLUMN_X[1:]))
COLUMN_Y = 15.9
FLOOR_Z = 0.55
CAPITAL_Z = 6.6
ROOF_Z = 7.5
ARCADE_FLOOR_Z = 7.8
ARCADE_SPRING_Z = 11.8
ARCADE_TOP_Z = 14.6
ATTIC_BOTTOM_Z = 14.9
ATTIC_TOP_Z = 20.4
ROOF_OUTER_Z = 21.05
ROOF_INNER_Z = 21.5
PORTICO_BACK = 13.5
PORTICO_FRONT = 17.43
PORTICO_HALF_WIDTH = 12.5


def sample(a, b, n):
    return [a + (b - a) * i / (n - 1) for i in range(n)]


def radial(r, a, z):
    return Vec3(r * math.cos(a), r * math.sin(a), z)


def quarter_turn(p, q):
    x, y = p.x, p.y
    return (Vec3(x, y, p.z), Vec3(-y, x, p.z), Vec3(-x, -y, p.z), Vec3(y, -x, p.z))[q % 4]


def suppress(face):
    face.suppress_plot_edges = True
    return face


def triangulated(mesh, points, color=STONE):
    """A centre fan preserves reflection symmetry on the curved soffits."""
    center = Vec3(
        sum(p.x for p in points) / len(points),
        sum(p.y for p in points) / len(points),
        sum(p.z for p in points) / len(points),
    )
    for i, p in enumerate(points):
        suppress(mesh.face([center, p, points[(i + 1) % len(points)]], color, stroke=None))


def curve(mesh, r, z, *, center=Vec3(0, 0), start=0, end=TAU, n=CURVE_SAMPLES + 1):
    points = [center + radial(r, a, z) for a in sample(start, end, n)]
    if abs(end - start - TAU) < 1e-10:
        points[-1] = points[0]
    mesh.line(points, width=0.07)


def profile(mesh, r, z0, z1, *, center=Vec3(0, 0), start=0, end=TAU, opening=None):
    mesh.analytic_profiles.append(
        dict(radius=r, bottom=z0, top=z1, center=center, start=start, end=end, opening=opening)
    )


def cylinder_surface(mesh, r, z0, z1, angles, *, inward=False, center=Vec3(0, 0)):
    for a, b in zip(angles, angles[1:]):
        points = [
            center + radial(r, a, z0),
            center + radial(r, b, z0),
            center + radial(r, b, z1),
            center + radial(r, a, z1),
        ]
        if inward:
            points.reverse()
        suppress(mesh.face(points, STONE, stroke=None))


def solid_cylinder(mesh, center, r, height):
    first = len(mesh.primitives)
    mesh.cylinder(center, r, height, STONE, WALL_SAMPLES, stroke=None)
    for f in mesh.primitives[first:]:
        suppress(f)
    curve(mesh, r, 0, center=center)
    curve(mesh, r, height, center=center)
    profile(mesh, r, 0, height, center=center)


def annulus(mesh, inner, outer, z, angles, thickness=0):
    for a, b in zip(angles, angles[1:]):
        suppress(
            mesh.face(
                [
                    radial(outer, a, z),
                    radial(outer, b, z),
                    radial(inner, b, z),
                    radial(inner, a, z),
                ],
                STONE,
                stroke=None,
            )
        )
        if thickness:
            suppress(
                mesh.face(
                    [
                        radial(outer, a, z - thickness),
                        radial(inner, a, z - thickness),
                        radial(inner, b, z - thickness),
                        radial(outer, b, z - thickness),
                    ],
                    STONE,
                    stroke=None,
                )
            )
    start, end = angles[0], angles[-1]
    n = max(9, round(CURVE_SAMPLES * (end - start) / TAU) + 1)
    curve(mesh, inner, z, start=start, end=end, n=n)
    curve(mesh, outer, z, start=start, end=end, n=n)
    if thickness:
        cylinder_surface(mesh, outer, z - thickness, z, angles)
        cylinder_surface(mesh, inner, z - thickness, z, angles, inward=True)
        profile(mesh, outer, z - thickness, z, start=start, end=end)
        profile(mesh, inner, z - thickness, z, start=start, end=end)
        curve(mesh, inner, z - thickness, start=start, end=end, n=n)
        curve(mesh, outer, z - thickness, start=start, end=end, n=n)
    if end - start < TAU - 1e-8:
        for a in (start, end):
            mesh.line([radial(inner, a, z), radial(outer, a, z)])
            if thickness:
                mesh.face(
                    [
                        radial(inner, a, z - thickness),
                        radial(outer, a, z - thickness),
                        radial(outer, a, z),
                        radial(inner, a, z),
                    ],
                    STONE,
                    stroke=None,
                    two_sided=True,
                )


def band(mesh, inner, outer, z0, z1, angles):
    annulus(mesh, inner, outer, z1, angles, z1 - z0)


def prism(mesh, polygon, z0, z1, color=STONE):
    polygon = orient(polygon, sign=1)
    xy = list(polygon.exterior.coords)[:-1]
    bottom = [Vec3(x, y, z0) for x, y in xy]
    top = [Vec3(x, y, z1) for x, y in xy]
    mesh.face(top, color, stroke=None, normal=Vec3(0, 0, 1))
    mesh.face(list(reversed(bottom)), color, stroke=None, normal=Vec3(0, 0, -1))
    for i, a in enumerate(bottom):
        j = (i + 1) % len(bottom)
        mesh.face([a, bottom[j], top[j], top[i]], color, stroke=None)


def cross_footprint(core_half, width, back, front):
    rectangles = [box(-core_half, -core_half, core_half, core_half)]
    for q in range(4):
        points = [
            quarter_turn(Vec3(x, y), q)
            for x, y in (
                (-width / 2, back),
                (width / 2, back),
                (width / 2, front),
                (-width / 2, front),
            )
        ]
        rectangles.append(Polygon([(p.x, p.y) for p in points]))
    return union_all(rectangles)


def shaft(mesh, position, height, radius=0.43, angle=0):
    def t(p):
        c, s = math.cos(angle), math.sin(angle)
        return position + Vec3(c * p.x - s * p.y, s * p.x + c * p.y, p.z)

    # Square bases and abaci use the column's local tangent/radial orientation.
    mesh.box(
        Vec3(0, 0, 0.15), Vec3(radius * 2.8, radius * 2.8, 0.3), STONE, transform=t, stroke=None
    )
    solid_cylinder(mesh, position + Vec3(0, 0, 0.3), radius, height - 0.7)
    solid_cylinder(mesh, position + Vec3(0, 0, height - 0.4), radius * 1.2, 0.2)
    mesh.box(
        Vec3(0, 0, height - 0.1),
        Vec3(radius * 2.9, radius * 2.9, 0.2),
        STONE,
        transform=t,
        stroke=None,
    )


def portico(mesh, angle, *, steps=True, cornice=True):
    q = round(angle / (math.pi / 2)) % 4
    t = lambda p: quarter_turn(p, q)
    if steps:
        mesh.box(Vec3(0, 15, 0.14), Vec3(25.3, 4.4, 0.28), STONE, transform=t, stroke=None)
        mesh.box(Vec3(0, 15, 0.415), Vec3(24.7, 3.8, 0.27), STONE, transform=t, stroke=None)
    for i, x in enumerate(COLUMN_X):
        position = t(Vec3(x, COLUMN_Y, FLOOR_Z))
        shaft(mesh, position, CAPITAL_Z - FLOOR_Z, angle=q * math.pi / 2)
        mesh.architecture["ground_columns"].append(
            dict(quarter=q, bay=i, position=position, top=CAPITAL_Z)
        )
    if cornice:
        mesh.box(
            Vec3(0, (PORTICO_BACK + PORTICO_FRONT) / 2, (CAPITAL_Z + ROOF_Z) / 2),
            Vec3(25, PORTICO_FRONT - PORTICO_BACK, ROOF_Z - CAPITAL_Z),
            STONE,
            transform=t,
            stroke=None,
        )
    w = PORTICO_HALF_WIDTH
    front = [
        Vec3(-w, PORTICO_FRONT, ROOF_Z),
        Vec3(0, PORTICO_FRONT, 9.7),
        Vec3(w, PORTICO_FRONT, ROOF_Z),
    ]
    back = [
        Vec3(w, PORTICO_BACK, ROOF_Z),
        Vec3(0, PORTICO_BACK, 9.7),
        Vec3(-w, PORTICO_BACK, ROOF_Z),
    ]
    f = mesh.face([t(p) for p in front], STONE, stroke=None)
    mesh.face([t(p) for p in back], STONE, stroke=None)
    mesh.face([t(front[0]), t(back[2]), t(back[1]), t(front[1])], STONE, stroke=None)
    mesh.face([t(front[1]), t(back[1]), t(back[0]), t(front[2])], STONE, stroke=None)
    mesh.face([t(front[0]), t(front[2]), t(back[0]), t(back[2])], STONE, stroke=None)
    mesh.detail(
        f,
        [
            t(Vec3(-w + 1, PORTICO_FRONT, 7.95)),
            t(Vec3(0, PORTICO_FRONT, 9.25)),
            t(Vec3(w - 1, PORTICO_FRONT, 7.95)),
        ],
        None,
        stroke="#424741",
        width=0.08,
    )


def flat_window(mesh, face, quarter, bay, x):
    z, w, h = 1.15, 1.35, 4.7
    t = lambda p: quarter_turn(p, quarter)
    mesh.detail(
        face,
        [
            t(Vec3(x - w / 2, CORE_HALF, z)),
            t(Vec3(x + w / 2, CORE_HALF, z)),
            t(Vec3(x + w / 2, CORE_HALF, z + h)),
            t(Vec3(x - w / 2, CORE_HALF, z + h)),
        ],
        RECESS,
    )
    mesh.architecture["ground_windows"].append(
        dict(
            quarter=quarter,
            bay=bay,
            center=t(Vec3(x, CORE_HALF, z + h / 2)),
            bottom=z,
            top=z + h,
            width=w,
        )
    )


def curved_window(mesh, r, a, z, w, h, storey, bay):
    half = math.asin(w / (2 * r))
    angles = sample(a - half, a + half, 9)
    points = [radial(r, q, z) for q in angles]
    points += [radial(r, a + half, z + h)]
    points += [radial(r, q, z + h) for q in reversed(angles[:-1])]
    points.append(points[0])
    mesh.line(points, width=0.065)
    mesh.architecture["curved_windows"].append(
        dict(
            storey=storey,
            bay=bay,
            angle=a,
            center=radial(r, a, z + h / 2),
            bottom=z,
            top=z + h,
            width=w,
        )
    )


def wall(mesh, r, z0, z1, angles, *, inward=False, windows=False, bays=20, storey="interior"):
    cylinder_surface(mesh, r, z0, z1, angles, inward=inward)
    start, end = angles[0], angles[-1]
    profile(mesh, r, z0, z1, start=start, end=end)
    if windows:
        z = z0 + (z1 - z0) * 0.36
        h = min(1.65, (z1 - z0) * 0.27)
        margin = math.asin(0.55 / r)
        step = TAU / bays
        for i in range(math.floor(start / step) - 1, math.ceil(end / step) + 2):
            a = i * step
            if start + margin - 1e-10 <= a <= end - margin + 1e-10:
                curved_window(mesh, r, a, z, 1.1, h, storey, i % bays)


def blank_mesh(owner):
    mesh = Mesh(owner)
    mesh.analytic_profiles = []
    mesh.architecture = dict(
        ground_columns=[], ground_windows=[], arcade_columns=[], arches=[], curved_windows=[]
    )
    return mesh


@dataclass
class RotondeStudy:
    radius: float = 11.5
    height: float = 21
    bays: int = 20

    def __post_init__(self):
        if (
            not math.isfinite(self.radius)
            or not math.isfinite(self.height)
            or self.radius <= 0
            or self.height <= 0
            or not isinstance(self.bays, int)
            or self.bays < 8
            or self.bays % 4
        ):
            raise ValueError("Positive dimensions and a bay count divisible by four are required")

    def exterior(self):
        mesh = blank_mesh("Rotonde / exact exterior")
        r = self.radius
        # One solid per level, rather than intersecting roof/step boxes.
        prism(mesh, cross_footprint(15, 25.3, 12.8, 17.2), 0, 0.28)
        prism(mesh, cross_footprint(14.7, 24.7, 13.1, 16.9), 0.28, FLOOR_Z)
        faces = mesh.box(
            Vec3(0, 0, (FLOOR_Z + CAPITAL_Z) / 2),
            Vec3(CORE_HALF * 2, CORE_HALF * 2, CAPITAL_Z - FLOOR_Z),
            STONE,
            stroke=None,
        )
        for q, face in ((0, faces[3]), (1, faces[4]), (2, faces[2]), (3, faces[5])):
            for i, x in enumerate(WINDOW_X):
                flat_window(mesh, face, q, i, x)
        prism(mesh, cross_footprint(14.5, 25, PORTICO_BACK, PORTICO_FRONT), CAPITAL_Z, ROOF_Z)
        for q in range(4):
            portico(mesh, q * math.pi / 2, steps=False, cornice=False)
        angles = sample(0, TAU, WALL_SAMPLES + 1)
        wall(mesh, r - 1.25, ARCADE_FLOOR_Z, ARCADE_TOP_Z, angles)
        for i in range(self.bays):
            curved_window(mesh, r - 1.25, i * TAU / self.bays, 8.75, 1.35, 2.6, "arcade", i)
        half = math.pi / self.bays
        column_radius = 0.27
        cap_width = 2.9 * column_radius
        opening = half - math.asin(cap_width / (2 * r))
        clear_half = r * math.sin(opening)
        if opening <= 0:
            raise ValueError("Arcade capitals consume the clear span")
        for i in range(self.bays):
            a = i * TAU / self.bays
            # The opening is a true semicircle in each bay's tangent plane.
            arc = [
                (
                    a + math.asin(-clear_half * math.cos(t) / r),
                    ARCADE_SPRING_Z + clear_half * math.sin(t),
                )
                for t in sample(0, math.pi, 25)
            ]
            pieces = [(a - half, a - opening, ARCADE_FLOOR_Z, ARCADE_FLOOR_Z)]
            pieces += [(aa, bb, za, zb) for (aa, za), (bb, zb) in zip(arc, arc[1:])]
            pieces += [(a + opening, a + half, ARCADE_FLOOR_Z, ARCADE_FLOOR_Z)]
            for aa, bb, za, zb in pieces:
                oa, ob = radial(r, aa, za), radial(r, bb, zb)
                # The pier/arch backing reaches the inner wall, rather than
                # leaving a see-through gap behind the round front column.
                back_radius = r - 1.25
                ia, ib = radial(back_radius, aa, za), radial(back_radius, bb, zb)
                ot, ou = radial(r, aa, ARCADE_TOP_Z), radial(r, bb, ARCADE_TOP_Z)
                it, iu = (
                    radial(back_radius, aa, ARCADE_TOP_Z),
                    radial(back_radius, bb, ARCADE_TOP_Z),
                )
                suppress(mesh.face([oa, ob, ou, ot], STONE, stroke=None))
                back = suppress(mesh.face([ib, ia, it, iu], STONE, stroke=None))
                back.arcade_backing = True
                suppress(mesh.face([ot, ou, iu, it], STONE, stroke=None))
                triangulated(mesh, [oa, ia, ib, ob])
                suppress(mesh.face([ia, oa, ot, it], STONE, stroke=None))
                suppress(mesh.face([ob, ib, iu, ou], STONE, stroke=None))
            rim = [radial(r, aa, z) for aa, z in arc]
            mesh.line(rim, width=0.075)
            theta = a + half
            shaft(
                mesh,
                radial(r + 0.1, theta, ARCADE_FLOOR_Z),
                ARCADE_SPRING_Z - ARCADE_FLOOR_Z,
                column_radius,
                theta,
            )
            mesh.architecture["arches"].append(
                dict(bay=i, angle=a, spring=ARCADE_SPRING_Z, points=rim, cap_width=cap_width)
            )
            mesh.architecture["arcade_columns"].append(
                dict(
                    bay=i,
                    angle=theta,
                    position=radial(r + 0.1, theta, ARCADE_FLOOR_Z),
                    top=ARCADE_SPRING_Z,
                )
            )
        profile(
            mesh,
            r,
            ARCADE_FLOOR_Z,
            ARCADE_TOP_Z,
            opening=dict(
                bays=self.bays, half_angle=opening, spring=ARCADE_SPRING_Z, clear_half=clear_half
            ),
        )
        wall(mesh, r, ATTIC_BOTTOM_Z, ATTIC_TOP_Z, angles)
        for i in range(self.bays):
            curved_window(mesh, r, i * TAU / self.bays, 17.35, 1.1, 1.3, "attic", i)
        band(mesh, r - 1.25, r + 0.2, ROOF_Z, ARCADE_FLOOR_Z, angles)
        band(mesh, r - 1.25, r + 0.2, ARCADE_TOP_Z, ATTIC_BOTTOM_Z, angles)
        band(mesh, r - 1.25, r + 0.55, ATTIC_TOP_Z, 20.75, angles)
        band(mesh, r - 1.25, r + 0.72, 20.75, ROOF_OUTER_Z, angles)
        annulus(mesh, r + 0.5, r + 0.72, ROOF_OUTER_Z, angles)
        for a, b in zip(angles, angles[1:]):
            suppress(
                mesh.face(
                    [
                        radial(r + 0.5, a, ROOF_OUTER_Z),
                        radial(r + 0.5, b, ROOF_OUTER_Z),
                        radial(3.9, b, ROOF_INNER_Z),
                        radial(3.9, a, ROOF_INNER_Z),
                    ],
                    ROOF,
                    stroke=None,
                )
            )
        curve(mesh, r + 0.5, ROOF_OUTER_Z)
        curve(mesh, 3.9, ROOF_INNER_Z)
        wall(mesh, 3.6, ROOF_Z, ROOF_INNER_Z, angles, inward=True)
        annulus(mesh, 3.6, 3.9, ROOF_INNER_Z, angles)
        first = len(mesh.primitives)
        mesh.cylinder(Vec3(0, 0, ROOF_Z - 0.04), 3.6, 0.04, STONE, WALL_SAMPLES, stroke=None)
        for f in mesh.primitives[first:]:
            suppress(f)
        for i in range(self.bays):
            a = i * TAU / self.bays
            mesh.line([radial(3.9, a, ROOF_INNER_Z), radial(r + 0.5, a, ROOF_OUTER_Z)], width=0.07)
        # A closed rear backing for the exterior drawing prevents far-side
        # capitals from showing through the grazing side arches. It is opaque
        # visibility geometry only, and is never an exported surface or line.
        mesh.rear_arcade_closure = dict(
            radius=r + 0.1 + cap_width / math.sqrt(2), bottom=ARCADE_FLOOR_Z, top=ARCADE_TOP_Z
        )
        return self._scale_height(mesh)

    def cutaway(self, *, include_counter=True):
        mesh = blank_mesh("Rotonde / exact courtyard section")
        r = self.radius
        a0, a1 = math.radians(140), math.radians(400)
        angles = sample(a0, a1, 105)
        mesh.box(Vec3(0, 0, 0.275), Vec3(30, 30, 0.55), STONE, stroke=None)
        mesh.box(
            Vec3(0, -13.65, (FLOOR_Z + CAPITAL_Z) / 2),
            Vec3(28, 0.7, CAPITAL_Z - FLOOR_Z),
            STONE,
            stroke=None,
        )
        for side in (-1, 1):
            mesh.box(
                Vec3(side * 13.7, -1, (FLOOR_Z + CAPITAL_Z) / 2),
                Vec3(0.6, 26, CAPITAL_Z - FLOOR_Z),
                STONE,
                stroke=None,
            )
        for q in (1, 3):
            portico(mesh, q * math.pi / 2)
        wall(mesh, r, ARCADE_FLOOR_Z, ROOF_OUTER_Z, angles)
        for j, (z0, z1) in enumerate(((0.55, 7.5), (7.8, 12), (12.3, 16.5), (16.8, 21.05))):
            wall(
                mesh,
                r - 1.05,
                z0,
                z1,
                angles,
                inward=True,
                windows=True,
                bays=self.bays,
                storey=f"interior-{j}",
            )
        for a in (a0, a1):
            mesh.face(
                [
                    radial(r - 1.05, a, ARCADE_FLOOR_Z),
                    radial(r, a, ARCADE_FLOOR_Z),
                    radial(r, a, ROOF_OUTER_Z),
                    radial(r - 1.05, a, ROOF_OUTER_Z),
                ],
                STONE,
                stroke=None,
                two_sided=True,
            )
        for level in (7.55, 12.15, 16.65):
            annulus(mesh, 4.2, r - 0.3, level, angles, 0.28)
            n = round(CURVE_SAMPLES * (a1 - a0) / TAU) + 1
            for z in (level + 0.15, level + 1):
                curve(mesh, 4.15, z, start=a0, end=a1, n=n)
            for a in sample(a0, a1, 13):
                mesh.line([radial(4.15, a, level + 0.15), radial(4.15, a, level + 1)])
        annulus(mesh, r - 1.25, r + 0.55, ROOF_OUTER_Z, angles, 0.28)
        curve(mesh, 4.4, 19.9)
        for i in range(12):
            a = i * TAU / 12
            mesh.line(
                [
                    radial(4.4 * (1 - t), a, 19.9 + 1.4 * math.sin(t * math.pi / 2))
                    for t in sample(0, 1, 17)
                ]
            )
        if include_counter:
            solid_cylinder(mesh, Vec3(0, 0, 0.6), 3.7, 1.2)
            annulus(mesh, 3.25, 3.95, 1.8, sample(0, TAU, WALL_SAMPLES + 1), 0.15)
        for i in range(3):
            mesh.box(
                Vec3(0, 14.2 + i * 0.6, 0.5 - i * 0.15),
                Vec3(5.4 + i * 0.5, 0.6, 0.3),
                STONE,
                stroke=None,
            )
        for a in (a0, a1):
            shaft(mesh, radial(8, a, FLOOR_Z), ROOF_OUTER_Z - FLOOR_Z, 0.34, a)
        return self._scale_height(mesh)

    def _scale_height(self, mesh):
        factor = self.height / 21
        if factor == 1:
            return mesh
        for p in mesh.primitives:
            p.points = tuple(Vec3(q.x, q.y, q.z * factor) for q in p.points)
            if p.normal:
                p.normal = Vec3(p.normal.x, p.normal.y, p.normal.z / factor).unit()
            for d in p.details:
                d.points = tuple(Vec3(q.x, q.y, q.z * factor) for q in d.points)
        for p in mesh.analytic_profiles:
            p["center"] = Vec3(p["center"].x, p["center"].y, p["center"].z * factor)
            p["bottom"] *= factor
            p["top"] *= factor
            if p["opening"]:
                p["opening"]["spring"] *= factor
                p["opening"]["z_scale"] = factor
        for records in mesh.architecture.values():
            for record in records:
                for key in ("center", "position"):
                    if key in record:
                        q = record[key]
                        record[key] = Vec3(q.x, q.y, q.z * factor)
                for key in ("bottom", "top", "spring"):
                    if key in record:
                        record[key] *= factor
                if "points" in record:
                    record["points"] = [Vec3(q.x, q.y, q.z * factor) for q in record["points"]]
        closure = getattr(mesh, "rear_arcade_closure", None)
        if closure:
            closure["bottom"] *= factor
            closure["top"] *= factor
        return mesh


class ExactRotondeRenderer(PlotterRenderer):
    """Keep construction tessellation opaque, but never draw its incidental seams."""

    def __init__(self, *args, close_arcade_back=True, **kwargs):
        super().__init__(*args, **kwargs)
        self.close_arcade_back = close_arcade_back

    def _surfaces(self, primitives, camera, reflection=False):
        result = super()._surfaces(primitives, camera, reflection)
        if not self.close_arcade_back or reflection:
            return result
        a = math.radians(camera.azimuth)
        across = Vec3(math.sin(a), -math.cos(a), 0)
        for mesh in self.meshes:
            backing = getattr(mesh, "rear_arcade_closure", None)
            if not backing:
                continue
            r, low, high = backing["radius"], backing["bottom"], backing["top"]
            points = [
                across * -r + Vec3(0, 0, low),
                across * -r + Vec3(0, 0, high),
                across * r + Vec3(0, 0, high),
                across * r + Vec3(0, 0, low),
            ]
            projected = [camera.project(p) for p in points]
            plane = plane_from_points(projected)
            if plane is not None:
                polygon = Polygon([(x, y) for x, y, _ in projected])
                if polygon.area > 1e-9:
                    result.append(Surface(polygon, plane))
        return result

    def _strokes(self, primitives, camera, reflection=False, scale=1):
        kept = [p for p in primitives if not getattr(p, "suppress_plot_edges", False)]
        result = super()._strokes(kept, camera, reflection, scale)
        for mesh in self.meshes:
            for p in getattr(mesh, "analytic_profiles", []):
                for theta in (
                    math.radians(camera.azimuth) + math.pi / 2,
                    math.radians(camera.azimuth) - math.pi / 2,
                ):
                    theta = (theta - p["start"]) % TAU + p["start"]
                    if theta > p["end"] + 1e-10:
                        continue
                    bottom = p["bottom"]
                    opening = p["opening"]
                    if opening:
                        step = TAU / opening["bays"]
                        delta = (theta + step / 2) % step - step / 2
                        if abs(delta) < opening["half_angle"]:
                            u = p["radius"] * math.sin(delta)
                            bottom = opening["spring"] + opening.get("z_scale", 1) * math.sqrt(
                                max(0, opening["clear_half"] ** 2 - u * u)
                            )
                    points = [
                        p["center"] + radial(p["radius"], theta, z) for z in (bottom, p["top"])
                    ]
                    result.append(
                        (mesh.owner, [self._project(q, camera, reflection) for q in points])
                    )
        return result
