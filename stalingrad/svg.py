"""Native SVG output: vector faces, clipping, named Inkscape groups, no raster.

Convex facets are back-face culled and painted in camera-depth order. Coplanar
decoration is attached to its parent surface. This is a drawing renderer, not
a survey / exact solid-model hidden-surface engine; intersecting custom meshes
may need subdivision, as do the long viaduct and quay meshes supplied here.
"""

from __future__ import annotations

import math
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from html import escape
from pathlib import Path

from . import palette as P
from .geometry import Camera, Mesh, Primitive, Vec3

SVG_HEADER = 'xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape"'
LIGHT = Vec3(-0.4, -0.5, 0.8).unit()


def tint(color: str, factor: float) -> str:
    rgb = [int(color[i : i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{min(255, max(0, round(n * factor))):02x}" for n in rgb)


def visible(p: Primitive, camera: Camera) -> bool:
    return (
        p.fill is None or p.two_sided or p.normal is None or p.normal.dot(camera.direction) > 1e-6
    )


def num(n: float) -> str:
    return f"{n:.3f}".rstrip("0").rstrip(".") or "0"


@dataclass(frozen=True)
class View:
    title: str
    camera: Camera
    note: str = ""
    cutaway_context: bool = False


VIEWS = (
    View("DEPUIS LE BASSIN", Camera(90, 14), "Canal et reflets"),
    View("DERRIÈRE LE VIADUC", Camera(-84, 26), "Charpente de fer et rame de la ligne 2", True),
    View("LA PLACE VUE DU CIEL", Camera(38, 63), "Courbes des voies et quais"),
    View("LE MÉTRO EN DIAGONALE", Camera(158, 31), "Courbe des rails et supports"),
)


class SvgRenderer:
    def __init__(
        self,
        ground: Mesh,
        meshes: list[Mesh],
        *,
        reflections: list[Mesh] | None = None,
        water: tuple[Vec3, ...] | None = None,
        shadows: Mesh | None = None,
        monochrome: bool = False,
    ):
        self.ground = ground
        self.meshes = meshes
        self.primitives = [p for mesh in meshes for p in mesh.primitives]
        self.reflections = [p for mesh in (reflections or []) for p in mesh.primitives]
        self.water = water
        self.shadows = shadows
        self.monochrome = monochrome

    def _shape(
        self, p: Primitive, camera: Camera, *, reflection: bool = False, water_level: float = -0.65
    ) -> str:
        points = []
        for point in p.points:
            if reflection:
                point = Vec3(point.x, point.y, 2 * water_level - point.z)
            x, y, _ = camera.project(point)
            if reflection:
                x += 0.38 * math.sin(y * 1.15) + 0.12 * math.sin(y * 3.6)
            points.append(f"{num(x)},{num(y)}")
        fill = p.fill
        if fill:
            if self.monochrome:
                fill = P.PAPER if p.fill not in (P.RECESS, P.GLASS) else "#666960"
            elif p.shade and p.normal:
                fill = tint(fill, 0.82 + 0.22 * max(0, p.normal.dot(LIGHT)))
        stroke = p.stroke
        if self.monochrome and fill and not stroke:
            stroke = "#66695c"
        if reflection:
            stroke = None
        attrs = f'points="{" ".join(points)}"'
        attrs += f' fill="{fill or "none"}"'
        attrs += f' stroke="{stroke or "none"}"'
        if stroke:
            attrs += f' stroke-width="{num(p.width)}"'
        if p.opacity != 1:
            attrs += f' opacity="{num(p.opacity)}"'
        tag = "polygon" if fill else "polyline"
        result = f"<{tag} {attrs}/>"
        for detail in p.details:
            result += self._shape(detail, camera, reflection=reflection, water_level=water_level)
        return result

    def _geometry(
        self,
        primitives: list[Primitive],
        camera: Camera,
        prefix: str,
        *,
        reflection: bool = False,
        sort: bool = True,
    ) -> str:
        items = [p for p in primitives if visible(p, camera) or reflection]
        if reflection:
            # Reflect the normal too: the virtual roof faces down into the water.
            items = [
                p
                for p in items
                if p.fill is None
                or p.two_sided
                or p.normal is None
                or Vec3(p.normal.x, p.normal.y, -p.normal.z).dot(camera.direction) > 0
            ]
        if sort:

            def depth(p):
                center = p.center
                if reflection:
                    level = self.water[0].z if self.water else -0.65
                    center = Vec3(center.x, center.y, 2 * level - center.z)
                return camera.project(center)[2] + p.bias

            items.sort(key=depth)
        output = []
        owner = None
        part = 0
        for p in items:
            if p.owner != owner:
                if owner is not None:
                    output.append("</g>")
                owner = p.owner
                part += 1
                safe = re.sub(r"[^A-Za-z0-9_-]", "-", owner)
                output.append(
                    f'<g id="{prefix}-{safe}-{part}" inkscape:label="{escape(owner)}" data-structure="{escape(owner)}">'
                )
            output.append(
                self._shape(
                    p,
                    camera,
                    reflection=reflection,
                    water_level=self.water[0].z if self.water else -0.65,
                )
            )
        if owner is not None:
            output.append("</g>")
        return "\n".join(output)

    def _view(self, view: View, rect: tuple[float, float, float, float], prefix: str) -> str:
        x, y, w, h = rect
        camera = view.camera
        primitives = self.primitives
        allpoints = [
            camera.project(point) for p in self.ground.primitives + primitives for point in p.points
        ]
        minx, maxx = min(p[0] for p in allpoints), max(p[0] for p in allpoints)
        miny, maxy = min(p[1] for p in allpoints), max(p[1] for p in allpoints)
        scale = min((w - 5) / (maxx - minx), (h - 5) / (maxy - miny))
        ox = x + w / 2 - (maxx + minx) * scale / 2
        oy = y + h / 2 - (maxy + miny) * scale / 2
        transform = f"translate({num(ox)} {num(oy)}) scale({num(scale)})"
        out = [
            f'<g id="{prefix}" inkscape:groupmode="layer" inkscape:label="{escape(view.title)}">',
            f'<defs><clipPath id="{prefix}-panel"><rect x="{x}" y="{y}" width="{w}" height="{h}"/></clipPath></defs>',
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#eeecdf"/>',
            f'<g clip-path="url(#{prefix}-panel)"><g transform="{transform}" stroke-linejoin="round" stroke-linecap="round">',
            f'<g inkscape:label="Sol et bassin">{self._geometry(self.ground.primitives, camera, prefix + "-ground", sort=False)}</g>',
        ]
        if self.shadows:
            out.append(
                f'<g inkscape:label="Ombres">{self._geometry(self.shadows.primitives, camera, prefix + "-shadow", sort=False)}</g>'
            )
        if self.water:
            pts = " ".join(
                f"{num(camera.project(p)[0])},{num(camera.project(p)[1])}" for p in self.water
            )
            projected = [camera.project(p) for p in self.water]
            wx0, wx1 = min(p[0] for p in projected), max(p[0] for p in projected)
            wy0, wy1 = min(p[1] for p in projected), max(p[1] for p in projected)
            out.append(
                f'<defs><clipPath id="{prefix}-water"><polygon points="{pts}"/></clipPath></defs>'
            )
            out.append(f'<g clip-path="url(#{prefix}-water)" inkscape:label="Reflets et rides">')
            out.append(
                '<g opacity=".34">'
                + self._geometry(self.reflections, camera, prefix + "-reflection", reflection=True)
                + "</g>"
            )
            # Screen-horizontal broken strokes turn the virtual image into water.
            yy = wy0
            row = 0
            while yy < wy1:
                segments = []
                cursor = wx0 + (row % 5) * 0.53
                while cursor < wx1:
                    length = 2.5 + (row % 7) * 0.8
                    segments.append(f"M {num(cursor)} {num(yy)} h {num(length)}")
                    cursor += length + 1.1 + (row % 3) * 0.6
                col = "#afbaa0" if row % 3 else "#324f49"
                out.append(
                    f'<path d="{" ".join(segments)}" fill="none" stroke="{col}" stroke-width=".10" opacity=".43"/>'
                )
                yy += 0.72
                row += 1
            out.append("</g>")
        out.append(
            f'<g inkscape:label="Structures">{self._geometry(primitives, camera, prefix + "-world")}</g>'
        )
        out.append("</g></g>")
        out.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="none" stroke="#aaa98f" stroke-width=".16"/>'
        )
        out.append("</g>")
        return "\n".join(out)

    @staticmethod
    def _document(width: float, height: float, body: str) -> str:
        return f'''<?xml version="1.0" encoding="UTF-8"?>
<svg {SVG_HEADER} width="{width}mm" height="{height}mm" viewBox="0 0 {width} {height}">
<title>Stalingrad — trajectoires, canal et métro aérien</title>
<desc>Procedural vector reconstruction based on six supplied photographs. Approximate geometry, four cameras. Every mark is editable SVG.</desc>
<rect width="{width}" height="{height}" fill="{P.PAPER}"/>
{body}
</svg>'''

    def sheet(self, path: Path, views: tuple[View, ...] = VIEWS, *, portrait: bool = False) -> None:
        if len(views) != 4:
            raise ValueError("The proof sheet requires exactly four views")
        width, height = (210, 297) if portrait else (297, 210)
        margin, gap, top, bottom = 10, 7, 29, 13
        w = (width - margin * 2 - gap) / 2
        h = (height - top - bottom - gap) / 2 - 7
        out = [
            f'<text x="10" y="15" fill="{P.INK}" font-family="Georgia,serif" font-size="7.5" letter-spacing="1.25">STALINGRAD</text>',
            '<text x="10" y="22" fill="#737964" font-family="sans-serif" font-size="2.4" letter-spacing=".45">LA ROTONDE  /  LE BASSIN  /  LE MÉTRO AÉRIEN  /  LES ARBRES</text>',
            f'<text x="{width - 10}" y="15" text-anchor="end" fill="#737964" font-family="Georgia,serif" font-size="3.4">Quatre regards sur une même place</text>',
        ]
        for i, view in enumerate(views):
            x = margin + (i % 2) * (w + gap)
            y = top + (i // 2) * (h + gap + 7)
            out.append(self._view(view, (x, y, w, h), f"view-{i + 1:02d}"))
            out.append(
                f'<text x="{num(x)}" y="{num(y + h + 4)}" fill="{P.INK}" font-family="sans-serif" font-size="2.4" letter-spacing=".3">{i + 1:02d} / {escape(view.title)}</text>'
            )
            out.append(
                f'<text x="{num(x)}" y="{num(y + h + 7)}" fill="#737964" font-family="Georgia,serif" font-size="2.1">{escape(view.note)}</text>'
            )
        out.append(
            f'<text x="10" y="{height - 5}" fill="#737964" font-family="sans-serif" font-size="2.1" letter-spacing=".2">ÉTUDE I — PARIS, PLACE DE LA BATAILLE-DE-STALINGRAD</text>'
        )
        out.append(
            f'<text x="{width - 10}" y="{height - 5}" text-anchor="end" fill="#737964" font-family="sans-serif" font-size="2.1">2026</text>'
        )
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self._document(width, height, "\n".join(out)), encoding="utf-8")

    def single(self, path: Path, view: View, *, width: float = 297, height: float = 210) -> None:
        body = self._view(view, (8, 17, width - 16, height - 31), "view-01")
        body += f'<text x="8" y="10" fill="{P.INK}" font-family="Georgia,serif" font-size="4">STALINGRAD / {escape(view.title)}</text>'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self._document(width, height, body), encoding="utf-8")


def parse_polyline_path(data: str) -> list[tuple[float, float]]:
    """Read the absolute M/L paths written by the plotter."""
    commands = set(re.findall(r"[A-DF-Za-df-z]", data))
    if not commands <= {"M", "L"}:
        raise ValueError("Expected an absolute M/L polyline path")
    values = [float(n) for n in re.findall(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?", data)]
    if len(values) < 4 or len(values) % 2:
        raise ValueError("A polyline needs at least two complete points")
    return list(zip(values[::2], values[1::2]))


def validate_plot(path, *, min_fragment=0.55):
    root = ET.parse(path).getroot()
    if root.attrib.get("fill") != "none" or root.attrib.get("stroke") != "#000000":
        raise ValueError("Plotting SVGs must use unfilled black strokes")
    if (
        not math.isfinite(float(root.attrib["stroke-width"]))
        or float(root.attrib["stroke-width"]) <= 0
    ):
        raise ValueError("Plotting SVGs need a positive finite pen width")
    identifiers = set()
    for node in root.iter():
        if node.tag.split("}")[-1] not in {"svg", "g", "path", "title", "desc"}:
            raise ValueError("Plotting SVGs can only contain groups and vector paths")
        if any(key in node.attrib for key in ("mask", "opacity", "clip-path")):
            raise ValueError("Visibility must be baked into the path coordinates")
        if (
            node.attrib.get("fill", "none") != "none"
            or node.attrib.get("stroke", "#000000") != "#000000"
        ):
            raise ValueError("A plotting element overrides the black unfilled style")
        identifier = node.attrib.get("id")
        if identifier is not None:
            if identifier in identifiers:
                raise ValueError("SVG layer identifiers must be unique")
            identifiers.add(identifier)
        if "d" in node.attrib:
            if not all(
                math.isfinite(v) for point in parse_polyline_path(node.attrib["d"]) for v in point
            ):
                raise ValueError("An SVG path contains non-finite coordinates")
        if "data-structure" in node.attrib:
            for child in node:
                points = parse_polyline_path(child.attrib["d"])
                length = sum(math.dist(a, b) for a, b in zip(points, points[1:]))
                if length < min_fragment - 0.002:
                    raise ValueError("An engineering stroke is too short for the chosen pen")
    return root
