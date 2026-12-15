"""Compose independent geometry, decoration, crossing and ink settings."""

import json
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from .braid_cleanup import CleanupRules
from .braid_crossings import MetroCrossingRules
from .canal_iteration import build_cached_itinerary
from .canal_placements import CURRENT_DETAILS, OUTER_AND_CENTRAL_PROFILE
from .canal_profile import TWISTED_PROFILE, CanalDetailOptions, CanalProfile
from .canal_rules import ORIGINAL_CROSSINGS, CanalCrossingRules, Stop
from .knot_junction import KnotJunction, central_knot
from .metro_scene import MetroOptions
from .render_rules import ORIGINAL_INK, InkRules


@dataclass(frozen=True)
class BraidDesign:
    profile: CanalProfile
    details: CanalDetailOptions
    crossings: CanalCrossingRules = ORIGINAL_CROSSINGS
    metro: MetroOptions = MetroOptions()
    ink: InkRules = ORIGINAL_INK
    metro_crossings: MetroCrossingRules = MetroCrossingRules()
    cleanup: CleanupRules = CleanupRules()
    junction: KnotJunction | None = None

    @property
    def changes_metro(self):
        rules = self.metro_crossings
        return (
            rules.symmetry != "original"
            or rules.match_b_bank
            or rules.central_order != "original"
            or rules.central_ab_order != "original"
            or rules.b_bank_degrees != 0
            or self.junction is not None
        )


def build_design(root, design, *, refresh=False, reuse_scene=True):
    """Build original metro geometry; artistic changes are explicit inputs."""
    if design.changes_metro or design.cleanup.enabled:
        from .braid_studies import build_modified_design

        return build_modified_design(root, design)
    return build_cached_itinerary(
        root,
        profile=design.profile,
        details=design.details,
        rules=design.crossings,
        options=design.metro,
        refresh=refresh,
        reuse_scene=reuse_scene,
    )


ORIGINAL_DESIGN = BraidDesign(OUTER_AND_CENTRAL_PROFILE, CURRENT_DETAILS)
CLASSIC_DESIGN = BraidDesign(TWISTED_PROFILE, CanalDetailOptions())


def write_design_settings(design, output):
    """Write exactly the settings used, including crossings and plotting rules."""
    (Path(output) / "design.json").write_text(json.dumps(asdict(design), indent=2) + "\n")


def symmetry_study(symmetry, variant=2, *, clean=False):
    """Retained experiments are named presets, never baseline side effects."""
    if symmetry not in ("point", "axis"):
        raise ValueError("A symmetry study must select point or axis")
    modes = (
        {3: "free", 4: "free", 5: "free", 9: "free", 10: "free", 11: "free"}
        if symmetry == "point"
        else {3: "under", 4: "under", 5: "under", 9: "over", 10: "over", 11: "over"}
    )
    return replace(
        ORIGINAL_DESIGN,
        profile=replace(ORIGINAL_DESIGN.profile, clearance_margin=2.0),
        crossings=replace(
            ORIGINAL_CROSSINGS.with_modes(modes), member_margin=6.0, expand_arena=True
        ),
        metro_crossings=MetroCrossingRules(
            symmetry=symmetry, variant=variant, central_order="underside_over", match_b_bank=True
        ),
        cleanup=CleanupRules(enabled=clean),
        ink=replace(ORIGINAL_INK, detail_minimum_fragment=1.2 if clean else None),
    )


def center_under_b_study(bank_degrees=6.0):
    """A local original-based change, without symmetry or ink cleanup."""
    return replace(
        ORIGINAL_DESIGN,
        metro_crossings=MetroCrossingRules(
            central_ab_order="a_under_b",
            central_order="underside_over",
            b_bank_degrees=bank_degrees,
            clearance=40.0,
        ),
        crossings=replace(
            ORIGINAL_CROSSINGS.with_modes({4: "free", 10: "free"}), expand_arena=True
        ),
    )


def center_a_over_b_study(bank_degrees=6.0):
    """Broad A is the complete foreground assembly at the central junction."""
    return replace(
        center_under_b_study(bank_degrees),
        metro_crossings=replace(
            center_under_b_study(bank_degrees).metro_crossings,
            central_ab_order="underside_a_over_b",
        ),
        ink=replace(ORIGINAL_INK, crossing_occlusion="whole_bridge"),
        junction=central_knot(a_above_b=True),
    )


def center_a_under_b_whole_study(bank_degrees=6.0):
    """Reverse only A/B order while keeping whole-bridge passage visibility."""
    study = center_a_over_b_study(bank_degrees)
    return replace(
        study,
        metro_crossings=replace(study.metro_crossings, central_ab_order="a_under_b"),
        junction=central_knot(a_above_b=False),
    )


def center_canal_inverse_study(bank_degrees=6.0):
    """Canal crosses over B's left connection, beneath its right return."""
    study = center_a_under_b_whole_study(bank_degrees)
    crossings = study.crossings
    return replace(
        study,
        crossings=replace(
            crossings,
            stops=tuple(
                replace(stop, end=0.679) if stop.number == 10 else stop for stop in crossings.stops
            )
            + (Stop(13, 0.691, 0.682, 0.710, "over", "CANAL OVER LEFT B CONNECTION"),),
        ),
    )
