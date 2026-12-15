"""Editable crossing itinerary and clearance rules, independent of geometry."""

import json
import math
from dataclasses import asdict, dataclass, replace


@dataclass(frozen=True)
class Stop:
    number: int
    phase: float
    start: float
    end: float
    mode: str
    description: str


ITINERARY = (
    Stop(1, 0.998, 0.99, 0.006, "over", "OVER"),
    Stop(2, 0.046, 0.023, 0.069, "over", "OVER"),
    Stop(3, 0.11, 0.087, 0.127, "middle", "UNDER / OVER - THREE WAY"),
    Stop(4, 0.171, 0.162, 0.196, "free", "MIDDLE OF THE KNOT"),
    Stop(5, 0.242, 0.214, 0.25, "middle", "OVER / UNDER - THREE WAY"),
    Stop(6, 0.267, 0.258, 0.286, "under", "UNDER"),
    Stop(7, 0.499, 0.492, 0.507, "under", "UNDER"),
    Stop(8, 0.546, 0.524, 0.568, "over", "OVER"),
    Stop(9, 0.61, 0.586, 0.626, "middle", "UNDER / OVER - THREE WAY"),
    Stop(10, 0.673, 0.656, 0.679, "free", "MIDDLE OF THE KNOT"),
    Stop(11, 0.742, 0.715, 0.762, "middle", "UNDER / OVER - THREE WAY"),
    Stop(12, 0.768, 0.754, 0.787, "over", "OVER - OPPOSITE CROSSING 6"),
    Stop(13, 0.691, 0.682, 0.71, "over", "CANAL OVER LEFT B CONNECTION"),
    Stop(14, 0.15, 0.14, 0.159, "over", "CANAL OVER TOPSIDE A / RIGHT"),
    Stop(15, 0.65, 0.64, 0.654, "over", "CANAL OVER TOPSIDE A / LEFT"),
)


@dataclass(frozen=True)
class MiddleAnchor:
    stop: int
    position: tuple[float, float]
    tracks: tuple[int, int] = (0, 1)


MIDDLE_ANCHORS = (
    MiddleAnchor(3, (-4.23, 23.13)),
    MiddleAnchor(4, (14.17, 6.62)),
    MiddleAnchor(5, (43.57, -2.4), (0, 0)),
    MiddleAnchor(6, (52.08, -19.62), (0, 0)),
    MiddleAnchor(9, (4.34, -23.04)),
    MiddleAnchor(10, (-14.02, -6.51)),
    MiddleAnchor(11, (-43.39, 2.53), (0, 0)),
    MiddleAnchor(12, (-51.9, 19.72), (0, 0)),
)


@dataclass(frozen=True)
class CanalCrossingRules:
    stops: tuple[Stop, ...] = ITINERARY
    anchors: tuple[MiddleAnchor, ...] = MIDDLE_ANCHORS
    member_margin: float = 0.18
    arena_depth: float = 100.0
    expand_arena: bool = False

    def __post_init__(self):
        if not self.stops or len({s.number for s in self.stops}) != len(self.stops):
            raise ValueError("Crossing numbers must be nonempty and unique")
        for stop in self.stops:
            if stop.mode not in ("over", "under", "middle", "free", "outside"):
                raise ValueError(f"Unknown crossing mode: {stop.mode}")
            if stop.number < 1 or not all(
                math.isfinite(p) and 0 <= p <= 1 for p in (stop.phase, stop.start, stop.end)
            ):
                raise ValueError("Crossing phases must lie between zero and one")
        if len({a.stop for a in self.anchors}) != len(self.anchors):
            raise ValueError("Middle anchors must have unique crossing numbers")
        if any(
            not all(math.isfinite(p) for p in a.position)
            or a.tracks not in ((0, 0), (0, 1), (1, 1))
            for a in self.anchors
        ):
            raise ValueError("Middle anchors require finite positions and metro track pairs")
        missing = {s.number for s in self.stops if s.mode == "middle"} - {
            a.stop for a in self.anchors
        }
        if missing:
            raise ValueError(f"Middle crossings need anchors: {sorted(missing)}")
        if not all(math.isfinite(v) and v > 0 for v in (self.member_margin, self.arena_depth)):
            raise ValueError("Crossing clearances and arena depth must be finite and positive")

    def with_modes(self, modes):
        unknown = set(modes) - {s.number for s in self.stops}
        if unknown:
            raise ValueError(f"Unknown crossing numbers: {sorted(unknown)}")
        return replace(
            self, stops=tuple(replace(s, mode=modes.get(s.number, s.mode)) for s in self.stops)
        )

    def signature(self):
        return json.loads(json.dumps(asdict(self), allow_nan=False))


CROSSINGS = CanalCrossingRules(expand_arena=True)
