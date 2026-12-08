"""Hidden-line removal and genuinely line-only, machine-friendly SVG export.

Projected opaque polygons are used ONLY for visibility computation. For each
stroke segment, polygon intersection and interpolated camera depth remove the
parts behind nearer geometry, even when depth changes along a long face.
The delivered file contains physical-mm black paths, with no filled objects,
transparency, masks, clipping, fonts, or images. All cropping is baked into paths.
"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass
from html import escape
from pathlib import Path

import numpy as np
from shapely import STRtree, line_merge
from shapely.geometry import LineString, MultiLineString, Polygon, box

from .geometry import Camera, Primitive, Vec3
from .projection import Page, Projection
from .stroke_font import stroke_text
from .svg import SVG_HEADER, VIEWS, SvgRenderer, View, num, visible


@dataclass
class Surface:
    polygon: Polygon
    plane: tuple[float, float, float]  # depth = A*x + B*y + C


def plane_from_points(
    points: list[tuple[float, float, float]],
) -> tuple[float, float, float] | None:
    a = np.array(points[0])
    for i in range(1, len(points) - 1):
        normal = np.cross(np.array(points[i]) - a, np.array(points[i + 1]) - a)
        if abs(normal[2]) > 1e-9:
            aa, bb = -normal[0] / normal[2], -normal[1] / normal[2]
            return float(aa), float(bb), float(a[2] - aa * a[0] - bb * a[1])
    return None


def line_parts(geometry):
    if geometry.is_empty:
        return []
    if geometry.geom_type == "LineString":
        return [geometry]
    if hasattr(geometry, "geoms"):
        return [p for g in geometry.geoms for p in line_parts(g)]
    return []


class HiddenLineSolver:
    """Spatially indexed vector visibility, independent of painter ordering."""

    def __init__(self, surfaces: list[Surface], epsilon: float = 0.012):
        self.surfaces = surfaces
        self.tree = STRtree([s.polygon for s in surfaces])
        self.epsilon = epsilon
        self.planes = np.array([s.plane for s in surfaces], dtype=float).reshape((-1, 3))

    def segment(self, a: tuple[float, float, float], b: tuple[float, float, float]):
        x, y, d = a
        dx, dy, dd = b[0] - x, b[1] - y, b[2] - d
        length2 = dx * dx + dy * dy
        if length2 < 1e-12:
            return []
        line = LineString([(x, y), (x + dx, y + dy)])
        indices = self.tree.query(line)
        if not len(indices):
            return [[(x, y), (x + dx, y + dy)]]
        planes = self.planes[indices]
        delta0 = planes[:, 0] * x + planes[:, 1] * y + planes[:, 2] - d - self.epsilon
        delta1 = (
            planes[:, 0] * (x + dx)
            + planes[:, 1] * (y + dy)
            + planes[:, 2]
            - (d + dd)
            - self.epsilon
        )
        # Skip faces entirely behind the stroke before costly polygon clipping.
        candidates = np.flatnonzero(np.maximum(delta0, delta1) > 0)
        intervals = []
        for j in candidates:
            i = indices[j]
            lo, hi = 0.0, 1.0
            v0, v1 = float(delta0[j]), float(delta1[j])
            if v0 <= 0:
                lo = -v0 / (v1 - v0)
            elif v1 <= 0:
                hi = -v0 / (v1 - v0)
            if hi - lo < 1e-8:
                continue
            for part in line_parts(self.surfaces[i].polygon.intersection(line)):
                p, q = part.coords[0], part.coords[-1]
                t0 = ((p[0] - x) * dx + (p[1] - y) * dy) / length2
                t1 = ((q[0] - x) * dx + (q[1] - y) * dy) / length2
                start, end = max(lo, min(t0, t1)), min(hi, max(t0, t1))
                if end - start > 1e-8:
                    intervals.append((start, end))
            if intervals and any(s < 1e-8 and e > 1 - 1e-8 for s, e in intervals):
                return []
        intervals.sort()
        merged = []
        for start, end in intervals:
            if merged and start <= merged[-1][1] + 1e-7:
                merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
            else:
                merged.append((start, end))
        result = []
        cursor = 0.0
        for start, end in merged + [(1.0, 1.0)]:
            if start - cursor > 1e-7:
                result.append(
                    [(x + dx * cursor, y + dy * cursor), (x + dx * start, y + dy * start)]
                )
            cursor = max(cursor, end)
        return result


class PlotterRenderer(SvgRenderer):
    def __init__(self, *args, pen_width: float = 0.18, crease_angle: float = 30, **kwargs):
        super().__init__(*args, **kwargs)
        self.pen_width = pen_width
        self.crease_angle = crease_angle
        self.stats = {}

    def _selected(self, view: View) -> list[Primitive]:
        if not view.cutaway_context:
            return self.primitives
        selected = []
        for mesh in self.meshes:
            if mesh.owner == "ParisBlock":
                center = Vec3(
                    sum(p.center.x for p in mesh.primitives) / len(mesh.primitives),
                    sum(p.center.y for p in mesh.primitives) / len(mesh.primitives),
                    0,
                )
                if view.camera.project(center)[2] > 0:
                    continue
            selected.extend(mesh.primitives)
        return selected

    def _project(self, p: Vec3, camera: Camera, reflection: bool):
        if reflection:
            level = self.water[0].z if self.water else -0.65
            p = Vec3(p.x, p.y, 2 * level - p.z)
        return camera.project(p)

    def _front(self, p: Primitive, camera: Camera, reflection: bool):
        if not reflection:
            return visible(p, camera)
        if p.normal is None or p.two_sided:
            return True
        return Vec3(p.normal.x, p.normal.y, -p.normal.z).dot(camera.direction) > 1e-6

    def _surfaces(self, primitives, camera, reflection=False):
        result = []
        for p in primitives:
            if not p.fill or not self._front(p, camera, reflection):
                continue
            points = [self._project(q, camera, reflection) for q in p.points]
            plane = plane_from_points(points)
            if plane is None:
                continue
            poly = Polygon([(x, y) for x, y, _ in points])
            if p.owner == "SiteBase" and self.water:
                # The site floor has a real opening for the lower water plane.
                hole = [camera.project(Vec3(q.x, q.y, p.points[0].z))[:2] for q in self.water]
                poly = poly.difference(Polygon(hole))
            if not poly.is_valid:
                poly = poly.buffer(0)
            if not poly.is_empty and poly.area > 1e-9:
                result.append(Surface(poly, plane))
        return result

    def _strokes(self, primitives, camera, reflection=False, scale=1):
        """Explicit details plus silhouettes/creases; omit coplanar mesh seams."""
        edges = defaultdict(list)
        result = []
        axes = set()
        for p in primitives:
            front = self._front(p, camera, reflection)
            if p.owner == "SiteBase":
                continue
            if p.plot_axis and p.plot_width * scale < self.pen_width * 1.9:
                key = (p.owner, p.plot_axis)
                if key not in axes:
                    axes.add(key)
                    result.append((p.owner, p.plot_axis, p.plot_width * 0.8))
                continue
            if p.fill:
                for i, a in enumerate(p.points):
                    b = p.points[(i + 1) % len(p.points)]
                    ka = tuple(round(n, 5) for n in (a.x, a.y, a.z))
                    kb = tuple(round(n, 5) for n in (b.x, b.y, b.z))
                    if ka == kb:
                        continue
                    key = (p.owner, tuple(sorted((ka, kb))))
                    edges[key].append((p, a, b, front))
            elif front and p.stroke:
                result.append((p.owner, p.points, 0))
            if front:
                for detail in p.details:
                    if p.owner == "IronColumn" and scale < 1.4 and detail.fill is None:
                        continue
                    pts = detail.points
                    if detail.fill:
                        result.append((p.owner, pts + (pts[0],), 0))
                    elif detail.stroke:
                        result.append((p.owner, pts, 0))
        crease = math.cos(math.radians(self.crease_angle))
        for (_, key), members in edges.items():
            fronts = [m for m in members if m[3]]
            if not fronts:
                continue
            p, a, b, _ = fronts[0]
            draw = len(members) == 1 or len(fronts) < len(members)
            # Explicit outlined solids retain their engineering edges.
            draw = draw or any(m[0].stroke for m in fronts)
            if not draw:
                threshold = (
                    math.cos(math.radians(20)) if p.owner in ("PlaneTree", "Poplar") else crease
                )
                normals = [m[0].normal for m in fronts if m[0].normal]
                draw = any(
                    n.dot(other) < threshold
                    for i, n in enumerate(normals)
                    for other in normals[i + 1 :]
                )
            if draw:
                result.append((p.owner, (a, b), 0))
        projected = []
        for owner, points, bias in result:
            path = []
            for p in points:
                x, y, d = self._project(p, camera, reflection)
                path.append((x, y, d + bias))
            projected.append((owner, path))
        return projected

    @staticmethod
    def _path(points):
        return "M " + " L ".join(f"{num(x)},{num(y)}" for x, y in points)

    def _view(self, view: View, rect, prefix):
        x, y, w, h = rect
        camera = view.camera
        world = self._selected(view)
        primitives = self.ground.primitives + world
        projection = Projection.fit(primitives, camera, rect)
        scale = projection.scale
        clip = box(x, y, x + w, y + h)
        surfaces = self._surfaces(primitives, camera)
        solver = HiddenLineSolver(surfaces)
        collected = defaultdict(list)

        def add(owner, path, reflected=False):
            coords = [projection.to_page(px, py) for px, py in path]
            # Quantization makes adjacent visibility fragments merge exactly.
            coords = [(round(px, 3), round(py, 3)) for px, py in coords]
            line = LineString(coords)
            for part in line_parts(line.intersection(clip)):
                if part.length >= 0.025:
                    collected[owner].append(part)

        print(f"  {view.title}: removing hidden lines...", flush=True)
        for owner, path in self._strokes(primitives, camera, scale=scale):
            for a, b in zip(path, path[1:]):
                for segment in solver.segment(a, b):
                    add(owner, segment)
        if self.water:
            water = Polygon([camera.project(p)[:2] for p in self.water])
            # Reflections also respect the real quays, stairs and foreground trees.
            reflective_surfaces = self._surfaces(self.reflections, camera, True)
            # The water itself must not hide its virtual reflected image.
            above = [s for s in self._surfaces(world, camera)]
            reflection_solver = HiddenLineSolver(above + reflective_surfaces)
            for owner, path in self._strokes(self.reflections, camera, True, scale=scale):
                for a, b in zip(path, path[1:]):
                    if not LineString([a[:2], b[:2]]).intersects(water):
                        continue
                    for segment in reflection_solver.segment(a, b):
                        for part in line_parts(LineString(segment).intersection(water)):
                            coords = list(part.coords)
                            # Explicit broken strokes, never opacity or SVG dashes.
                            length = part.length
                            if length < 0.2 / scale:
                                continue
                            count = max(1, math.ceil(length * scale / 0.8))
                            for j in range(count):
                                start = j / count
                                end = min(1, (j + 0.62) / count)
                                p0 = part.interpolate(start, normalized=True)
                                p1 = part.interpolate(end, normalized=True)
                                add("Water reflections", [(p0.x, p0.y), (p1.x, p1.y)])
            # Sparse ripple strokes are clipped geometrically and then visible-tested.
            wx0, wy0, wx1, wy1 = water.bounds
            yy = wy0 + 0.8
            row = 0
            while yy < wy1:
                xx = wx0 + (row % 4) * 1.5
                while xx < wx1:
                    length = 2 + (row % 5) * 0.6
                    for part in line_parts(
                        LineString([(xx, yy), (xx + length, yy)]).intersection(water)
                    ):
                        pts = list(part.coords)
                        # Ripples are at the water plane, so the same occlusion solver applies.
                        plane = plane_from_points([camera.project(p) for p in self.water])
                        depth = lambda point: plane[0] * point[0] + plane[1] * point[1] + plane[2]
                        a = (*pts[0], depth(pts[0]) + 0.02)
                        b = (*pts[-1], depth(pts[-1]) + 0.02)
                        for segment in solver.segment(a, b):
                            add("Water ripples", segment)
                    xx += length + 3.7
                yy += 1.9
                row += 1
        # Exact duplicate removal and endpoint merging reduce repeated pen passes.
        seen = set()
        groups = []
        count, total = 0, 0.0
        for group_number, (owner, lines) in enumerate(collected.items()):
            clean = []
            for line in lines:
                coords = tuple(line.coords)
                key = min(coords, tuple(reversed(coords)))
                if key not in seen:
                    seen.add(key)
                    clean.append(line)
            merged = line_parts(line_merge(MultiLineString(clean))) if clean else []
            # A banded route keeps neighboring strokes together without changing geometry.
            merged.sort(
                key=lambda line: (
                    int(line.centroid.y / 3),
                    line.centroid.x * (-1 if int(line.centroid.y / 3) % 2 else 1),
                )
            )
            paths = []
            for line in merged:
                paths.append(f'<path d="{self._path(line.coords)}"/>')
                count += 1
                total += line.length
            safe = escape(owner)
            groups.append(
                f'<g id="{prefix}-object-{group_number}" inkscape:label="{safe}" data-structure="{safe}">'
                + "".join(paths)
                + "</g>"
            )
        self.stats[prefix] = {"paths": count, "length_mm": round(total, 1)}
        print(f"    {count:,} pen paths, {total / 1000:.1f} m of ink.", flush=True)
        frame = self._path([(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)])
        return (
            f'<g id="{prefix}" inkscape:groupmode="layer" inkscape:label="{escape(view.title)}">'
            + "".join(groups)
            + f'<path d="{frame}"/></g>'
        )

    def _text(self, text, x, y, height, align="left"):
        return "".join(
            f'<path d="{self._path(points)}"/>'
            for points in stroke_text(text, x, y, height, align=align)
        )

    def _document(self, width, height, body):
        return f'''<?xml version="1.0" encoding="UTF-8"?>
<svg {SVG_HEADER} width="{width}mm" height="{height}mm" viewBox="0 0 {width} {height}" fill="none" stroke="#000000" stroke-width="{self.pen_width}" stroke-linecap="round" stroke-linejoin="round">
<title>Stalingrad — visible lines for pen plotting</title>
<desc>Black single-pen paths only. Hidden segments removed in 3D; clipping and reflections baked into paths. Labels are single-stroke vectors. Approximate reconstruction from six photographs.</desc>
{body}
</svg>'''

    def sheet(self, path: Path, views=VIEWS, *, portrait=False):
        if len(views) != 4:
            raise ValueError("The proof sheet requires exactly four views")
        width, height = (210, 297) if portrait else (297, 210)
        margin, gap, top, bottom = 10, 7, 29, 13
        w = (width - margin * 2 - gap) / 2
        h = (height - top - bottom - gap) / 2 - 7
        body = self._text("STALINGRAD", 10, 8, 7)
        body += self._text("LA ROTONDE / LE BASSIN / LE METRO AERIEN / LES ARBRES", 10, 21, 2)
        body += self._text("QUATRE REGARDS", width - 10, 10, 2.2, "right")
        for i, view in enumerate(views):
            x = margin + (i % 2) * (w + gap)
            y = top + (i // 2) * (h + gap + 7)
            body += self._view(view, (x, y, w, h), f"view-{i + 1:02d}")
            body += self._text(f"{i + 1:02d} / {view.title}", x, y + h + 2, 2.3)
            body += self._text(view.note, x, y + h + 5.3, 1.8)
        body += self._text("ETUDE I / PLACE DE LA BATAILLE-DE-STALINGRAD", 10, height - 7, 1.8)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self._document(width, height, body), encoding="utf-8")

    def single(self, path: Path, view: View, *, width=297, height=210):
        body = self._text("STALINGRAD / " + view.title, 8, 6, 3.5)
        body += self._view(view, Page(width, height).drawing_rect, "view-01")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self._document(width, height, body), encoding="utf-8")
