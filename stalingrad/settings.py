"""The single front-A baseline: shape, details, carrier layers and plotting ink."""

from dataclasses import dataclass

from .canal_profile import CanalDetailOptions, CanalProfile
from .canal_rules import CROSSINGS, CanalCrossingRules
from .knot_junction import KnotJunction, KnotStrand, ThreeWayGroup
from .metro_scene import MetroOptions
from .render_rules import InkRules

CANAL_PROFILE = CanalProfile(
    flat_spans=((0.082, 0.286), (0.582, 0.787)),
    projected_width=None,
    outer_bank_degrees=34.0,
    blend_length=4.0,
    twist_spans=(
        (0.29, 0.5469999999999999),
        (0.414, 0.928),
        (0.79, 1.0470000000000002),
        (0.914, 1.428),
    ),
    twist_degrees=-180,
    clearance_margin=0.3,
    allow_overlap=True,
    depth_spacing=4,
    flatten_at_locks_only=True,
)

CANAL_DETAILS = CanalDetailOptions(
    lock_phases=(0.067, 0.567),
    water_lean=0.25,
    lock_lean=0.4,
    boat_scale=2.3,
    boat_outside=True,
    boat_phase=0.918,
    boat_from_below=True,
    level_lock_phases=(0.067,),
)

CANAL_CROSSINGS = CROSSINGS

JUNCTION = KnotJunction(
    strands=(
        KnotStrand("B-return-left", 1, 0.735, 0.835),
        KnotStrand("B-main-upper", 1, 0.14, 0.215),
        KnotStrand("B-main-lower", 1, 0.635, 0.715),
        KnotStrand("B-return-right", 1, 0.235, 0.335),
        KnotStrand("A-wide-before", 0, 0.315, 0.35),
        KnotStrand("A-wide-center", 0, 0.351, 0.375),
        KnotStrand("A-wide-after", 0, 0.376, 0.41),
        KnotStrand("A-small-before", 0, 0.814, 0.834),
        KnotStrand("A-small-center", 0, 0.842, 0.884),
        KnotStrand("A-small-after", 0, 0.894, 0.92),
    ),
    top_to_bottom=(
        "B-return-left",
        "A-small-center",
        "A-wide-center",
        "B-main-upper",
        "B-main-lower",
        "B-return-right",
        "A-wide-before",
        "A-wide-after",
        "A-small-before",
        "A-small-after",
    ),
    groups=(
        ThreeWayGroup(
            "left",
            ("B-return-left", "A-wide-center", "B-main-lower", "A-wide-after"),
            (("B-main-lower", "B-return-left"),),
        ),
        ThreeWayGroup(
            "right",
            ("A-wide-center", "B-main-upper", "B-return-right", "A-wide-before"),
            (("B-main-upper", "B-return-right"),),
        ),
        ThreeWayGroup(
            "underside-reach",
            ("A-wide-center", "A-wide-before", "A-wide-after"),
            (("A-wide-before", "A-wide-center"), ("A-wide-center", "A-wide-after")),
        ),
        ThreeWayGroup(
            "topside-reach",
            ("A-small-center", "A-small-before", "A-small-after"),
            (("A-small-before", "A-small-center"), ("A-small-center", "A-small-after")),
        ),
    ),
    depth_spacing=80.0,
    blend_length=4.0,
)


@dataclass(frozen=True)
class FrontADesign:
    profile: CanalProfile = CANAL_PROFILE
    details: CanalDetailOptions = CANAL_DETAILS
    crossings: CanalCrossingRules = CANAL_CROSSINGS
    junction: KnotJunction = JUNCTION
    metro: MetroOptions = MetroOptions()
    ink: InkRules = InkRules(
        crossing_occlusion="whole_bridge",
        crossing_gap=0,
        crossing_pen_clearance=False,
        crossing_outline="assembly",
        paired_arches=True,
    )
    bank_degrees: float = 6.0
    extra_supports: tuple[tuple[int, float], ...] = (
        (0, 342.0),
        (0, 398.0),
        (1, 104.0),
        (1, 332.0),
        (0, 205.0),
    )


BASELINE = FrontADesign()
