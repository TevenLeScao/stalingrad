"""Decorate a reusable canal ribbon with the accepted square components."""

import copy
from dataclasses import dataclass

import numpy as np

from .canal_details import (
    Barge,
    BathingPools,
    Chart,
    LockChamber,
    RotondeHeadPools,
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
    water_lean=0.25,
    lock_lean=0.4,
    base=None,
):
    if base is None:
        canal = CanalRibbon(path).build()
    else:
        if base.features:
            raise ValueError("A reusable canal ribbon must not contain decoration")
        canal = copy.deepcopy(base)
        canal.path = path
    if layout:
        head, swim, anchor = layout.head, layout.swim, layout.anchor
        scale = layout.head_scale
        side = layout.head_side
        shift = side * (path.width_at(head) / 2 + 0.25 - 5.1 * scale)
        RotondeHeadPools().build(
            canal,
            Chart(path, head, side=side, rigid=True, scale=scale, shift=shift),
        )
        BathingPools().build(canal, Chart(path, swim, height_lean=water_lean))
        for station in lock_stations:
            LockChamber().build(canal, Chart(path, station, height_lean=lock_lean))
        Barge().build(canal, Chart(path, anchor, rigid=True, height_lean=water_lean))
        reserved = [(head, 20), (swim, 18), (anchor, 9)]
        reserved.extend((s, 10) for s in lock_stations)
        furniture = [
            s
            for s in np.arange(0, path.length, 17)
            if all(
                abs((s - a + path.length / 2) % path.length - path.length / 2) > r
                for a, r in reserved
            )
        ]
        add_quay_furniture(canal, path, furniture)
    return canal
