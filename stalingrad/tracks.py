"""Track styles on RibbonPath: add a build(path, number) method and a factory."""

import math
from dataclasses import dataclass
from typing import Callable, Protocol

import numpy as np

from .canal_geometry import CanalPath, CanalRibbon, CanalStyle, surface_quad
from .geometry import Mesh
from .metro_ribbon import SparseMetroRibbon
from .metro_train import OrbitMetroTrain
from .ribbon_geometry import RibbonPath


class TrackStyle(Protocol):
    def build(self, path: RibbonPath, number: int) -> list[Mesh]: ...


@dataclass(frozen=True)
class MetroTrack:
    bay: float = 7.5
    supports: int = 5
    step: float = 0.6
    arches: bool = True
    trains: bool = True

    def __post_init__(self):
        if not all(math.isfinite(v) and v > 0 for v in (self.bay, self.step)):
            raise ValueError("Metro bay and step must be positive and finite")
        if not isinstance(self.supports, int) or self.supports < 0:
            raise ValueError("Support count must be a nonnegative integer")

    def build(self, path, number):
        anchor = path.station_at_parameter(path.snapshot_u)
        open_station = (
            anchor if self.trains and path.metro_side * path.frame(anchor).normal.y < 0 else None
        )
        track = SparseMetroRibbon(
            path,
            number,
            bay=self.bay,
            supports=self.supports,
            step=self.step,
            arches=self.arches,
            metro_side=path.metro_side,
            open_train_station=open_station,
        ).build()
        trains = (
            [OrbitMetroTrain(path, number, anchor, normal_side=path.metro_side).build()]
            if self.trains
            else []
        )
        return [track, *trains]


@dataclass(frozen=True)
class CanalTrack:
    style: CanalStyle = CanalStyle()

    def build(self, path, number):
        canal = CanalRibbon(CanalPath(path, self.style)).build()
        canal.railway_index = path.index
        return [canal]


@dataclass(frozen=True)
class PlainRibbonTrack:
    """Minimal extension example: two edges and a physical occlusion surface."""

    step: float = 0.6

    def __post_init__(self):
        if not math.isfinite(self.step) or self.step <= 0:
            raise ValueError("Ribbon step must be positive and finite")

    def build(self, path, number):
        mesh = Mesh(f"{number:02d} / PLAIN RIBBON")
        mesh.railway_index = path.index
        count = max(128, math.ceil(path.length / self.step))
        stations = np.linspace(0, path.length, count + 1)
        edges = [
            tuple(path.point(float(s), side * path.width_at(s) / 2) for s in stations)
            for side in (-1, 1)
        ]
        for index in range(count):
            surface_quad(
                mesh, (edges[0][index], edges[0][index + 1], edges[1][index + 1], edges[1][index])
            )
        for side, points in zip(("left", "right"), edges):
            primitive = mesh.line(points)
            primitive.owner = f"{mesh.owner} / {side} edge"
        return [mesh]


TRACK_TYPES: dict[str, Callable[..., TrackStyle]] = {
    "metro": MetroTrack,
    "canal": CanalTrack,
    "ribbon": PlainRibbonTrack,
}


def register_track_type(name: str, factory: Callable[..., TrackStyle]):
    if not name or name in TRACK_TYPES:
        raise ValueError(f"Track name is empty or already registered: {name!r}")
    TRACK_TYPES[name] = factory


def make_track(kind: str, **options) -> TrackStyle:
    if kind not in TRACK_TYPES:
        raise ValueError(f"Unknown track {kind!r}; choose from {', '.join(TRACK_TYPES)}")
    return TRACK_TYPES[kind](**options)
