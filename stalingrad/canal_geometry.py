"""A closed, banked canal carried by an existing orbital centreline.

The canal uses the refactored RibbonFrame vocabulary and the original orbit's
depth. Its own periodic banking keeps water readable; a curvature-limited width
prevents the inner bank and quays folding inside small returns.
"""

import math
from dataclasses import dataclass
from functools import wraps

import numpy as np

from .geometry import Mesh, Vec3
from .ribbon_geometry import RibbonFrame


def memoized_frame(function):
    @wraps(function)
    def frame(path, station):
        key = (function.__qualname__, float(station))
        if key not in path._frame_cache:
            path._frame_cache[key] = function(path, station)
        return path._frame_cache[key]

    return frame


def periodic_bspline(values, phase, derivative=False):
    """Positive periodic cubic B-spline: C2 without interpolatory overshoot."""
    n = len(values)
    q = (phase % 1) * n
    i = math.floor(q)
    t = q - i
    if derivative:
        weights = (
            -((1 - t) ** 2) / 2,
            (3 * t * t - 4 * t) / 2,
            (-3 * t * t + 2 * t + 1) / 2,
            t * t / 2,
        )
        factor = n
    else:
        weights = (
            (1 - t) ** 3 / 6,
            (3 * t**3 - 6 * t * t + 4) / 6,
            (-3 * t**3 + 3 * t * t + 3 * t + 1) / 6,
            t**3 / 6,
        )
        factor = 1
    return sum(values[(i + j - 1) % n] * w for j, w in enumerate(weights)) * factor


@dataclass(frozen=True)
class CanalStyle:
    water_width: float = 6.6
    quay_width: float = 1.9
    quay_height: float = 0.65
    curvature_margin: float = 0.64
    banking_degrees: float = 20
    banking_variation: float = 5
    step: float = 0.65
    width_smoothing: float = 5.0

    def __post_init__(self):
        if not all(
            math.isfinite(v) and v > 0
            for v in (
                self.water_width,
                self.quay_width,
                self.quay_height,
                self.step,
                self.width_smoothing,
            )
        ):
            raise ValueError("Canal dimensions must be positive and finite")
        if not 0 < self.curvature_margin < 0.8:
            raise ValueError("Canal widths require a curvature margin below 0.8")
        if abs(self.banking_degrees) + abs(self.banking_variation) >= 60:
            raise ValueError("The water face must stay readable, without an edge-on flip")


