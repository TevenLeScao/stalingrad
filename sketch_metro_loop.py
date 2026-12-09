#!/usr/bin/env python3
"""Export the Stalingrad viaduct as an Escher-inspired Mobius figure eight."""

from __future__ import annotations

import argparse
import time
from pathlib import Path

from stalingrad import Camera, Mesh, PlotterRenderer, Vec3, View
from stalingrad.metro_loop import MobiusRailway, TwistedElevatedMetro
from stalingrad.preview import render_preview


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, default=Path(__file__).parent / "output" / "metro_loop"
    )
    parser.add_argument("--shape", choices=("eight", "oval"), default="eight")
    parser.add_argument("--azimuth", type=float, default=90)
    parser.add_argument("--elevation", type=float, default=6)
    parser.add_argument(
        "--phase", type=float, default=-0.22, help="Ribbon roll at the top, in radians"
    )
    parser.add_argument(
        "--depth",
        type=float,
        default=9,
        help="Half the depth separation at the waist, in model units",
    )
    parser.add_argument("--spans", type=int, default=16)
    parser.add_argument("--supports", type=int, default=8)
    parser.add_argument("--pen-width", type=float, default=0.15)
    parser.add_argument("--no-columns", action="store_true")
    parser.add_argument("--no-hatching", action="store_true")
    parser.add_argument("--no-preview", action="store_true")
    args = parser.parse_args()
    start = time.monotonic()
    railway = MobiusRailway(shape=args.shape, phase=args.phase, depth=args.depth)
    component = TwistedElevatedMetro(
        railway,
        spans=args.spans,
        supports=args.supports,
        columns=not args.no_columns,
        hatch=not args.no_hatching,
    )
    mesh = component.build()
    renderer = PlotterRenderer(Mesh("ground"), [mesh], pen_width=args.pen_width)
    name = "metro_figure_eight_a4" if args.shape == "eight" else "metro_mobius_loop_a4"
    title = "LE METRO / RUBAN SANS FIN" if args.shape == "eight" else "LE METRO / BOUCLE DE MOBIUS"
    path = args.output / (name + ".svg")
    renderer.single(
        path,
        View(title, Camera(args.azimuth, args.elevation, target=Vec3(0, 0, 0))),
        width=210,
        height=297,
    )
    print(path)
    if not args.no_preview:
        print(render_preview(path, 1800))
    print(
        f"{len(mesh.primitives):,} visibility faces and strokes; {railway.length:.1f} model units around the loop."
    )
    print(f"Done in {time.monotonic() - start:.1f}s")


if __name__ == "__main__":
    main()
