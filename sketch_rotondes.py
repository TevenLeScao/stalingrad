"""Export the approved Rotonde composition with independently cached build stages."""

import argparse
import json
from pathlib import Path

from stalingrad.rotonde_composition import RotondeCompositionOptions
from stalingrad.rotonde_export import export_rotondes
from stalingrad.vector_cache import VectorCache

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "output/rotondes")
    parser.add_argument("--no-cache", action="store_true")
    parser.add_argument("--no-preview", action="store_true")
    parser.add_argument(
        "--details", action="store_true", help="Also render all four architectural views"
    )
    parser.add_argument("--cutaway-scale", type=float, default=0.85)
    parser.add_argument("--width", type=float, default=106.0)
    parser.add_argument("--rotation", type=float, default=-17.0)
    args = parser.parse_args()
    options = RotondeCompositionOptions(
        reference_width=args.width, cutaway_scale=args.cutaway_scale, braid_rotation=args.rotation
    )
    cache = None if args.no_cache else VectorCache(ROOT / ".cache/rotondes")
    svg, report = export_rotondes(
        args.output, options=options, cache=cache, preview=not args.no_preview, details=args.details
    )
    print(svg)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
