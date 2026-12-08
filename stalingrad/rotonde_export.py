"""Validated plotting exports for the Rotonde composition."""

import json
import xml.etree.ElementTree as ET
from pathlib import Path
from time import perf_counter

from .geometry import Mesh
from .plotter import PlotterRenderer
from .preview import render_preview
from .rotonde_composition import compose_rotondes, path_markup
from .rotonde_views import CAMERAS, project_rotonde
from .svg import parse_polyline_path


def validate_plot_document(document):
    """Reject fills, raster data and display effects before publishing a plot."""
    import math

    root = ET.fromstring(document)
    if root.attrib.get("fill") != "none" or root.attrib.get("stroke") != "#000000":
        raise ValueError("Plotting SVG must use unfilled black strokes")
    prohibited = {
        "style",
        "opacity",
        "fill-opacity",
        "stroke-opacity",
        "clip-path",
        "mask",
        "filter",
        "stroke-dasharray",
    }
    allowed = {"svg", "g", "path", "title", "desc"}
    for element in root.iter():
        tag = element.tag.rsplit("}", 1)[-1]
        if (
            tag not in allowed
            or prohibited.intersection(element.attrib)
            or element.attrib.get("fill", "none") != "none"
            or element.attrib.get("stroke", "#000000") != "#000000"
        ):
            raise ValueError("Plotting SVG must contain only unfilled black vector paths")
        if tag == "path" and not all(
            math.isfinite(v) for point in parse_polyline_path(element.attrib["d"]) for v in point
        ):
            raise ValueError("Plot coordinates must be finite")
    return root


def export_rotondes(output, *, options=None, cache=None, preview=True, details=False):
    start = perf_counter()
    composition = compose_rotondes(options, cache=cache)
    document = composition.document()
    validate_plot_document(document)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    svg = output / "rotondes_a4.svg"
    svg.write_text(document)
    composition.timings["svg_export_s"] = perf_counter() - start - sum(composition.timings.values())
    start_preview = perf_counter()
    png = render_preview(svg, 2200) if preview else None
    composition.timings["png_preview_s"] = perf_counter() - start_preview
    if details:
        folder = output / "views"
        folder.mkdir(exist_ok=True)
        renderer = PlotterRenderer(Mesh("ground"), [], pen_width=composition.options.pen_width)
        for name in CAMERAS:
            view = project_rotonde(name, pen_width=composition.options.pen_width, cache=cache)
            path = folder / f"{name}.svg"
            path.write_text(renderer._document(150, 138, path_markup(view.lines)))
            if preview:
                render_preview(path, 1200)
    report = {
        "timings_s": composition.timings,
        "cache_hits": composition.cache_hits,
        "total_s": perf_counter() - start,
        "preview_generated": png is not None,
    }
    (output / "layout.json").write_text(json.dumps(composition.layout, indent=2) + "\n")
    (output / "render_report.json").write_text(json.dumps(report, indent=2) + "\n")
    return svg, report
