"""Stage and audit a complete native canal/metro pen drawing before publishing."""

import json
import tempfile
from pathlib import Path

from .canal_checks import audit_visible_banks
from .canal_detail_sheet import make_detail_sheet
from .geometry import Mesh
from .metro_export import validate_plot
from .metro_rendering import SparseMetroRenderer
from .preview import render_preview
from .projection import Projection


def export_canal(scene, output, *, preview_width=2200, detail_sheet=True):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    minimum = max(0.55, scene.options.pen_width * 1.8)
    renderer = SparseMetroRenderer(
        Mesh("ground"), scene.meshes, pen_width=scene.options.pen_width, min_fragment=minimum
    )
    with tempfile.TemporaryDirectory(dir=output, prefix=".canal-render-") as directory:
        stage = Path(directory)
        path = stage / "canal_braid_a4.svg"
        renderer.single(path, scene.view, width=scene.page.width, height=scene.page.height)
        validate_plot(path, min_fragment=minimum)
        coverage = audit_visible_banks(path, renderer, scene.view, scene.page, scene.canal, minimum)
        projection = Projection.fit(renderer.primitives, scene.view.camera, scene.page.drawing_rect)
        reports = dict(
            scene.reports,
            canal_visible_bank_report=coverage,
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
        if preview_width is not None:
            render_preview(path, preview_width)
        if detail_sheet:
            make_detail_sheet(path, stage / "canal_details_a4.svg", preview_width=preview_width)
        for file in stage.iterdir():
            file.replace(output / file.name)
        if preview_width is None:
            for name in ("canal_braid_a4.png", "canal_details_a4.png"):
                (output / name).unlink(missing_ok=True)
        if not detail_sheet:
            for name in ("canal_details_a4.svg", "canal_details_a4.png"):
                (output / name).unlink(missing_ok=True)
    return output / path.name, reports["plot_statistics"]
