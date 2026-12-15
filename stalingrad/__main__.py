"""Render the approved canal, standalone metros, or an extensible track study."""

import argparse
import sys
from pathlib import Path

from .metro_export import export_scene
from .scene import DrawingOptions, build_track_scene
from .tracks import TRACK_TYPES, make_track

ROOT = Path(__file__).resolve().parents[1]


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "canal":
        from sketch_canal_itinerary import main as canal

        return canal(argv[1:])
    if argv and argv[0] == "metro":
        from sketch_three_body_metro import main as metro

        return metro(argv[1:])
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("canal", help="Approved decorated canal; use canal --help for options")
    commands.add_parser("metro", help="Standalone orbital metros; use metro --help for options")
    tracks = commands.add_parser("tracks", help="Choose a trajectory and one style per body")
    tracks.add_argument("--trajectory", default="nc1", help="Registered name or sampled JSON file")
    tracks.add_argument(
        "--tracks", nargs=3, choices=tuple(TRACK_TYPES), default=("metro", "canal", "metro")
    )
    tracks.add_argument("--output", type=Path, default=ROOT / "output/experiments/tracks")
    tracks.add_argument("--width", type=float, default=5.2)
    tracks.add_argument("--pen-width", type=float, default=0.3)
    tracks.add_argument("--no-trains", action="store_true")
    tracks.add_argument("--no-preview", action="store_true")
    tracks.add_argument("--draft", action="store_true")
    args = parser.parse_args(argv)
    try:
        styles = tuple(
            make_track(kind, trains=not args.no_trains, step=1.8 if args.draft else 0.6)
            if kind == "metro"
            else make_track(kind)
            for kind in args.tracks
        )
        scene = build_track_scene(
            args.trajectory, styles, options=DrawingOptions(args.width, args.pen_width)
        )
        path, stats = export_scene(
            scene,
            args.output,
            name="tracks_a4",
            preview_width=None if args.no_preview else (1100 if args.draft else 2200),
        )
    except (ValueError, KeyError, TypeError, OSError) as error:
        parser.error(str(error))
    print(path)
    print(
        f"{stats['paths']:,} paths; trajectory {scene.trajectory.name}; tracks {', '.join(args.tracks)}"
    )


if __name__ == "__main__":
    main()
