"""Public imports for the orbital metro studies.

Geometry, construction and rendering live in separate modules. These imports
keep existing drawing scripts and notebooks working.
"""

from .metro_rendering import SparseMetroRenderer, join_nearby_paths
from .metro_ribbon import SparseMetroRibbon
from .metro_train import OrbitMetroTrain
from .orbit_paths import (
    GUIDES,
    ROLL_PROFILE,
    OrbitCrossing,
    OrbitRailway,
    catmull,
    lift_profiles,
    load_orbits,
    reference_crossings,
)

__all__ = [
    "GUIDES",
    "ROLL_PROFILE",
    "OrbitCrossing",
    "OrbitRailway",
    "catmull",
    "reference_crossings",
    "lift_profiles",
    "load_orbits",
    "SparseMetroRibbon",
    "OrbitMetroTrain",
    "SparseMetroRenderer",
    "join_nearby_paths",
]
