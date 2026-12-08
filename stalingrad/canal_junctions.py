"""Surface records and periodic plateau profiles for the canal depth solver."""

from dataclasses import dataclass

from shapely.geometry import Polygon

from .plotter import plane_from_points


def polygons(geometry):
    if geometry.is_empty:
        return []
    if geometry.geom_type == "Polygon":
        return [geometry]
    return [p for g in getattr(geometry, "geoms", []) for p in polygons(g)]


@dataclass
class Record:
    polygon: object
    plane: tuple
    stations: tuple


def records(primitives):
    result = []
    for p in primitives:
        if not p.fill:
            continue
        xyz = [(q.x, q.z, q.y) for q in p.points]
        plane = plane_from_points(xyz)
        if plane is None:
            continue
        poly = Polygon([(x, z) for x, z, _ in xyz])
        if not poly.is_valid:
            poly = poly.buffer(0)
        if not poly.is_empty and poly.area > 1e-8:
            result.append(Record(poly, plane, getattr(p, "canal_stations", ())))
    return result


class JunctionDepth:
    def __init__(self, length, intervals):
        self.length = length
        self.intervals = sorted(intervals)

    def _segment(self, station):
        s = station % self.length
        if not self.intervals:
            return None
        for a, b, value in self.intervals:
            if a <= s <= b:
                return (0.0, 1.0, value, value, 0.0)
        previous = max((r for r in self.intervals if r[1] < s), default=None)
        following = min((r for r in self.intervals if r[0] > s), default=None)
        if previous is None:
            a, b, value = self.intervals[-1]
            previous = (a - self.length, b - self.length, value)
        if following is None:
            a, b, value = self.intervals[0]
            following = (a + self.length, b + self.length, value)
        span = following[0] - previous[1]
        t = (s - previous[1]) / span
        return previous[1], following[0], previous[2], following[2], t

    def value(self, station):
        segment = self._segment(station)
        if segment is None:
            return 0.0
        _, _, a, b, t = segment
        smooth = t**3 * (10 - 15 * t + 6 * t * t)
        return a + (b - a) * smooth

    def derivative(self, station):
        segment = self._segment(station)
        if segment is None:
            return 0.0
        start, end, a, b, t = segment
        return (b - a) * 30 * t * t * (1 - t) ** 2 / (end - start)
