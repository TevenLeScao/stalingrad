"""Stage and audit a complete native canal/metro pen drawing before publishing."""

import json
import tempfile
import time
from dataclasses import asdict
from pathlib import Path

from .bridge_layers import WholeBridgeVisibility, audit_whole_bridge_layers
from .canal_checks import audit_visible_banks
from .geometry import Mesh
from .metro_rendering import SparseMetroRenderer
from .output_cache import (
    bundle_cache,
    output_files,
    output_key,
    restore_bundle,
)
from .plot_order import write_plot_order
from .preview import render_preview
from .projection import Projection
from .settings import BASELINE
from .svg import validate_plot


def export_scene(scene, output, *, preview_width=2200, ink=BASELINE.ink):
    scene.reference.crossing_outline = ink.crossing_outline
    scene.reference.paired_arches = ink.paired_arches
    started = time.perf_counter()
    gap = ink.crossing_gap
    if ink.crossing_occlusion == "whole_bridge":
        projection = Projection.fit(
            [p for m in scene.meshes for p in m.primitives],
            scene.view.camera,
            scene.page.drawing_rect,
        )
        gap = ink.effective_crossing_gap(scene.options.pen_width, projection.scale)
        visibility = audit_whole_bridge_layers(
            scene.reference,
            scene.view.camera,
            gap=gap,
            central_radius=ink.crossing_radius,
        )
        if not visibility["checks_passed"]:
            raise ValueError(f"Whole-bridge passage layers are not separated: {visibility}")
        visibility["stroke_aware_gap"] = gap
        scene.reports["whole_bridge_report"] = visibility
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    cache = bundle_cache(scene)
    key = (
        output_key(scene, "main", {"preview": preview_width, "ink": asdict(ink)}) if cache else None
    )
    cached = cache.load(key) if cache else None
    report = scene.reports.get("build", {})
    if cached is not None:
        restore_bundle(cached, output)
        validate_plot(output / "front_a.svg")
        report["render_cache_hit"] = True
        report["export_seconds"] = {"restore": time.perf_counter() - started}
        return output / "front_a.svg", json.loads((output / "report.json").read_text())[
            "plot_statistics"
        ]
    report["render_cache_hit"] = False
    timings = {}
    stamp = time.perf_counter()

    def mark(name):
        nonlocal stamp
        now = time.perf_counter()
        timings[name] = now - stamp
        stamp = now

    minimum = ink.fragment_threshold(scene.options.pen_width)
    renderer = SparseMetroRenderer(
        Mesh("ground"),
        scene.meshes,
        pen_width=scene.options.pen_width,
        min_fragment=minimum,
        simplify=ink.simplify,
        continuous=ink.continuous_rails,
        detail_min_fragment=ink.detail_minimum_fragment,
        bridge_visibility=WholeBridgeVisibility(
            scene.reference,
            scene.view.camera,
            gap=gap,
            central_radius=ink.crossing_radius,
        )
        if ink.crossing_occlusion == "whole_bridge"
        else None,
    )
    with tempfile.TemporaryDirectory(dir=output, prefix=".canal-render-") as directory:
        stage = Path(directory)
        path = stage / "front_a.svg"
        renderer.single(path, scene.view, width=scene.page.width, height=scene.page.height)
        mark("svg_visibility_and_cleanup")
        validate_plot(path, min_fragment=minimum)
        mark("svg_validation")
        coverage = audit_visible_banks(path, renderer, scene.view, scene.page, scene.canal, minimum)
        mark("visible_bank_check")
        plot_order = write_plot_order(path)
        path.with_name("plot_order_report.json").unlink(missing_ok=True)
        mark("plot_order")
        projection = Projection.fit(renderer.primitives, scene.view.camera, scene.page.drawing_rect)
        reports = dict(
            scene.reports,
            canal_visible_bank_report=coverage,
            plot_order_report=plot_order,
            plot_statistics=dict(
                renderer.stats["view-01"],
                metro_trains=2,
                canal_circuits=1,
                water_track=scene.water_track,
                pen_width_mm=scene.options.pen_width,
                width_mm=scene.page.width,
                height_mm=scene.page.height,
                landmarks=scene.canal.landmarks,
                projection={
                    "scale": projection.scale,
                    "offset_x": projection.offset_x,
                    "offset_y": projection.offset_y,
                },
            ),
        )
        (stage / "report.json").write_text(json.dumps(reports, indent=2, allow_nan=False) + "\n")
        (stage / "design.json").write_text(
            json.dumps(asdict(getattr(scene, "design", BASELINE)), indent=2, allow_nan=False) + "\n"
        )
        mark("reports_and_projection")
        if preview_width is not None:
            render_preview(path, preview_width)
        mark("main_png")
        for file in stage.iterdir():
            file.replace(output / file.name)
        if preview_width is None:
            (output / "front_a.png").unlink(missing_ok=True)
    mark("publish")
    report = scene.reports.get("build", {})
    report["export_seconds"] = timings
    if cache:
        cache.save(key, output_files(scene, output))
    return output / path.name, reports["plot_statistics"]
