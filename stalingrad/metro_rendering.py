"""Visible-face strokes and continuous path cleanup for the sparse metro."""

import xml.etree.ElementTree as ET

import numpy as np
from shapely import STRtree
from shapely.geometry import LineString, Point

from .plotter import PlotterRenderer
from .svg import SVG_HEADER, parse_polyline_path


def join_nearby_paths(lines, gap=0.45):
    """Weld aligned tiny visibility gaps without spanning a bridge or a train."""
    paths = [list(line.coords) for line in lines]
    while True:
        # Query only neighboring endpoints. Scanning every pair on each join
        # made fragmented drawings disproportionately expensive to clean up.
        endpoints = []
        directions = []
        for path in paths:
            for end in (0, -1):
                point = np.array(path[end])
                direction = point - np.array(path[1 if end == 0 else -2])
                direction /= max(np.linalg.norm(direction), 1e-12)
                endpoints.append(point)
                directions.append(direction)
        if not endpoints:
            break
        geometry = [Point(point) for point in endpoints]
        tree = STRtree(geometry)
        rows, columns = tree.query(geometry, predicate="dwithin", distance=gap + 1e-12)
        candidates = []
        for first, second in zip(rows, columns):
            i, j = int(first) // 2, int(second) // 2
            if i >= j:
                continue
            ia, ib = (0 if int(first) % 2 == 0 else -1), (0 if int(second) % 2 == 0 else -1)
            pa, pb = endpoints[first], endpoints[second]
            va, vb = directions[first], directions[second]
            delta = pb - pa
            length = float(np.linalg.norm(delta))
            if length > gap or va.dot(vb) > -0.8:
                continue
            if length > 0.02 and (delta.dot(va) < length * 0.5 or delta.dot(vb) > -length * 0.5):
                continue
            candidates.append((length, i, j, ia, ib))
        if not candidates:
            break
        _, i, j, ia, ib = min(candidates)
        a = paths[i] if ia == -1 else paths[i][::-1]
        b = paths[j] if ib == 0 else paths[j][::-1]
        paths[i] = a + b
        paths.pop(j)
    return [LineString(p) for p in paths]


class SparseMetroRenderer(PlotterRenderer):
    def __init__(self, *args, min_fragment=0.55, simplify=0.025, continuous=True, **kwargs):
        super().__init__(*args, **kwargs)
        self.min_fragment = min_fragment
        self.simplify = simplify
        self.continuous = continuous

    def _strokes(self, primitives, camera, reflection=False, scale=1):
        result = []
        solids = [
            p for p in primitives if p.owner.endswith(("/ simple iron columns", "/ metro train"))
        ]
        result.extend(super()._strokes(solids, camera, reflection, scale))
        for p in primitives:
            if p.fill or not p.stroke:
                continue
            projected = [(x, y, d + 0.045) for x, y, d in (camera.project(q) for q in p.points)]
            facing = getattr(p, "surface_facing", None)
            if facing is not None:
                # Clip continuous face details at the actual change of side,
                # interpolating the endpoint instead of chopping into samples.
                values = [n.dot(camera.direction) for n in facing]
                run = []
                for a, b, va, vb in zip(projected, projected[1:], values, values[1:]):
                    if va <= 0 and vb <= 0:
                        if len(run) > 1:
                            result.append((p.owner, run))
                        run = []
                        continue
                    start, end = a, b
                    if (va > 0) != (vb > 0):
                        t = va / (va - vb)
                        edge = tuple(x + (y - x) * t for x, y in zip(a, b))
                        if va <= 0:
                            start = edge
                        else:
                            end = edge
                    if not run:
                        run = [start]
                    run.append(end)
                    if vb <= 0:
                        result.append((p.owner, run))
                        run = []
                if len(run) > 1:
                    result.append((p.owner, run))
                continue
            result.append((p.owner, projected))
        return result

    def _view(self, view, rect, prefix):
        raw = super()._view(view, rect, prefix)
        root = ET.fromstring(f"<svg {SVG_HEADER}>{raw}</svg>")
        count, total = 0, 0.0
        for group in root.iter():
            if "data-structure" not in group.attrib:
                continue
            elements = []
            lines = []
            for element in list(group):
                if element.tag.split("}")[-1] != "path":
                    continue
                points = parse_polyline_path(element.attrib["d"])
                lines.append(LineString(points))
                elements.append(element)
            if self.continuous and group.attrib["data-structure"].endswith(
                ("/ running rails", "/ girder outlines")
            ):
                lines = join_nearby_paths(lines, gap=self.pen_width * 1.5)
            for element in elements:
                group.remove(element)
            for line in lines:
                line = line.simplify(self.simplify)
                if line.length < self.min_fragment:
                    continue
                element = ET.SubElement(group, "{http://www.w3.org/2000/svg}path")
                element.attrib["d"] = self._path(line.coords)
                count += 1
                total += line.length
        self.stats[prefix] = {
            "paths": count,
            "length_mm": round(total, 1),
            "min_fragment_mm": self.min_fragment,
            "pen_width_mm": self.pen_width,
        }
        print(
            f"    Plotting cleanup: {count:,} paths, {total / 1000:.1f} m of ink; fragments below {self.min_fragment:g} mm removed.",
            flush=True,
        )
        ET.register_namespace("", "http://www.w3.org/2000/svg")
        ET.register_namespace("inkscape", "http://www.inkscape.org/namespaces/inkscape")
        return ET.tostring(root[0], encoding="unicode")
