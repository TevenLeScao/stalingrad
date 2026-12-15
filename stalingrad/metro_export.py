"""Validate and publish one complete SVG, preview and set of scene reports."""

import json
import math
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

from .geometry import Mesh
from .metro_rendering import SparseMetroRenderer
from .preview import render_preview
from .svg import parse_polyline_path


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


def export_scene(scene, output, *, preview_width=2200, name="three_body_metro_a4"):
    if not name or Path(name).name != name or name in (".", ".."):
        raise ValueError("Export name must be a nonempty filename stem")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    minimum = max(0.55, scene.options.pen_width * 1.8)
    renderer = SparseMetroRenderer(
        Mesh("ground"), scene.meshes, pen_width=scene.options.pen_width, min_fragment=minimum
    )
    with tempfile.TemporaryDirectory(dir=output, prefix=".render-") as directory:
        stage = Path(directory)
        svg = stage / f"{name}.svg"
        renderer.single(svg, scene.view, width=scene.page.width, height=scene.page.height)
        validate_plot(svg, min_fragment=minimum)
        preview = render_preview(svg, preview_width) if preview_width is not None else None
        statistics = dict(renderer.stats["view-01"], **scene.statistics())
        timings = dict(scene.timings, render_and_preview=time.perf_counter() - start)
        reports = dict(
            scene.reports,
            plot_statistics=statistics,
            render_report={"layout_cache_hit": scene.layout_cache_hit, "seconds": timings},
        )
        for name, report in reports.items():
            (stage / f"{name}.json").write_text(
                json.dumps(report, indent=2, allow_nan=False) + "\n"
            )
        for file in stage.iterdir():
            file.replace(output / file.name)
        # Remove only derived reports absent from the successful new export.
        for name in ("pillar_placement_report", "central_refinement_report"):
            if name not in reports:
                (output / f"{name}.json").unlink(missing_ok=True)
        if preview is None:
            (output / f"{name}.png").unlink(missing_ok=True)
    return output / svg.name, statistics
