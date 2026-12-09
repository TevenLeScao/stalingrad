#!/usr/bin/env python3
"""Measure verified rendering and exact reruns of the current combined design."""

import argparse
import json
import time
from pathlib import Path

from stalingrad.canal_iteration import build_cached_itinerary
from stalingrad.canal_itinerary_check import export_fixed_itinerary
from stalingrad.canal_placements import CURRENT_DETAILS, OUTER_AND_CENTRAL_PROFILE

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / ".cache/canal-benchmark/final")
    args = parser.parse_args()
    results = {}
    for name in ("verified_render", "cache_fill", "repeat"):
        start = time.perf_counter()
        scene = build_cached_itinerary(
            ROOT,
            profile=OUTER_AND_CENTRAL_PROFILE,
            details=CURRENT_DETAILS,
            reuse_scene=name != "verified_render",
        )
        built = time.perf_counter()
        if name == "verified_render":
            scene.cache_directory = None
        export_fixed_itinerary(scene, args.output / name, preview_width=2200)
        report = scene.reports["iteration_report"]
        report["measured_build_seconds"] = built - start
        report["measured_total_seconds"] = time.perf_counter() - start
        results[name] = report
        print(name, f"{report['measured_total_seconds']:.3f} seconds", flush=True)
    (args.output / "timings.json").write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
