"""Render the front-A baseline and its plotter file."""

import argparse
import sys
from pathlib import Path

from .export import export_scene
from .front_a import build_scene

ROOT = Path(__file__).resolve().parents[1]


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in ("front_a", "front-a"):
        argv.pop(0)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Destination directory; default: output/")
    parser.add_argument(
        "--quick",
        action="store_true",
        help="Same geometry, 1100 px preview in .cache/front_a/preview/",
    )
    parser.add_argument(
        "--refresh", action="store_true", help="Rebuild the baseline from tracked inputs"
    )
    parser.add_argument(
        "--no-preview", action="store_true", help="Write SVGs without a PNG preview"
    )
    args = parser.parse_args(argv)
    output = args.output or ROOT / (".cache/front_a/preview" if args.quick else "output")
    scene = build_scene(ROOT, refresh=args.refresh)
    path, stats = export_scene(
        scene, output, preview_width=None if args.no_preview else (1100 if args.quick else 2200)
    )
    print(path)
    print(f"{stats['paths']:,} paths; front-A geometry and whole-bridge visibility validated")


if __name__ == "__main__":
    main()
