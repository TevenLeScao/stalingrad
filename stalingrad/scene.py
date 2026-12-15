"""Compose trajectory sources with independently selected track styles.

The approved decorated canal uses braid_design.build_design. This module is
for other trajectories and combinations of tracks.
"""

import math
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from .canal_checks import audit_canal
from .canal_geometry import CanalMesh
from .geometry import Camera, Vec3
from .orbit_checks import audit_system
from .projection import Page
from .svg import View
from .tracks import TrackStyle, make_track
from .trajectories import TrajectorySource, load_trajectory

DEFAULT_VIEW = View("TRAJECTOIRES", Camera(90, 0, Vec3(0, 0, 0)))


@dataclass(frozen=True)
class DrawingOptions:
    width: float = 5.2
    pen_width: float = 0.3

    def __post_init__(self):
        if not all(math.isfinite(v) and v > 0 for v in (self.width, self.pen_width)):
            raise ValueError("Track and pen widths must be positive and finite")


@dataclass
class TrackScene:
    railways: list
    crossings: list
    meshes: list
    styles: tuple[TrackStyle, ...]
    trajectory: TrajectorySource
    options: DrawingOptions
    view: View
    page: Page
    reports: dict
    timings: dict
    layout_cache_hit: bool = False

    def statistics(self):
        return {
            "trajectory": self.trajectory.metadata,
            "track_styles": [
                {"type": type(style).__name__, "options": asdict(style)}
                if hasattr(style, "__dataclass_fields__")
                else {"type": type(style).__name__}
                for style in self.styles
            ],
            "orbits": len(self.railways),
            "width_mm": self.page.width,
            "height_mm": self.page.height,
        }


def build_track_scene(
    trajectory: TrajectorySource | str | Path = "nc1",
    tracks: tuple[TrackStyle | str, ...] = ("metro", "canal", "metro"),
    *,
    options=DrawingOptions(),
    view=DEFAULT_VIEW,
    page=Page(),
):
    source = load_trajectory(trajectory) if isinstance(trajectory, (str, Path)) else trajectory
    styles = tuple(make_track(style) if isinstance(style, str) else style for style in tracks)
    started = time.perf_counter()
    railways, crossings = source.build(options.width)
    if len(styles) != len(railways):
        raise ValueError("Choose exactly one track style for each trajectory body")
    loaded = time.perf_counter()
    meshes = []
    for number, (path, style) in enumerate(zip(railways, styles), 1):
        built = style.build(path, number)
        if not built or not any(mesh.primitives for mesh in built):
            raise ValueError(f"Track builder {number} produced no drawing geometry")
        for mesh in built:
            mesh.railway_index = path.index
        meshes.extend(built)
    if not meshes or not any(mesh.primitives for mesh in meshes):
        raise ValueError("Track builders produced no drawing geometry")
    assembled = time.perf_counter()
    reports = {
        "invariant_report": audit_system(
            railways,
            meshes,
            anchor_targets=source.anchor_targets(),
            require_weaving=source.requires_weaving,
        )
    }
    reports["canal_geometry_reports"] = [
        audit_canal(mesh, view.camera) for mesh in meshes if isinstance(mesh, CanalMesh)
    ]
    reports["trajectory_report"] = source.metadata
    timings = {
        "trajectory": loaded - started,
        "assembly": assembled - loaded,
        "audit": time.perf_counter() - assembled,
    }
    return TrackScene(
        railways, crossings, meshes, styles, source, options, view, page, reports, timings
    )
