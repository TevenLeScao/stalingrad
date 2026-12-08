#!/usr/bin/env python3
"""Generate the prescribed clockwise middle-canal itinerary and a numbered check."""

import argparse
import json
import time
from pathlib import Path

from stalingrad.canal_export import export_canal
from stalingrad.canal_iteration import build_cached_itinerary
from stalingrad.canal_itinerary_check import export_fixed_itinerary

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
    )
    parser.add_argument("--no-preview", action="store_true")
    parser.add_argument("--quick", action="store_true", help="Main drawing only, 1100 px preview")
    parser.add_argument("--refresh", action="store_true", help="Rebuild metro and canal caches")
    args = parser.parse_args()
    output = args.output or ROOT / "output" / "canal_braid" / "outer_weave" / "fixed_itinerary"
    if args.quick and args.output is None:
        output /= "draft"
    started = time.perf_counter()
    scene = build_cached_itinerary(ROOT, refresh=args.refresh)
    rendered = time.perf_counter()
    preview = None if args.no_preview else (1100 if args.quick else 2200)
    if args.quick:
        path, stats = export_canal(scene, output, preview_width=preview, detail_sheet=False)
    else:
        path, stats = export_fixed_itinerary(scene, output, preview_width=preview)
    report = scene.reports["iteration_report"]
    report["seconds"]["export"] = time.perf_counter() - rendered
    report["seconds"]["total"] = time.perf_counter() - started
    (output / "iteration_report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(path)
    print(stats["paths"], "paths; fixed clockwise itinerary validated")
    print(
        f"Metro cache: {report['metro_cache_hit']}; depth cache: {report['depth_cache_hit']}; "
        f"{report['seconds']['total']:.2f} seconds"
    )


if __name__ == "__main__":
    main()
