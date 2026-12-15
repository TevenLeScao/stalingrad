"""Whole-assembly opacity bounded by actual deck edges and arch chords."""

from bisect import bisect_right

from shapely.geometry import Polygon


def clip_station_polygon(points, low, high):
    """Clip projected vertices with their exact carrier stations."""
    for boundary, above in ((low, True), (high, False)):
        output = []
        for (a, sa), (b, sb) in zip(points, points[1:] + points[:1]):
            inside_a = sa >= boundary if above else sa <= boundary
            inside_b = sb >= boundary if above else sb <= boundary
            if inside_a:
                output.append((a, sa))
            if inside_a != inside_b:
                t = (boundary - sa) / (sb - sa)
                output.append((tuple(x + (y - x) * t for x, y in zip(a, b)), boundary))
        points = output
        if len(points) < 3:
            return []
    return points


def assembly_cells(reference, camera, track, start, end, gap=0):
    """Slab faces plus each closed arch side, without a convex envelope."""
    railway = reference.railways[track]
    mesh = reference.tracks[track]
    cells = []

    def stations(primitive):
        values = getattr(primitive, "braid_parameters", None)
        if values is not None and len(values) == len(primitive.points):
            unwrapped = [values[0]]
            for a, b in zip(values, values[1:]):
                unwrapped.append(unwrapped[-1] + (b - a + 0.5) % 1 - 0.5)
            return [railway.station_at_parameter(u) for u in unwrapped]
        return getattr(primitive, "metro_stations", None)

    def add(vertices):
        vertices = clip_station_polygon(vertices, start, end)
        if len(vertices) < 3:
            return
        polygon = Polygon([p[:2] for p, s in vertices])
        if not polygon.is_valid:
            polygon = polygon.buffer(0)
        if gap:
            polygon = polygon.buffer(gap)
        if polygon.area > 1e-9:
            cells.append((polygon, min(p[2] for p, s in vertices) - 0.25))

    edges = {-1: {}, 1: {}}
    for primitive in mesh.primitives:
        ss = stations(primitive)
        if ss is None:
            continue
        if primitive.fill and hasattr(primitive, "deck_role"):
            add(list(zip([camera.project(p) for p in primitive.points], ss)))
        if primitive.owner.endswith("/ girder outlines"):
            for point, s in zip(primitive.points, ss):
                frame = railway.frame(s)
                side = 1 if (point - frame.origin).dot(frame.across) >= 0 else -1
                edges[side][s] = camera.project(point)

    edge_rows = {side: sorted(row.items()) for side, row in edges.items()}
    edge_stations = {side: [s for s, p in row] for side, row in edge_rows.items()}

    def foot(side, s):
        row = edge_rows[side]
        if len(row) < 2:
            return camera.project(railway.frame(s).point(side * railway.width_at(s) / 2))
        index = max(0, min(len(row) - 2, bisect_right(edge_stations[side], s) - 1))
        sa, a = row[index]
        sb, b = row[index + 1]
        t = max(0, min(1, (s - sa) / (sb - sa)))
        return tuple(x + (y - x) * t for x, y in zip(a, b))

    for primitive in mesh.primitives:
        if not primitive.owner.endswith("/ side arches") or not hasattr(primitive, "panel"):
            continue
        ss = stations(primitive)
        if ss is None or max(ss) - min(ss) < 1e-8:
            continue
        side = primitive.panel[1]
        tops = [camera.project(p) for p in primitive.points]
        for a, b, sa, sb in zip(tops, tops[1:], ss, ss[1:]):
            if abs(sb - sa) < 1e-9:
                continue
            add([(a, sa), (b, sb), (foot(side, sb), sb), (foot(side, sa), sa)])
    return cells
