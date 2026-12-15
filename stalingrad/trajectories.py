"""Closed trajectory sources, independent of track appearance.

NC.1 retains its traced guides and timed anchors. New sources use model (x, z)
coordinates, sampled for all three bodies at uniform times over one period.
"""

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Protocol

import numpy as np

from .geometry import Vec3
from .orbit_paths import OrbitRailway, catmull, lift_profiles, load_orbits, reference_crossings
from .three_body_phase import TimedThreeBodyOrbit, shared_snapshot


class TrajectorySource(Protocol):
    name: str
    requires_weaving: bool
    approved_refinement: bool

    @property
    def metadata(self) -> dict: ...

    def build(self, width: float, *, optimized: bool = True) -> tuple[list, list]: ...
    def anchor_targets(self) -> tuple[Vec3, ...] | None: ...


@dataclass(frozen=True)
class Nc1Trajectory:
    name: str = "nc1"
    requires_weaving: bool = True
    approved_refinement: bool = True

    @property
    def metadata(self):
        return dict(shared_snapshot(), name=self.name)

    def build(self, width=5.2, *, optimized=True):
        return load_orbits(width, optimized=optimized)

    def anchor_targets(self):
        # The existing audit checks the independent timed binary, not the trace.
        return None


@dataclass(frozen=True)
class SampledTrajectory:
    name: str
    curves: tuple[np.ndarray, ...]
    phase: float = 0.0
    period: float = 1.0
    source_url: str = ""
    normal_sides: tuple[int, ...] = (1, 1, 1)
    depths: tuple[np.ndarray, ...] | None = None
    requires_weaving: bool = False
    approved_refinement: bool = False

    def __post_init__(self):
        if not self.name or not math.isfinite(self.phase) or not 0 <= self.phase < 1:
            raise ValueError("A trajectory needs a name and phase in [0, 1)")
        if not math.isfinite(self.period) or self.period <= 0:
            raise ValueError("Trajectory period must be positive and finite")
        if len(self.curves) != 3 or len(self.normal_sides) != 3:
            raise ValueError("A three-body trajectory needs exactly three curves and normal sides")
        if any(side not in (-1, 1) for side in self.normal_sides):
            raise ValueError("Normal sides must be +1 or -1")
        curves = []
        for curve in self.curves:
            points = np.array(curve, dtype=float, copy=True)
            if points.ndim != 2 or points.shape[1] != 2 or len(points) < 8:
                raise ValueError("Each curve needs at least eight (x, z) samples")
            if not np.isfinite(points).all():
                raise ValueError("Trajectory coordinates must be finite")
            if np.min(np.linalg.norm(np.roll(points, -1, axis=0) - points, axis=1)) < 1e-8:
                raise ValueError("Curve samples must be distinct; omit the repeated endpoint")
            points.setflags(write=False)
            curves.append(points)
        if len({len(curve) for curve in curves}) != 1:
            raise ValueError("All bodies must use the same number of uniform time samples")
        object.__setattr__(self, "curves", tuple(curves))
        if self.depths is not None:
            if len(self.depths) != 3:
                raise ValueError("Supply one depth profile per body")
            depths = tuple(np.array(d, dtype=float, copy=True) for d in self.depths)
            if any(d.shape != (len(curves[0]),) or not np.isfinite(d).all() for d in depths):
                raise ValueError("Depth profiles must be finite and match the curve samples")
            for depth in depths:
                depth.setflags(write=False)
            object.__setattr__(self, "depths", depths)

    @property
    def metadata(self):
        return {
            "name": self.name,
            "source_url": self.source_url,
            "phase": self.phase,
            "time": self.phase * self.period,
            "period": self.period,
            "samples_per_body": len(self.curves[0]),
            "requires_weaving": self.requires_weaving,
        }

    def anchor_targets(self):
        return tuple(
            Vec3(float(x), 0, float(z))
            for x, z in (catmull(curve, self.phase) for curve in self.curves)
        )

    def build(self, width=5.2, *, optimized=True):
        if self.depths is None:
            depths, crossings, report = lift_profiles(
                list(self.curves),
                anchor_parameters=[self.phase] * 3,
                promote_knotting=self.requires_weaving,
                coordinate_scale=1.0,
                return_report=True,
            )
        else:
            depths = self.depths
            crossings = reference_crossings(list(self.curves))
            report = {"depth_source": "supplied", "crossings": len(crossings)}
        paths = []
        for index, (curve, depth, side) in enumerate(zip(self.curves, depths, self.normal_sides)):
            path = OrbitRailway(
                curve,
                depth,
                index=index,
                width=width,
                orientation_anchor=self.phase,
                plan_origin=(0.0, 0.0),
                plan_scale=1.0,
                plan_y_direction=1,
            )
            path.snapshot_u, path.snapshot_body, path.metro_side = self.phase, index, side
            path.knotting_report = report
            paths.append(path)
        return paths, crossings


def load_sampled_trajectory(path):
    data = json.loads(Path(path).read_text())
    if data.get("schema_version") != 1:
        raise ValueError("Expected trajectory schema_version 1")
    return SampledTrajectory(
        name=data["name"],
        curves=tuple(data["curves"]),
        phase=data.get("phase", 0.0),
        period=data.get("period", 1.0),
        source_url=data.get("source_url", ""),
        normal_sides=tuple(data.get("normal_sides", (1, 1, 1))),
        depths=None if "depths" not in data else tuple(data["depths"]),
        requires_weaving=data.get("requires_weaving", False),
    )


def sample_timed_orbit(path, *, name=None, samples=512, scale=40.0, phase=0.0):
    """Adapt another TBO3 binary, evaluating every body at the same physical times."""
    if not isinstance(samples, int) or samples < 8:
        raise ValueError("Use at least eight uniform time samples")
    if not math.isfinite(scale) or scale <= 0:
        raise ValueError("Orbit scale must be positive and finite")
    orbit = TimedThreeBodyOrbit(path)
    positions = orbit.positions(np.arange(samples) / samples * orbit.period) * scale
    return SampledTrajectory(
        name=name or Path(path).stem,
        curves=tuple(positions[:, body, :] for body in range(3)),
        period=orbit.period,
        phase=phase,
    )


TRAJECTORIES: dict[str, Callable[[], TrajectorySource]] = {"nc1": Nc1Trajectory}


def register_trajectory(name: str, factory: Callable[[], TrajectorySource]):
    if not name or name in TRAJECTORIES:
        raise ValueError(f"Trajectory name is empty or already registered: {name!r}")
    TRAJECTORIES[name] = factory


def load_trajectory(name_or_path="nc1") -> TrajectorySource:
    name = str(name_or_path)
    if name in TRAJECTORIES:
        return TRAJECTORIES[name]()
    path = Path(name)
    if path.is_file():
        return load_sampled_trajectory(path)
    raise ValueError(f"Unknown trajectory {name!r}; use {', '.join(TRAJECTORIES)} or a JSON file")
