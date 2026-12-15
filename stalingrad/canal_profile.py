"""Independent canal shape and detail options for rapid composition changes."""

import math
from dataclasses import dataclass

from .canal_geometry import CanalPath, CanalStyle, memoized_frame
from .geometry import Vec3
from .ribbon_geometry import RibbonFrame


@dataclass(frozen=True)
class CanalProfile:
    flat_spans: tuple = ((0.082, 0.286), (0.582, 0.787))
    # Width on the plotting page; None matches the banked outer reaches.
    projected_width: float | None = None
    outer_bank_degrees: float = 34.0
    blend_length: float = 4.0
    twist_spans: tuple = ()
    twist_degrees: float = 360.0
    clearance_margin: float = 0.6
    allow_overlap: bool = False
    depth_spacing: float = 1.0
    flatten_at_locks_only: bool = False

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
        if (
            any(
                not (0 <= start < 1 and start < end <= start + 1) for start, end in self.twist_spans
            )
            or any(a[0] > b[0] for a, b in zip(self.twist_spans, self.twist_spans[1:]))
            or (
                not self.allow_overlap
                and (
                    any(a[1] > b[0] for a, b in zip(self.twist_spans, self.twist_spans[1:]))
                    or (self.twist_spans and self.twist_spans[-1][1] > self.twist_spans[0][0] + 1)
                )
            )
            or not math.isfinite(self.clearance_margin)
            or self.clearance_margin <= 0
            or not math.isfinite(self.depth_spacing)
            or self.depth_spacing < 1
        ):
            raise ValueError(
                "Twist spans must be ordered, with positive clearance and valid depth spacing"
            )
        rotations = len(self.twist_spans) * self.twist_degrees / 360
        if (
            not math.isfinite(self.twist_degrees)
            or self.twist_degrees == 0
            or (self.twist_spans and abs(rotations - round(rotations)) > 1e-9)
        ):
            raise ValueError(
                "Twist angles must restore the ribbon orientation over the closed circuit"
            )


@dataclass(frozen=True)
class CanalDetailOptions:
    lock_phases: tuple = (0.067, 0.567)
    water_lean: float = 0.25
    lock_lean: float = 0.4
    boat_scale: float = 1.0
    boat_outside: bool = False
    boat_phase: float | None = None
    boat_from_below: bool = False
    head_pools: bool = True
    level_lock_phases: tuple = ()

    def __post_init__(self):
        if (
            any(not math.isfinite(phase) or not 0 <= phase < 1 for phase in self.lock_phases)
            or len(set(self.lock_phases)) != len(self.lock_phases)
            or any(phase not in self.lock_phases for phase in self.level_lock_phases)
            or len(set(self.level_lock_phases)) != len(self.level_lock_phases)
            or not all(math.isfinite(v) for v in (self.water_lean, self.lock_lean))
            or not math.isfinite(self.boat_scale)
            or self.boat_scale <= 0
            or (
                self.boat_phase is not None
                and (not math.isfinite(self.boat_phase) or not 0 <= self.boat_phase < 1)
            )
        ):
            raise ValueError("Lock positions must be distinct fractions and detail tilts finite")


class MiddleCanalPath(CanalPath):
    lock_phases = (0.067, 0.567)

    def __init__(self, source, style=CanalStyle(), samples=2048, *, profile=CanalProfile()):
        super().__init__(source, style, samples)
        self.profile = profile
        self.detail_options = CanalDetailOptions()

    @property
    def face_signs(self):
        return (1, -1) if self.profile.twist_spans else (1,)

    def twist_angle(self, s):
        return sum(self.twist_component(s, index) for index in range(len(self.profile.twist_spans)))

    def twist_component(self, s, index):
        phase = s / self.length
        start, end = self.profile.twist_spans[index]
        cycle = math.floor(phase - start)
        local = phase - start - cycle
        t = max(0.0, min(1.0, local / (end - start)))
        turns = cycle + t**3 * (10 - 15 * t + 6 * t * t)
        return math.radians(self.profile.twist_degrees) * turns

    def in_twist(self, s):
        phase = s / self.length % 1
        return any(0 < (phase - start) % 1 < end - start for start, end in self.profile.twist_spans)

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
        if self.profile.flatten_at_locks_only:
            # Preserve each chamber's carrier, then ease back to the full-width
            # ribbon. Retired corridor endpoints must not pinch the water.
            distance = (
                min(
                    abs((s - phase * self.length + self.length / 2) % self.length - self.length / 2)
                    for phase in self.lock_phases
                )
                if self.lock_phases
                else math.inf
            )
            t = max(0.0, min(1.0, (distance - 12.0) / 64.0))
            blend = t**3 * (10 - 15 * t + 6 * t * t)
            smooth += (1 - smooth) * blend
        return smooth

    @memoized_frame
    def frame(self, s):
        f = super().frame(s)
        across = Vec3(0, 1, 0).cross(f.tangent).unit()
        normal = f.tangent.cross(across).unit()
        # A shallower bank angle leaves real space between the other branches.
        angle = math.radians(
            self.profile.outer_bank_degrees * self.outer_weight(s)
        ) + self.twist_angle(s)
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
        if hasattr(self.source, "snapshot_u") and not self.detail_options.boat_outside:
            anchor = (
                self.detail_options.boat_phase * self.length
                if self.detail_options.boat_phase is not None
                else self.source.station_at_parameter(self.source.snapshot_u)
            )
            extent = 9 * self.detail_options.boat_scale + max(
                0, 4.6 * (abs(self.detail_options.water_lean) - 0.25)
            )
            if abs((s - anchor + self.length / 2) % self.length - self.length / 2) <= extent:
                height = max(height, 4.6 * self.detail_options.boat_scale)
        return height


TWISTED_PROFILE = CanalProfile(
    twist_spans=((0.242, 0.499), (0.742, 0.999)), twist_degrees=180, clearance_margin=0.3
)
