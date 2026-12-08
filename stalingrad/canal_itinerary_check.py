"""Publish a numbered check using the exact projection of the canal drawing."""

import math
import xml.etree.ElementTree as ET
from pathlib import Path

from shapely import STRtree
from shapely.geometry import LineString, box

from .canal_detail_sheet import path_string
from .canal_export import export_canal
from .canal_itinerary import ITINERARY
from .metro_export import validate_plot
from .preview import render_preview
from .projection import Projection
from .stroke_font import stroke_text
from .svg import parse_polyline_path

LABEL_OFFSETS = (
    (-8, -8),
    (-10, -5),
    (10, -5),
    (11, 4),
    (8, -8),
    (10, 5),
    (10, 10),
    (-10, 7),
    (-11, 4),
    (-14, -4),
    (-6, -9),
    (-11, -9),
)


def export_fixed_itinerary(scene, output, *, preview_width=2200):
    source, stats = export_canal(scene, output, preview_width=preview_width)
    root = ET.parse(source).getroot()
    ink = STRtree(
        [
            LineString(parse_polyline_path(node.attrib["d"]))
            for node in root.iter()
            if "d" in node.attrib
        ]
    )
    occupied_labels = []
    namespace = "http://www.w3.org/2000/svg"
    ET.register_namespace("", namespace)
    projection = Projection(scene.view.camera, **stats["projection"])
    labels = ET.SubElement(root, f"{{{namespace}}}g", {"id": "crossing-numbers"})
    for stop, (dx, dy) in zip(ITINERARY, LABEL_OFFSETS):
        origin = scene.canal.path.frame(stop.phase * scene.canal.path.length).origin
        x, y = projection.to_page(*scene.view.camera.project(origin)[:2])
        candidates = [(dx, dy)] + [
            (radius * math.cos(angle * math.tau / 32), radius * math.sin(angle * math.tau / 32))
            for radius in (8, 10, 12, 14, 16, 20, 24, 28, 32, 40)
            for angle in range(32)
        ]
        candidates.sort(key=lambda p: math.dist(p, (dx, dy)))
        width = len(str(stop.number)) * 4 * (2 / 3 + 0.25) - 1
        for ox, oy in candidates:
            bounds = box(
                x + ox - width / 2 - 0.7, y + oy - 2.7, x + ox + width / 2 + 0.7, y + oy + 2.7
            )
            if (
                box(9, 18, 288, 195).contains(bounds)
                and not len(ink.query(bounds, predicate="intersects"))
                and not any(bounds.intersects(other) for other in occupied_labels)
            ):
                dx, dy = ox, oy
                occupied_labels.append(bounds)
                break
        lx, ly = x + dx, y + dy
        ET.SubElement(
            labels,
            f"{{{namespace}}}path",
            {"d": path_string([(x, y), (lx, ly)])},
        )
        for points in stroke_text(str(stop.number), lx, ly - 2, 4, align="center"):
            ET.SubElement(labels, f"{{{namespace}}}path", {"d": path_string(points)})
    destination = Path(output) / "clockwise_itinerary_check.svg"
    ET.ElementTree(root).write(destination, encoding="utf-8", xml_declaration=True)
    validate_plot(destination)
    if preview_width is not None:
        render_preview(destination, preview_width)
    else:
        destination.with_suffix(".png").unlink(missing_ok=True)
    return source, stats
