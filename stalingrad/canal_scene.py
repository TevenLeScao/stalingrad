"""Decorate a reusable canal ribbon with the accepted square components."""

from dataclasses import dataclass

import numpy as np

from .canal_details import (
    Barge,
    BathingPools,
    Chart,
    LockChamber,
    add_quay_furniture,
)
from .canal_geometry import CanalRibbon
from .svg import View


@dataclass
class CanalScene:
    reference: object
    canal: object
    meshes: list
    view: View
    page: object
    options: object
    reports: dict
    water_track: int = 2


def assemble_canal(
    path,
    layout,
    *,
    lock_stations=(),
    level_lock_stations=(),
    water_lean=0.25,
    lock_lean=0.4,
    boat_scale=1.0,
    boat_outside=False,
    boat_phase=None,
    boat_from_below=False,
):
    canal = CanalRibbon(path).build()
    if layout:
        swim, anchor = layout.swim, layout.anchor
        if boat_phase is not None:
            anchor = boat_phase * path.length
        for face in getattr(path, "face_signs", (1,)):
            BathingPools().build(canal, Chart(path, swim, height_lean=water_lean, face=face))
            for station in lock_stations:
                LockChamber().build(
                    canal,
                    Chart(
                        path,
                        station,
                        height_lean=lock_lean,
                        face=face,
                        centered_height=True,
                        level_height=station in level_lock_stations,
                    ),
                )
            if not boat_from_below or face == 1:
                boat_frame = (
                    layout.exterior_boat_frame(
                        path, boat_scale, station=anchor, from_below=boat_from_below
                    )
                    if boat_outside
                    else None
                )
                boat_normal = (boat_frame or path.frame(anchor)).normal
                boat_face = (-1 if boat_normal.y > 0 else 1) if boat_from_below else face
                boat_chart = Chart(
                    path,
                    anchor,
                    rigid=True,
                    height_lean=water_lean,
                    face=boat_face,
                    scale=boat_scale,
                    rigid_frame=boat_frame,
                )
                Barge().build(canal, boat_chart, from_below=boat_from_below)
                if boat_outside:
                    from .canal_geometry import add_line

                    toward_quay = path.frame(anchor).origin - boat_frame.origin
                    dock_side = -1 if path.frame(anchor).across.dot(toward_quay) > 0 else 1
                    mooring_side = 1 if toward_quay.dot(boat_frame.across) > 0 else -1
                    for x in (-4.5, 4.0):
                        rope = add_line(
                            canal,
                            f"{canal.owner} / barge quay mooring lines",
                            [
                                boat_chart.point(x, mooring_side * 1.4, 1.4),
                                path.point(
                                    anchor,
                                    dock_side * path.width_at(anchor) / 2,
                                    face * path.style.quay_height,
                                ),
                            ],
                        )
                        if not boat_from_below:
                            rope.surface_facing = (boat_frame.normal * face,) * 2
        reserved = [(swim, 18), (anchor, 9 * boat_scale)]
        reserved.extend((s, 10) for s in lock_stations)
        furniture = [
            s
            for s in np.arange(0, path.length, 17)
            if all(
                abs((s - a + path.length / 2) % path.length - path.length / 2) > r
                for a, r in reserved
            )
        ]
        for face in getattr(path, "face_signs", (1,)):
            add_quay_furniture(canal, path, furniture, face=face)
    return canal
