"""Plotting settings shared by exports, with original ink as the default."""

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class InkRules:
    minimum_fragment: float = 0.55
    pen_fragment_factor: float = 1.8
    simplify: float = 0.025
    continuous_rails: bool = True
    detail_minimum_fragment: float | None = None
    crossing_occlusion: str = "physical"
    crossing_gap: float = 0.2
    crossing_pen_clearance: bool = True
    crossing_outline: str = "envelope"
    paired_arches: bool = False
    crossing_radius: float | None = 6.0

    def __post_init__(self):
        if self.crossing_outline not in ("envelope", "assembly"):
            raise ValueError("Crossing outline must be envelope or assembly")
        if self.crossing_radius is not None and (
            not math.isfinite(self.crossing_radius) or self.crossing_radius <= 0
        ):
            raise ValueError("Crossing radius must be positive or None for all passages")
        if not math.isfinite(self.crossing_gap) or self.crossing_gap < 0:
            raise ValueError("Crossing gap must be finite and nonnegative")
        if self.crossing_occlusion not in ("physical", "whole_bridge"):
            raise ValueError("Crossing occlusion must be physical or whole_bridge")
        if not all(
            math.isfinite(v) and v > 0 for v in (self.minimum_fragment, self.pen_fragment_factor)
        ):
            raise ValueError("Fragment thresholds must be finite and positive")
        if not math.isfinite(self.simplify) or self.simplify < 0:
            raise ValueError("Simplification must be finite and nonnegative")
        if self.detail_minimum_fragment is not None and (
            not math.isfinite(self.detail_minimum_fragment) or self.detail_minimum_fragment <= 0
        ):
            raise ValueError("Detail fragment threshold must be finite and positive")

    def fragment_threshold(self, pen_width):
        return max(self.minimum_fragment, pen_width * self.pen_fragment_factor)

    def effective_crossing_gap(self, pen_width, scale):
        """Leave both stroke radii plus visible pen clearance at an underpass."""
        if not math.isfinite(scale) or scale <= 0:
            raise ValueError("Projection scale must be positive")
        if not self.crossing_pen_clearance:
            return self.crossing_gap
        return max(self.crossing_gap, (1.5 * pen_width + 2 * self.simplify) / scale)


ORIGINAL_INK = InkRules()
