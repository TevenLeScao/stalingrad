"""Clear the central knot while retaining complete supports on the perimeter."""

import json
import math

from shapely.affinity import scale
from shapely.geometry import LineString, Point

from .orbit_paths import GUIDES
from .support_geometry import DEFAULT_SUPPORT_STYLE, support_axes

PROFILE = GUIDES.with_name("central_ink_refinement.json")


def load_profile():
    return json.loads(PROFILE.read_text()) if PROFILE.exists() else None


def exclusion_region(radii):
    if len(radii) != 2 or not all(math.isfinite(r) and r > 0 for r in radii):
        raise ValueError("The pillar exclusion region needs two positive radii")
    return scale(Point(0, 0).buffer(1, quad_segs=96), *radii)


def omit_central_supports(railway, stations, camera, region):
    """Remove whole pairs whose attachment or shafts enter the central ellipse."""
    kept, removed = [], []
    for station in stations:
        f = railway.frame(station)
        side = railway.metro_side
        attachment = Point(camera.project(f.origin)[:2])
        axes = [
            LineString([camera.project(q)[:2] for q in axis])
            for axis in support_axes(railway, station, side, full=True)
        ]
        crowded = region.intersects(
            attachment.buffer(DEFAULT_SUPPORT_STYLE.exclusion_margin)
        ) or any(
            region.intersects(axis.buffer(DEFAULT_SUPPORT_STYLE.exclusion_margin)) for axis in axes
        )
        (removed if crowded else kept).append(station)
    return tuple(kept), tuple(removed)


def refine_scene(railways, stations, camera, profile):
    bank = profile.get("bank", {})
    route = bank.get("track")
    if route is not None:
        railways[route - 1].set_ink_roll(
            math.radians(bank["angle_degrees"]),
            bank.get("region", ()),
            train_fade=bank.get("train_fade", 75.0),
        )
    region = exclusion_region(profile["pillar_exclusion_radii"])
    kept, removed = [], []
    for r, values in zip(railways, stations):
        a, b = omit_central_supports(r, values, camera, region)
        kept.append(a)
        removed.append(b)
    report = {
        "pillar_exclusion_radii": profile["pillar_exclusion_radii"],
        "bank": bank,
        "pillar_pairs_removed": sum(map(len, removed)),
        "pairs_per_track": list(map(len, kept)),
        "kept_stations": [list(s) for s in kept],
        "removed_stations": [list(s) for s in removed],
        "spacing_policy": "Keep the initial outer spacing, allowing empty spans through the central knot.",
        "train_protected_radius_in_spatial_units": 22.0,
    }
    return kept, report