class CanalPath:
    def __init__(self, source, style=CanalStyle(), samples=2048):
        self.source, self.style, self.samples = source, style, samples
        self.length = source.length
        self.width = style.water_width + 2 * style.quay_width
        self._frame_cache = {}
        self._depth_profile = None
        points = np.array(
            [
                [
                    source.frame(self.length * i / samples).origin.x,
                    source.frame(self.length * i / samples).origin.z,
                ]
                for i in range(samples)
            ]
        )
        a, b = points - np.roll(points, 1, axis=0), np.roll(points, -1, axis=0) - points
        denominator = (
            np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1) * np.linalg.norm(a + b, axis=1)
        )
        curvature = (
            2 * np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]) / np.maximum(denominator, 1e-12)
        )
        desired = self.width / 2
        # Smooth soft minimum: outer half-width <= desired and <= margin / curvature.
        safe = desired / (1 + (desired * curvature / style.curvature_margin) ** 6) ** (1 / 6)
        # Erode before averaging: every positive kernel value remains below the
        # local curvature cap, including the B-spline's two-sample support.
        radius = max(3, math.ceil(style.width_smoothing / self.length * samples))
        eroded = np.minimum.reduce([np.roll(safe, k) for k in range(-radius, radius + 1)])
        offsets = np.arange(-radius + 2, radius - 1)
        kernel = np.exp(-0.5 * (offsets / max(1, radius / 3)) ** 2)
        kernel /= kernel.sum()
        self._half_width = sum(np.roll(eroded, int(k)) * w for k, w in zip(offsets, kernel))
        self._curvature = curvature

    @property
    def depth_profile(self):
        return self._depth_profile

    @depth_profile.setter
    def depth_profile(self, value):
        self._depth_profile = value
        self._frame_cache.clear()

    def __getstate__(self):
        state = dict(self.__dict__)
        state["_frame_cache"] = {}
        return state

    @memoized_frame
    def frame(self, station):
        parent = self.source.frame(station)
        # Material sections follow the plan tangent. Changing a crossing's
        # depth must not skew the banks in the drawing.
        tangent = Vec3(parent.tangent.x, 0, parent.tangent.z).unit()
        origin = parent.origin
        if self.depth_profile is not None:
            shift = self.depth_profile.value(station)
            origin = origin + Vec3(0, shift, 0)
        across = Vec3(0, 1, 0).cross(tangent)
        if across.dot(across) < 1e-10:
            raise ValueError("Canal centreline has a degenerate plan tangent")
        across = across.unit()
        normal = tangent.cross(across).unit()
        phase = math.tau * (station % self.length) / self.length
        angle = math.radians(
            self.style.banking_degrees + self.style.banking_variation * math.sin(phase)
        )
        across = across * math.cos(angle) + normal * math.sin(angle)
        return RibbonFrame(origin, tangent, across, tangent.cross(across).unit())

    def point(self, station, offset=0, z=0):
        return self.frame(station).point(offset, z)

    def width_at(self, station):
        return 2 * float(periodic_bspline(self._half_width, station / self.length))

    def water_width_at(self, station):
        return self.width_at(station) * self.style.water_width / self.width

    def quay_width_at(self, station):
        return (self.width_at(station) - self.water_width_at(station)) / 2

    def curvature_at(self, station):
        return float(periodic_bspline(self._curvature, station / self.length))

    def water_point_at_projection(self, x, z, station, lateral, margin=0.55):
        """Invert the curved surface chart locally; never jump to another return."""
        start = station
        for _ in range(10):
            p = self.point(station, lateral, 0.025)
            error = np.array([p.x - x, p.z - z])
            if np.linalg.norm(error) < 1e-8:
                if (
                    abs(lateral) <= self.water_width_at(station) / 2 - margin
                    and abs(station - start) < 5
                ):
                    return station, lateral, p
                return None
            h = 0.002
            velocity = (
                self.point(station + h, lateral, 0.025) - self.point(station - h, lateral, 0.025)
            ) * (1 / (2 * h))
            across = self.frame(station).across
            matrix = np.array([[velocity.x, across.x], [velocity.z, across.z]])
            if abs(np.linalg.det(matrix)) < 1e-8:
                return None
            ds, dl = np.linalg.solve(matrix, error)
            station -= ds
            lateral -= dl
            if abs(station - start) > 5:
                return None
        return None

    def nearest_station(self, x, z):
        values = np.linspace(0, self.length, 2048, endpoint=False)
        return float(
            min(
                values,
                key=lambda s: (self.frame(s).origin.x - x) ** 2 + (self.frame(s).origin.z - z) ** 2,
            )
        )


class CanalMesh(Mesh):
    def __init__(self, path):
        super().__init__(f"{getattr(path.source, 'index', 1) + 1:02d} / CANAL BRAID")
        self.path = path
        self.boundaries = {}
        self.features = []
        self.landmarks = {}


def surface_quad(mesh, points, color="#a5b4af"):
    """Two triangles give exact planar occlusion on a curved or banked strip."""
    a, b, c, d = points
    mesh.face((a, b, c), color, stroke=None, two_sided=True)
    mesh.face((a, c, d), color, stroke=None, two_sided=True)


def add_line(mesh, owner, points):
    if owner.startswith("02 / CANAL BRAID"):
        owner = owner.replace("02 / CANAL BRAID", mesh.owner, 1)
    primitive = mesh.line(points)
    primitive.owner = owner
    return primitive


