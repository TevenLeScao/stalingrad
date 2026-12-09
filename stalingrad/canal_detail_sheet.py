"""Vector close-ups cropped from the exact published canal composition."""

import xml.etree.ElementTree as ET
from pathlib import Path

from shapely import STRtree
from shapely.geometry import LineString, box

from .metro_export import validate_plot
from .plotter import line_parts
from .preview import render_preview
from .stroke_font import stroke_text
from .svg import parse_polyline_path


def path_string(points):
    return "M " + " L ".join(f"{x:.3f},{y:.3f}" for x, y in points)


def make_detail_sheet(
    source, destination, preview_width=None, *, crops=None, heading="STALINGRAD / CANAL DETAILS"
):
    source, destination = Path(source), Path(destination)
    root = ET.parse(source).getroot()
    paths = [
        LineString(parse_polyline_path(node.attrib["d"]))
        for node in root.iter()
        if "d" in node.attrib
    ]
    tree = STRtree(paths)
    choices = (
        ("LOCK / FIRST DIAGONAL", ("lock chamber 1",)),
        ("LOCK / SECOND DIAGONAL", ("lock chamber 2",)),
        ("BARGE / HULL AND CABIN", ("barge",)),
        ("SWIMMERS / POOL LADDERS", ("swimmers", "pool ladders", "swimming pontoons")),
    )
    supplied_crops = crops
    crops = []
    for label, terms in choices:
        points = []
        for group in root.iter():
            owner = group.attrib.get("data-structure", "")
            if any(term in owner for term in terms):
                points.extend(
                    point
                    for child in group
                    if "d" in child.attrib
                    for point in parse_polyline_path(child.attrib["d"])
                )
        if points:
            x0, x1 = min(p[0] for p in points) - 2, max(p[0] for p in points) + 2
            y0, y1 = min(p[1] for p in points) - 2, max(p[1] for p in points) + 2
            crops.append((label, (x0, y0, x1, y1)))
    if supplied_crops is not None:
        crops = supplied_crops
    body = []

    def text(label, x, y, height):
        body.extend(
            f'<path d="{path_string(points)}"/>' for points in stroke_text(label, x, y, height)
        )

    text(heading, 10, 7, 4)
    for i, (label, bounds) in enumerate(crops):
        x, y = 10 + (i % 2) * 141, 23 + (i // 2) * 87
        width, height = 133, (155 if len(crops) == 2 else 75)
        x0, y0, x1, y1 = bounds
        factor = min((width - 4) / (x1 - x0), (height - 4) / (y1 - y0))
        ox = x + width / 2 - (x0 + x1) * factor / 2
        oy = y + height / 2 - (y0 + y1) * factor / 2
        clip = box(*bounds)
        body.append(f'<g id="detail-{i}" data-structure="{label}">')
        for index in sorted(tree.query(clip)):
            line = paths[int(index)]
            for part in line_parts(line.intersection(clip)):
                if part.length * factor >= 0.55:
                    pts = [(px * factor + ox, py * factor + oy) for px, py in part.coords]
                    body.append(f'<path d="{path_string(pts)}"/>')
        body.append("</g>")
        body.append(
            f'<path d="{path_string([(x, y), (x + width, y), (x + width, y + height), (x, y + height), (x, y)])}"/>'
        )
        text(label, x, y + height + 2, 2.1)
    svg = f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="297mm" height="210mm" viewBox="0 0 297 210" fill="none" stroke="#000000" stroke-width=".3" stroke-linecap="round" stroke-linejoin="round">
<title>Stalingrad — enlarged details from the canal braid</title>
{"".join(body)}</svg>"""
    destination.write_text(svg)
    validate_plot(destination)
    if preview_width is not None:
        render_preview(destination, preview_width)
    return destination
