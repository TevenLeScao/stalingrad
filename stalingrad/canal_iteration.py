"""Reuse frozen metro geometry and a solved canal plan for fast detail edits."""

import time
from dataclasses import asdict
from pathlib import Path

from .canal_geometry import CanalRibbon
from .canal_itinerary import InvalidCachedDepth, assemble_fixed_itinerary, prepare_fixed_itinerary
from .canal_layers import spaced_reference
from .canal_profile import CanalDetailOptions, CanalProfile
from .canal_rules import ORIGINAL_CROSSINGS
from .iteration_cache import IterationCache, module_dependencies, source_fingerprint
from .layout_cache import PlacementCache
from .metro_scene import MetroOptions, build_scene


def reference_key(root, options=MetroOptions()):
    root = Path(root)
    source = root / "stalingrad"
    inputs = [root / "uv.lock"] + [
        path
        for path in (root / "references" / "three_body").iterdir()
        if path.suffix in (".json", ".bin")
    ]
    modules = dict.fromkeys(module_dependencies(source, ("metro_scene",)))
    modules["iteration_cache"] = ("module_dependencies", "source_fingerprint")
    return source_fingerprint(
        source,
        modules,
        inputs=inputs,
        parameters=asdict(options),
    )


def depth_key(root, metro_key, profile, details, rules=ORIGINAL_CROSSINGS):
    return source_fingerprint(
        Path(root) / "stalingrad",
        {
            "canal_depth": None,
            "canal_rules": None,
            "canal_profile": None,
            "canal_layers": None,
            "canal_geometry": None,
            "canal_layout": ("CanalLayout", "detail_layout"),
            "geometry": None,
            "ribbon_geometry": None,
            "canal_junctions": ("polygons", "Record", "records", "JunctionDepth"),
            "plotter": ("plane_from_points", "line_parts"),
            "canal_details": (
                "Chart",
                "CanalHeadPools",
                "CanalFeature",
                "stroke",
                "circle",
                "panel",
                "register",
            ),
        },
        parameters={
            "metro": metro_key,
            "crossing_rules": rules.signature(),
            "profile": asdict(profile),
            "lock_phases": details.lock_phases,
            "water_lean": details.water_lean,
            "lock_lean": details.lock_lean,
            "boat_scale": None if details.boat_outside else details.boat_scale,
            "boat_outside": details.boat_outside,
            "boat_phase": None if details.boat_outside else details.boat_phase,
            "boat_from_below": None if details.boat_outside else details.boat_from_below,
            "head_pools": details.head_pools,
        },
    )


def scene_key(root, plan_key, details):
    return source_fingerprint(
        Path(root) / "stalingrad",
        (
            "canal_itinerary",
            "canal_scene",
            "canal_details",
            "canal_checks",
            "canal_layers",
            "canal_layout",
        ),
        parameters={"depth_key": plan_key, "details": asdict(details)},
    )


def build_cached_itinerary(
    root,
    *,
    cache=None,
    profile=CanalProfile(),
    details=CanalDetailOptions(),
    options=MetroOptions(),
    rules=ORIGINAL_CROSSINGS,
    refresh=False,
    reuse_scene=True,
):
    root = Path(root)
    cache = cache or IterationCache(root / ".cache" / "canal_iteration")
    timings = {}
    started = time.perf_counter()
    metro_key = reference_key(root, options)
    key = depth_key(root, metro_key, profile, details, rules)
    decorated_key = scene_key(root, key, details)
    cached_scene = None if refresh or not reuse_scene else cache.load_scene(decorated_key)
    if cached_scene is not None:
        cached_scene.cache_directory = cache.directory
        cached_scene.reports["iteration_report"] = {
            "scene_cache_hit": True,
            "metro_cache_hit": True,
            "depth_cache_hit": True,
            "ribbon_cache_hit": True,
            "seconds": {"scene_lookup": time.perf_counter() - started},
        }
        return cached_scene
    reference = None if refresh else cache.load_reference(metro_key)
    metro_hit = reference is not None
    if reference is None:
        reference = build_scene(options, cache=PlacementCache(root / ".cache" / "placements"))
        cache.save_reference(metro_key, reference)
    timings["reference"] = time.perf_counter() - started
    started = time.perf_counter()
    reference = spaced_reference(reference, profile.depth_spacing)
    timings["depth_spacing"] = time.perf_counter() - started
    started = time.perf_counter()
    depth = None if refresh else cache.load_depth(key)
    try:
        plan = prepare_fixed_itinerary(
            reference, profile=profile, details=details, depth_data=depth, rules=rules
        )
    except InvalidCachedDepth:
        depth = None
        plan = prepare_fixed_itinerary(reference, profile=profile, details=details, rules=rules)
    ribbon = None if refresh else cache.load_ribbon(key)
    ribbon_hit = ribbon is not None
    if ribbon is None:
        ribbon = CanalRibbon(plan.path).build()
    plan.ribbon = ribbon
    timings["plan"] = time.perf_counter() - started
    started = time.perf_counter()
    scene = assemble_fixed_itinerary(reference, plan, details=details)
    timings["assembly_and_checks"] = time.perf_counter() - started
    if depth is None:
        cache.save_depth(key, plan)
    if not ribbon_hit:
        cache.save_ribbon(key, ribbon)
    scene.reports["iteration_report"] = {
        "scene_cache_hit": False,
        "metro_cache_hit": metro_hit,
        "depth_cache_hit": depth is not None,
        "ribbon_cache_hit": ribbon_hit,
        "seconds": timings,
    }
    cache.save_scene(decorated_key, scene)
    scene.cache_directory = cache.directory
    return scene
