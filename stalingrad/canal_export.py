"""Stage and audit a complete native canal/metro pen drawing before publishing."""

import json
import tempfile
import time
from dataclasses import asdict
from pathlib import Path

from .bridge_layers import WholeBridgeVisibility, audit_whole_bridge_layers
from .canal_checks import audit_visible_banks
from .canal_detail_sheet import make_detail_sheet
from .canal_output_cache import (
    bundle_cache,
    output_files,
    output_key,
    restore_bundle,
    runtime_report,
)
from .geometry import Mesh
from .metro_export import validate_plot
from .metro_rendering import SparseMetroRenderer
from .plot_order import write_plot_order
from .preview import render_preview
from .projection import Projection
from .render_rules import ORIGINAL_INK


def export_canal(scene, output, *, preview_width=2200, detail_sheet=True, ink=ORIGINAL_INK):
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
        output_key(
            scene, "main", {"preview": preview_width, "details": detail_sheet, "ink": asdict(ink)}
        )
        if cache
        else None
    )
    cached = cache.load(key) if cache else None
    report = scene.reports.get("iteration_report", {})
    if cached is not None:
        restore_bundle(cached, output)
        validate_plot(output / "canal_braid_a4.svg")
        report["render_cache_hit"] = True
        report["export_seconds"] = {"restore": time.perf_counter() - started}
        runtime_report(scene, output)
        return output / "canal_braid_a4.svg", json.loads(
            (output / "plot_statistics.json").read_text()
        )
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
        path = stage / "canal_braid_a4.svg"
        renderer.single(path, scene.view, width=scene.page.width, height=scene.page.height)
        mark("svg_visibility_and_cleanup")
        validate_plot(path, min_fragment=minimum)
        mark("svg_validation")
        coverage = audit_visible_banks(path, renderer, scene.view, scene.page, scene.canal, minimum)
        mark("visible_bank_check")
        plot_order = write_plot_order(path)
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
        for name, report in reports.items():
            (stage / (name + ".json")).write_text(
                json.dumps(report, indent=2, allow_nan=False) + "\n"
            )
        mark("reports_and_projection")
        if preview_width is not None:
            render_preview(path, preview_width)
        mark("main_png")
        if detail_sheet:
            make_detail_sheet(path, stage / "canal_details_a4.svg", preview_width=preview_width)
        mark("detail_sheet_and_png")
        for file in stage.iterdir():
            file.replace(output / file.name)
        if preview_width is None:
            for name in ("canal_braid_a4.png", "canal_details_a4.png"):
                (output / name).unlink(missing_ok=True)
        if not detail_sheet:
            for name in ("canal_details_a4.svg", "canal_details_a4.png"):
                (output / name).unlink(missing_ok=True)
    mark("publish")
    report = scene.reports.get("iteration_report", {})
    report["export_seconds"] = timings
    if cache:
        cache.save(key, output_files(scene, output))
    runtime_report(scene, output)
    return output / path.name, reports["plot_statistics"]
