"""Place canal landmarks independently of mesh construction and rendering."""

import math
from dataclasses import dataclass

import numpy as np
from shapely.geometry import LineString, Point

from .geometry import Vec3
from .ribbon_geometry import RibbonFrame


@dataclass(frozen=True)
class CanalLayout:
    head: float
    head_side: int
    head_scale: float
    swim: float
    anchor: float

    def inward_side(self, path):
        frame = path.frame(self.head)
        near = [path.frame(self.head + offset).origin for offset in (-18, 18)]
        toward = (near[0] + near[1]) * 0.5 - frame.origin
        value = frame.across.dot(Vec3(toward.x, 0, toward.z))
        return self.head_side if abs(value) < 1e-8 else (1 if value > 0 else -1)

    def exterior_boat_frame(self, path, scale, *, station=None, from_below=False):
        return exterior_boat_frame(
            path, self.anchor if station is None else station, scale, from_below=from_below
        )


def exterior_boat_frame(path, station, scale, *, from_below=False):
    """Pose the moored boat independently of the canal's clearance solve."""
    frame = path.frame(station)
    base_across = Vec3(0, 1, 0).cross(frame.tangent).unit()
    near = [path.frame(station + offset).origin for offset in (-18, 18)]
    toward = (near[0] + near[1]) * 0.5 - frame.origin
    outward_sign = -1 if base_across.dot(Vec3(toward.x, 0, toward.z)) > 0 else 1
    outward = base_across * outward_sign
    tangent = frame.tangent * outward_sign
    bank = math.radians(65 if from_below else -25)
    across = outward * math.cos(bank) + Vec3(0, 1, 0) * math.sin(bank)
    normal = tangent.cross(across).unit()
    quay_extent = path.width_at(station) / 2 * abs(
        frame.across.dot(outward)
    ) + path.style.quay_height * abs(frame.normal.dot(outward))
    offset = quay_extent + 1.5 * scale * math.cos(bank) + (0.25 if from_below else 1.0)
    origin = frame.origin + outward * offset
    if from_below:
        # Let the far quay cover the lower hull, with the cabin above its rim.
        origin = origin - outward * (1.6 * scale) + Vec3(0, -3.0 * scale, 0)
        tangent, across = tangent * -1, across * -1
    return RibbonFrame(origin, tangent, across, normal)


def detail_layout(path, reference, index):
    positions = np.linspace(0, path.length, 1024, endpoint=False)
    other = [
        LineString([(r.center(u).x, r.center(u).z) for u in np.linspace(0, 1, 1025)])
        for i, r in enumerate(reference.railways)
        if i != index
    ]
    anchor = path.source.station_at_parameter(path.source.snapshot_u)

    def separation(a, b):
        return abs((a - b + path.length / 2) % path.length - path.length / 2)

    head = float(
        max(
            (s for s in positions if separation(s, anchor) > 26),
            key=lambda s: path.frame(s).origin.z,
        )
    )
    f = path.frame(head)
    near = [path.frame(head + t).origin for t in (-18, 18)]
    toward = (near[0] + near[1]) * 0.5 - f.origin
    side = 1 if f.across.dot(Vec3(toward.x, 0, toward.z)) > 0 else -1
    head_scale = min(1.0, max(0.55, 1 / max(path.curvature_at(head), 1e-8) / 22))
    used = [(head, 20), (anchor, 10)]

    def choose(extent, target=None):
        candidates = [
            s
            for s in positions
            if all(separation(s, a) > extent + r + 2 for a, r in used)
            and min(path.water_width_at(s + t) for t in np.linspace(-extent, extent, 17)) > 5.5
        ]
        if not candidates:
            candidates = [
                s for s in positions if all(separation(s, a) > extent + r for a, r in used)
            ]
        if not candidates:
            candidates = list(positions)

        def score(s):
            p = path.frame(s).origin
            point = Point(p.x, p.z)
            clear = min(line.distance(point) for line in other)
            preference = (
                0 if target is None else 0.08 * math.hypot(p.x - target[0], p.z - target[1])
            )
            return clear - preference + 0.015 * math.hypot(p.x, p.z)

        value = float(max(candidates, key=score))
        used.append((value, extent + 3))
        return value

    targets = ((-65, 5), (7, -45), (65, -45))
    swim = choose(13, targets[index])
    return CanalLayout(head, side, head_scale, swim, anchor)
