"""Publish a numbered check using the exact projection of the canal drawing."""

import json
import math
import time
import xml.etree.ElementTree as ET
from dataclasses import asdict
from pathlib import Path

from shapely import STRtree
from shapely.geometry import LineString, box

from .canal_detail_sheet import make_detail_sheet, path_string
from .canal_export import export_canal
from .canal_output_cache import (
    bundle_cache,
    output_files,
    output_key,
    restore_bundle,
    runtime_report,
)
from .canal_rules import ORIGINAL_CROSSINGS
from .metro_export import validate_plot
from .preview import render_preview
from .projection import Projection
from .render_rules import ORIGINAL_INK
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


def make_crossing_pair_sheet(scene, source, output, stats, preview_width):
    """Compare the two requested opposite pairs at matching magnifications."""
    projection = Projection(scene.view.camera, **stats["projection"])
    path = scene.canal.path
    crops = []
    stops = {s.number: s for s in getattr(path, "crossing_rules", ORIGINAL_CROSSINGS).stops}
    for pair in ((2, 8), (4, 10)):
        if any(number not in stops for number in pair):
            continue
        bounds = []
        for number in pair:
            stop = stops[number]
            points = []
            for index in range(65):
                station = (stop.start + (stop.end - stop.start) * index / 64) * path.length
                for side in (-1, 1):
                    point = path.point(station, side * path.width_at(station) / 2)
                    points.append(projection.to_page(*scene.view.camera.project(point)[:2]))
            padding = projection.scale * 7
            bounds.append(
                (
                    min(p[0] for p in points) - padding,
                    min(p[1] for p in points) - padding,
                    max(p[0] for p in points) + padding,
                    max(p[1] for p in points) + padding,
                )
            )
        width = max(b[2] - b[0] for b in bounds)
        height = max(b[3] - b[1] for b in bounds)
        for number, (x0, y0, x1, y1) in zip(pair, bounds):
            x, y = (x0 + x1) / 2, (y0 + y1) / 2
            crops.append(
                (
                    f"CROSSING {number}",
                    (x - width / 2, y - height / 2, x + width / 2, y + height / 2),
                )
            )
    if not crops:
        return
    make_detail_sheet(
        source,
        Path(output) / "crossing_pairs_a4.svg",
        preview_width=preview_width,
        crops=crops,
        heading="STALINGRAD / CROSSINGS 2-8 AND 4-10",
    )


def export_fixed_itinerary(scene, output, *, preview_width=2200, ink=ORIGINAL_INK):
    started = time.perf_counter()
    cache = bundle_cache(scene)
    key = (
        output_key(scene, "full", {"preview": preview_width, "ink": asdict(ink)}) if cache else None
    )
    cached = cache.load(key) if cache else None
    report = scene.reports.get("iteration_report", {})
    if cached is not None:
        restore_bundle(cached, output)
        validate_plot(Path(output) / "canal_braid_a4.svg")
        report["full_export_cache_hit"] = True
        report["render_cache_hit"] = True
        report["derived_seconds"] = {"restore": time.perf_counter() - started}
        runtime_report(scene, output)
        return Path(output) / "canal_braid_a4.svg", json.loads(
            (Path(output) / "plot_statistics.json").read_text()
        )
    report["full_export_cache_hit"] = False
    source, stats = export_canal(scene, output, preview_width=preview_width, ink=ink)
    main_finished = time.perf_counter()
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
    for stop, (dx, dy) in zip(
        getattr(scene.canal.path, "crossing_rules", ORIGINAL_CROSSINGS).stops, LABEL_OFFSETS
    ):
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
    make_crossing_pair_sheet(scene, source, output, stats, preview_width)
    numbering_finished = time.perf_counter()
    spans = getattr(scene.canal.path.profile, "twist_spans", ())
    if spans:
        crops = []
        path = scene.canal.path
        for number, (start, end) in enumerate(spans, 1):
            points = []
            for index in range(129):
                station = (start + (end - start) * index / 128) * path.length
                frame = path.frame(station)
                for side in (-1, 1):
                    for height in (-path.style.quay_height, path.style.quay_height):
                        point = frame.point(side * path.width_at(station) / 2, height)
                        points.append(projection.to_page(*scene.view.camera.project(point)[:2]))
            bounds = (
                min(p[0] for p in points) - 3,
                min(p[1] for p in points) - 3,
                max(p[0] for p in points) + 3,
                max(p[1] for p in points) + 3,
            )
            crops.append(
                (
                    f"{number} / {path.profile.twist_degrees:.0f} DEGREE TWIST - MATCHING FACES",
                    bounds,
                )
            )
        make_detail_sheet(
            source,
            Path(output) / "canal_twists_a4.svg",
            preview_width=preview_width,
            crops=crops,
            heading=(
                "STALINGRAD / TWO BROAD HALF TURNS"
                if len(spans) == 2
                else f"STALINGRAD / {len(spans)} MATCHED HALF TURNS"
            ),
        )
    else:
        for name in ("canal_twists_a4.svg", "canal_twists_a4.png"):
            (Path(output) / name).unlink(missing_ok=True)
    report["derived_seconds"] = {
        "numbered_check_and_png": numbering_finished - main_finished,
        "twist_sheet_and_png": time.perf_counter() - numbering_finished,
    }
    if cache:
        cache.save(key, output_files(scene, output, derived=True))
    runtime_report(scene, output)
    return source, stats
