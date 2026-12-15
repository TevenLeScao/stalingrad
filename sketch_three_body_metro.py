#!/usr/bin/env python3
"""Draw three twisting Stalingrad tracks along the supplied three-body orbit."""

import argparse
import json
from pathlib import Path

from stalingrad.layout_cache import PlacementCache
from stalingrad.metro_export import export_scene
from stalingrad.metro_scene import MetroOptions, build_scene

ROOT = Path(__file__).parent


def main(argv=None):
    defaults = MetroOptions()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, help="Destination folder; draft renders use their own folder"
    )
    parser.add_argument(
        "--trajectory", default="nc1", help="Registered source or sampled JSON file"
    )
    parser.add_argument("--pen-width", type=float, default=defaults.pen_width)
    parser.add_argument("--width", type=float, default=defaults.width)
    parser.add_argument("--bay", type=float, default=defaults.bay)
    parser.add_argument(
        "--supports", type=int, default=defaults.supports, help="Starting pillar pairs per orbit"
    )
    parser.add_argument("--no-arches", action="store_true")
    parser.add_argument("--no-trains", action="store_true")
    parser.add_argument("--no-preview", action="store_true")
    parser.add_argument("--baseline-orientation", action="store_true")
    parser.add_argument("--baseline-pillars", action="store_true")
    parser.add_argument("--no-central-refinement", action="store_true")
    parser.add_argument("--no-layout-cache", action="store_true", help="Recompute pillar placement")
    parser.add_argument(
        "--draft", action="store_true", help="Use coarser visibility geometry and a smaller preview"
    )
    parser.add_argument("--verbose", action="store_true", help="Print all plot statistics")
    args = parser.parse_args(argv)
    try:
        options = MetroOptions(
            width=args.width,
            bay=args.bay,
            supports=args.supports,
            step=1.8 if args.draft else defaults.step,
            pen_width=args.pen_width,
            arches=defaults.arches and not args.no_arches,
            trains=defaults.trains and not args.no_trains,
            optimized_orientation=defaults.optimized_orientation and not args.baseline_orientation,
            optimize_pillars=defaults.optimize_pillars and not args.baseline_pillars,
            refine_center=defaults.refine_center and not args.no_central_refinement,
        )
    except ValueError as error:
        parser.error(str(error))
    output = args.output or ROOT / "output" / "three_body" / ("draft" if args.draft else "")
    cache = None if args.no_layout_cache else PlacementCache(ROOT / ".cache" / "placements")
    try:
        scene = build_scene(options, cache=cache, trajectory=args.trajectory)
    except (ValueError, KeyError, TypeError, OSError) as error:
        parser.error(str(error))
    preview_width = None if args.no_preview else (1400 if args.draft else 2200)
    path, statistics = export_scene(scene, output, preview_width=preview_width)
    print(path.resolve())
    layout = (
        ("cached" if scene.layout_cache_hit else "computed")
        if options.supports and options.optimize_pillars
        else "skipped"
    )
    print(
        f"{statistics['paths']:,} paths, {statistics['length_mm'] / 1000:.1f} m of ink, "
        f"{statistics['pillars']} pillars. Pillar layout {layout}."
    )
    if args.verbose:
        print(json.dumps(statistics, indent=2))


if __name__ == "__main__":
    main()
