"""Visible-face strokes and continuous path cleanup for the sparse metro."""

import xml.etree.ElementTree as ET

import numpy as np
from shapely import STRtree
from shapely.geometry import LineString, Point

from .plotter import PlotterRenderer
from .projection import Projection
from .svg import SVG_HEADER, parse_polyline_path


def join_nearby_paths(lines, gap=0.45, forbidden=None):
    """Resolve compatible endpoints once, then assemble non-cyclic chains."""
    paths = [list(line.coords) for line in lines]
    if not paths:
        return []
    endpoints, directions = [], []
    for path in paths:
        for end in (0, -1):
            point = np.array(path[end])
            direction = point - np.array(path[1 if end == 0 else -2])
            endpoints.append(point)
            directions.append(direction / max(np.linalg.norm(direction), 1e-12))
    tree = STRtree([Point(point) for point in endpoints])
    rows, columns = tree.query(tree.geometries, predicate="dwithin", distance=gap + 1e-12)
    candidates = []
    for first, second in zip(rows, columns):
        first, second = int(first), int(second)
        if first // 2 >= second // 2:
            continue
        delta = endpoints[second] - endpoints[first]
        length = float(np.linalg.norm(delta))
        if (
            forbidden is not None
            and length > 1e-9
            and LineString((endpoints[first], endpoints[second])).intersects(forbidden)
        ):
            continue
        va, vb = directions[first], directions[second]
        if length > gap or va.dot(vb) > -0.8:
            continue
        if length > 0.02 and (delta.dot(va) < length * 0.5 or delta.dot(vb) > -length * 0.5):
            continue
        candidates.append((length, first, second))
    parent = list(range(len(paths)))
    links = {}

    def root(index):
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    for _, first, second in sorted(candidates):
        a, b = root(first // 2), root(second // 2)
        if first in links or second in links or a == b:
            continue
        links[first], links[second] = second, first
        parent[max(a, b)] = min(a, b)
    result, visited = [], set()
    for index in range(len(paths)):
        if index in visited:
            continue
        entry = next((end for end in (2 * index, 2 * index + 1) if end not in links), None)
        if entry is None:
            continue
        chain = []
        while True:
            node, side = divmod(entry, 2)
            visited.add(node)
            chain.extend(paths[node] if side == 0 else paths[node][::-1])
            exit_endpoint = 2 * node + (1 - side)
            if exit_endpoint not in links:
                break
            entry = links[exit_endpoint]
        result.append(LineString(chain))
    return result


def close_shaft_ends(lines, feet, *, axis_tolerance=0.8, covered_tolerance=0.08):
    """Close each visible support shaft where it meets its own deck.

    Hidden-line removal leaves the two shaft silhouettes open when the
    capital is concealed by the deck. The far end from each projected foot
    is the deck side; the base end already has its plinth outline.
    """
    closures = []
    for foot in map(np.asarray, feet):
        shafts = []
        for index, line in enumerate(lines):
            coords = np.asarray(line.coords)
            if line.length < 2.0:
                continue
            near, far = sorted((coords[0], coords[-1]), key=lambda p: np.linalg.norm(p - foot))
            direction = far - near
            length = np.linalg.norm(direction)
            if length < 1e-9:
                continue
            direction /= length
            normal = np.array([-direction[1], direction[0]])
            offset = float((near - foot) @ normal)
            if abs(offset) > axis_tolerance or (near - foot) @ direction < -axis_tolerance:
                continue
            shafts.append((direction, offset, far, index, line.length))
        if len(shafts) < 2:
            continue
        # Cluster the silhouettes of this foot's shaft by their direction.
        reference = max(shafts, key=lambda s: s[4])[0]
        shafts = [s for s in shafts if s[0] @ reference > 0.995]
        middle = (min(s[1] for s in shafts) + max(s[1] for s in shafts)) / 2
        sides = [
            [s for s in shafts if s[1] < middle],
            [s for s in shafts if s[1] >= middle],
        ]
        if not all(sides):
            continue
        sides = [max(side, key=lambda s: (s[2] - foot) @ reference) for side in sides]
        if sides[1][1] - sides[0][1] < 0.15:
            continue
        a, b = sides[0][2], sides[1][2]
        cap = LineString((a, b))
        shaft_indices = {s[3] for s in shafts}
        covered = any(
            cap.buffer(covered_tolerance).intersection(line).length > cap.length * 0.7
            for index, line in enumerate(lines)
            if index not in shaft_indices
        )
        if covered:
            continue
        closures.append(cap)
    return closures


class SparseMetroRenderer(PlotterRenderer):
    def __init__(
        self,
        *args,
        min_fragment=0.55,
        simplify=0.025,
        continuous=True,
        detail_min_fragment=None,
        bridge_visibility=None,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        self.min_fragment = min_fragment
        self.simplify = simplify
        self.continuous = continuous
        self.detail_min_fragment = detail_min_fragment
        self.bridge_visibility = bridge_visibility

    def _strokes(self, primitives, camera, reflection=False, scale=1):
        result = []
        solids = [
            p for p in primitives if p.owner.endswith(("/ simple iron columns", "/ metro train"))
        ]
        solid_strokes = super()._strokes(solids, camera, reflection, scale)
        if self.bridge_visibility is None:
            result.extend(solid_strokes)
        else:
            for owner, path in solid_strokes:
                for a, b in zip(path, path[1:]):
                    for piece in self.bridge_visibility.shadow_clip(a, b):
                        result.append((owner, piece))
        for p in primitives:
            if p.fill or not p.stroke:
                continue
            projected = [(x, y, d + 0.045) for x, y, d in (camera.project(q) for q in p.points)]
            # Truss rows belong to opposite outward-facing sides. Two-sided
            # line geometry does not make the rear structural side visible.
            side_facing = getattr(p, "side_facing", None)
            if (
                self.bridge_visibility is not None
                and getattr(self.bridge_visibility.reference, "paired_arches", False)
                and p.two_sided
                and side_facing is not None
                and p.owner.endswith(("/ side arches", "/ truss bracing"))
            ):
                side_facing = None
            facing = side_facing if side_facing is not None else getattr(p, "surface_facing", None)
            silhouette = 1e-8 if side_facing is not None else 0
            if self.bridge_visibility is not None:
                values = (
                    [n.dot(camera.direction) + silhouette for n in facing]
                    if facing is not None
                    else None
                )
                for i, (a, b) in enumerate(zip(projected, projected[1:])):
                    start, end = a, b
                    if values is not None:
                        va, vb = values[i : i + 2]
                        if va <= 0 and vb <= 0:
                            continue
                        if (va > 0) != (vb > 0):
                            t = va / (va - vb)
                            edge = tuple(x + (y - x) * t for x, y in zip(a, b))
                            if va <= 0:
                                start = edge
                            else:
                                end = edge
                    stroke_owner = self.bridge_visibility.stroke_owner(p, i, start, end, p.owner)
                    for piece in self.bridge_visibility.clip(p, i, start, end):
                        for visible in self.bridge_visibility.local_clip(
                            p, i, *piece, stroke_owner
                        ):
                            result.append((stroke_owner, visible))
                continue
            if facing is not None:
                # Clip continuous face details at the actual change of side,
                # interpolating the endpoint instead of chopping into samples.
                values = [n.dot(camera.direction) + silhouette for n in facing]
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
        projection = Projection.fit(self.primitives, view.camera, rect)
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
                forbidden = (
                    self.bridge_visibility.forbidden_joins(
                        group.attrib["data-structure"], projection
                    )
                    if self.bridge_visibility
                    else None
                )
                lines = join_nearby_paths(lines, gap=self.pen_width * 1.5, forbidden=forbidden)
            if group.attrib["data-structure"].endswith("/ simple iron columns"):
                feet = [
                    projection.to_page(*view.camera.project(foot)[:2])
                    for mesh in self.meshes
                    for _, foot in getattr(mesh, "pillar_records", ())
                ]
                lines = lines + close_shaft_ends(lines, feet)
            for element in elements:
                group.remove(element)
            for line in lines:
                line = line.simplify(self.simplify)
                threshold = self.min_fragment
                if self.detail_min_fragment is not None and group.attrib["data-structure"].endswith(
                    (
                        "/ truss bracing",
                        "/ side arches",
                        "/ underside diagonal bracing",
                        "/ underside cross beams",
                        "/ evenly spaced sleepers",
                    )
                ):
                    threshold = max(threshold, self.detail_min_fragment)
                if line.length < threshold:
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
