"""Compatibility imports for the earlier experimental braid scripts."""

from .braid_crossings import assignments, paired_crossings, symmetric_self_orders
from .braid_geometry import (
    LiftedRailway,
    MatchedBank,
    flattened_reference,
    lifted_reference,
    mesh_parameters,
    solve_lifts,
)

__all__ = [
    "LiftedRailway",
    "MatchedBank",
    "assignments",
    "flattened_reference",
    "lifted_reference",
    "mesh_parameters",
    "paired_crossings",
    "solve_lifts",
    "symmetric_self_orders",
]
