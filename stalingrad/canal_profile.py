"""Independent canal shape and detail options for rapid composition changes."""

import math
from dataclasses import dataclass

from .canal_geometry import CanalPath, CanalStyle
from .geometry import Vec3
from .ribbon_geometry import RibbonFrame


@dataclass(frozen=True)
class CanalProfile:
    flat_spans: tuple = ((0.082, 0.286), (0.582, 0.787))
    # Width on the plotting page; None matches the banked outer reaches.
    projected_width: float | None = None
    outer_bank_degrees: float = 34.0
    blend_length: float = 4.0

    def __post_init__(self):
        if (
            not math.isfinite(self.blend_length)
            or self.blend_length <= 0
            or not math.isfinite(self.outer_bank_degrees)
            or abs(self.outer_bank_degrees) >= math.degrees(math.acos(0.72))
        ):
            raise ValueError("Canal banking and transition dimensions must keep water visible")
        if self.projected_width is not None and (
            not math.isfinite(self.projected_width) or self.projected_width <= 0
        ):
            raise ValueError("Projected canal width must be positive and finite")
        if any(not 0 <= start <= end <= 1 for start, end in self.flat_spans):
            raise ValueError("Flat spans must be ordered station fractions between zero and one")


@dataclass(frozen=True)
class CanalDetailOptions:
    lock_phases: tuple = (0.067, 0.567)
    water_lean: float = 0.25
    lock_lean: float = 0.4

    def __post_init__(self):
        if (
            any(not math.isfinite(phase) or not 0 <= phase < 1 for phase in self.lock_phases)
            or len(set(self.lock_phases)) != len(self.lock_phases)
            or not all(math.isfinite(v) for v in (self.water_lean, self.lock_lean))
        ):
            raise ValueError("Lock positions must be distinct fractions and detail tilts finite")


class MiddleCanalPath(CanalPath):
    lock_phases = (0.067, 0.567)

    def __init__(self, source, style=CanalStyle(), samples=2048, *, profile=CanalProfile()):
        super().__init__(source, style, samples)
        self.profile = profile
        self.detail_options = CanalDetailOptions()

    def width_at(self, s):
        outside = self.outer_weight(s)
        outer_angle = math.radians(self.profile.outer_bank_degrees)
        width = (
            self.width * math.cos(outer_angle)
            if self.profile.projected_width is None
            else self.profile.projected_width
        )
        projected = width * (1 - outside) + super().width_at(s) * math.cos(outer_angle) * outside
        # Flattening the bank must not make the canal wider on the page.
        return projected / math.cos(outer_angle * outside)

    def outer_weight(self, s):
        if not self.profile.flat_spans:
            return 1.0
        phase = s / self.length % 1
        distances = []
        for a, b in self.profile.flat_spans:
            if a <= phase <= b:
                distances.append(0.0)
            else:
                distances.append(
                    min(abs((phase - a + 0.5) % 1 - 0.5), abs((phase - b + 0.5) % 1 - 0.5))
                    * self.length
                )
        t = max(0.0, min(1.0, min(distances) / self.profile.blend_length))
        smooth = t**3 * (10 - 15 * t + 6 * t * t)
        return smooth

    def frame(self, s):
        f = super().frame(s)
        across = Vec3(0, 1, 0).cross(f.tangent).unit()
        normal = f.tangent.cross(across).unit()
        # A shallower bank angle leaves real space between the other branches.
        angle = math.radians(self.profile.outer_bank_degrees * self.outer_weight(s))
        across = across * math.cos(angle) + normal * math.sin(angle)
        return RibbonFrame(f.origin, f.tangent, across, f.tangent.cross(across).unit())

    def structure_height_at(self, s):
        height = self.style.quay_height
        for phase in self.lock_phases:
            local = (s - phase * self.length + self.length / 2) % self.length - self.length / 2
            lean = self.detail_options.lock_lean
            wall_start = -7.2 + min(0, 3.05 * lean)
            wall_end = 8.6 + max(0, 3.05 * (lean - 0.4))
            if wall_start <= local <= wall_end:
                height = max(height, 3.05)
            if -6.65 + min(0, 4.6 * lean) <= local <= -3.5 + max(0, 4.6 * (lean - 0.4)):
                height = max(height, 4.6)
        if hasattr(self.source, "snapshot_u"):
            anchor = self.source.station_at_parameter(self.source.snapshot_u)
            extent = 7 + max(0, 4.2 * (abs(self.detail_options.water_lean) - 0.25))
            if abs((s - anchor + self.length / 2) % self.length - self.length / 2) <= extent:
                height = max(height, 4.2)
        return height