class CanalRibbon:
    def __init__(self, path):
        self.path = path

    def build(self):
        path = self.path
        mesh = CanalMesh(path)
        faces = getattr(path, "face_signs", (1,))
        mesh.face_signs = faces
        n = max(128, math.ceil(path.length / path.style.step))
        stations = list(np.linspace(0, path.length, n + 1))

        def edge_points(s):
            f = path.frame(s)
            return [
                f.point(side * width, face * z)
                for face in faces
                for side in (-1, 1)
                for width, z in (
                    (path.water_width_at(s) / 2, 0),
                    (path.water_width_at(s) / 2, path.style.quay_height),
                    (path.width_at(s) / 2, path.style.quay_height),
                )
            ]

        def refine(a, b, level=0):
            mid = (a + b) / 2
            left, right, center = edge_points(a), edge_points(b), edge_points(mid)
            error = max(
                math.sqrt((m - (p + q) * 0.5).dot(m - (p + q) * 0.5))
                for p, q, m in zip(left, right, center)
            )
            if error > 0.022 and level < 7:
                return refine(a, mid, level + 1)[:-1] + refine(mid, b, level + 1)
            return [a, b]

        stations = [p for a, b in zip(stations, stations[1:]) for p in refine(a, b)[:-1]] + [
            path.length
        ]
        n = len(stations) - 1
        frames = [path.frame(float(s)) for s in stations]
        mesh.frames = tuple(frames)
        mesh.stations = tuple(stations)
        water = [path.water_width_at(float(s)) / 2 for s in stations]
        outer = [path.width_at(float(s)) / 2 for s in stations]
        height = path.style.quay_height

        for i in range(n):
            before = len(mesh.primitives)
            a, b = frames[i : i + 2]
            surface_quad(
                mesh,
                (
                    a.point(-water[i]),
                    b.point(-water[i + 1]),
                    b.point(water[i + 1]),
                    a.point(water[i]),
                ),
            )
            for side in (-1, 1):
                for face in faces:
                    z = face * height
                    surface_quad(
                        mesh,
                        (
                            a.point(side * water[i], z),
                            b.point(side * water[i + 1], z),
                            b.point(side * outer[i + 1], z),
                            a.point(side * outer[i], z),
                        ),
                        "#c9c1aa",
                    )
                lower = -height if len(faces) == 2 else 0
                surface_quad(
                    mesh,
                    (
                        a.point(side * water[i], lower),
                        b.point(side * water[i + 1], lower),
                        b.point(side * water[i + 1], height),
                        a.point(side * water[i], height),
                    ),
                    "#b6ae98",
                )
                if len(faces) == 2:
                    surface_quad(
                        mesh,
                        (
                            a.point(side * outer[i], lower),
                            b.point(side * outer[i + 1], lower),
                            b.point(side * outer[i + 1], height),
                            a.point(side * outer[i], height),
                        ),
                        "#b6ae98",
                    )
            for p in mesh.primitives[before:]:
                p.canal_stations = (float(stations[i]), float(stations[i + 1]))
                p.canal_shell = True

        for side, name in ((-1, "left"), (1, "right")):
            sections = [("water bank", water, 0, 1)]
            sections.extend(
                (part, offsets, face * height, face)
                for face in faces
                for part, offsets in (("quay lip", water), ("outer quay", outer))
            )
            for part, offsets, z, face in sections:
                key = ("underside " if face < 0 else "") + f"{name} {part}"
                points = tuple(f.point(side * w, z) for f, w in zip(frames, offsets))
                primitive = add_line(mesh, f"{mesh.owner} / {key}", points)
                primitive.boundary_side = side
                primitive.boundary_height = z
                primitive.boundary_outer = part == "outer quay"
                mesh.boundaries[key] = primitive

        # Quay joints stop at the water edge; they never resemble rail sleepers.
        for station in np.arange(5.1, path.length, 11.7):
            if path.quay_width_at(station) < 1.1:
                continue
            for side in (-1, 1):
                inner = path.water_width_at(station) / 2 + 0.18
                outer_edge = path.width_at(station) / 2 - 0.15
                for face in faces:
                    p = add_line(
                        mesh,
                        "02 / CANAL BRAID / "
                        + ("underside " if face < 0 else "")
                        + "paving joints",
                        (
                            path.point(station, side * inner, face * (height + 0.02)),
                            path.point(station, side * outer_edge, face * (height + 0.02)),
                        ),
                    )
                    if len(faces) == 2:
                        p.surface_facing = (path.frame(station).normal * face,) * len(p.points)

        # Short, uneven horizontal water strokes rather than transverse track ties.
        for row, station in enumerate(np.arange(1.27, path.length, 3.4)):
            if getattr(path, "in_twist", lambda _: False)(station):
                half = path.water_width_at(station) / 2
                for offset in (-half * 0.53, half * 0.1, half * 0.55):
                    coordinates = [
                        (float(station + t), float(offset + t * 0.22), 0.025)
                        for t in np.linspace(-0.8, 0.8, 9)
                    ]
                    p = add_line(
                        mesh, f"{mesh.owner} / water ripples", [path.point(*c) for c in coordinates]
                    )
                    p.water_coordinates = tuple(coordinates)
                    p.canal_stations = tuple(c[0] for c in coordinates)
                    p.material_ripple = True
                continue
            f = path.frame(station)
            half = path.water_width_at(station) / 2
            for offset in (-half * 0.53, half * (0.10 if row % 2 else -0.12), half * 0.55):
                h = 0.002
                velocity = (
                    path.point(station + h, offset, 0.025) - path.point(station - h, offset, 0.025)
                ) * (1 / (2 * h))
                matrix = np.array([[velocity.x, f.across.x], [velocity.z, f.across.z]])
                along, across = np.linalg.solve(matrix, np.array([1.0, 0.0]))
                center = path.point(station, offset, 0.025)
                length = 0.85 + (row % 3) * 0.12
                for _ in range(4):
                    samples = []
                    for t in np.linspace(-length, length, 5):
                        value = path.water_point_at_projection(
                            center.x + t, center.z, station + along * t, offset + across * t
                        )
                        if value is None:
                            break
                        samples.append(value)
                    if len(samples) == 5:

                        def refine_water(a, b, level=0):
                            point = (a[2] + b[2]) * 0.5
                            middle = path.water_point_at_projection(
                                point.x, point.z, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
                            )
                            if middle is None:
                                return [a, b]
                            delta = middle[2] - point
                            if delta.dot(delta) > 0.012**2 and level < 7:
                                return refine_water(a, middle, level + 1)[:-1] + refine_water(
                                    middle, b, level + 1
                                )
                            return [a, b]

                        samples = [
                            v for a, b in zip(samples, samples[1:]) for v in refine_water(a, b)[:-1]
                        ] + [samples[-1]]
                        p = add_line(mesh, f"{mesh.owner} / water ripples", [v[2] for v in samples])
                        p.water_coordinates = tuple(
                            (float(s), float(y), 0.025) for s, y, _ in samples
                        )
                        p.canal_stations = tuple(float(s) for s, _, _ in samples)
                        break
                    length *= 0.65
                    if length < 0.3:
                        break
        if len(faces) == 2:
            ripples = [p for p in mesh.primitives if hasattr(p, "water_coordinates")]
            for p in ripples:
                p.surface_facing = tuple(path.frame(c[0]).normal for c in p.water_coordinates)
                coordinates = tuple(
                    (station, lateral, -z) for station, lateral, z in p.water_coordinates
                )
                underside = add_line(
                    mesh,
                    f"{mesh.owner} / underside water ripples",
                    [path.point(*c) for c in coordinates],
                )
                underside.water_coordinates = coordinates
                underside.canal_stations = tuple(c[0] for c in coordinates)
                underside.material_ripple = True
                underside.surface_facing = tuple(path.frame(c[0]).normal * -1 for c in coordinates)
        return mesh
