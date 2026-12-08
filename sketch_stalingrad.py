#!/usr/bin/env python3
"""Generate the A4 proof sheet and editable single-view / component studies."""

from __future__ import annotations

import argparse
import time
from pathlib import Path

from stalingrad import (
    VIEWS,
    Camera,
    Canal,
    ElevatedMetro,
    Fountain,
    Mesh,
    MetroCar,
    PlotterRenderer,
    Railway,
    Rotonde,
    StalingradScene,
    SvgRenderer,
    TreeRow,
    Vec3,
    View,
)
from stalingrad.preview import render_preview


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", nargs="?", choices=("save",), default="save")
    parser.add_argument("--output", type=Path, default=Path(__file__).parent / "output")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument(
        "--azimuth", type=float, help="Also export a view from this azimuth in degrees"
    )
    parser.add_argument("--elevation", type=float, default=30)
    parser.add_argument(
        "--portrait", action="store_true", help="Use A4 portrait for the four-view sheet"
    )
    parser.add_argument("--monochrome", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument(
        "--color-reference",
        action="store_true",
        help="Export the earlier shaded study into color_reference/",
    )
    parser.add_argument(
        "--pen-width",
        type=float,
        default=0.18,
        help="SVG display stroke width in mm; plotting uses the path centerline",
    )
    parser.add_argument(
        "--crease-angle", type=float, default=30, help="Minimum crease angle to draw, in degrees"
    )
    parser.add_argument(
        "--no-context", action="store_true", help="Omit surrounding apartment buildings"
    )
    parser.add_argument("--no-trees", action="store_true")
    parser.add_argument("--no-preview", action="store_true")
    parser.add_argument(
        "--sheet-only", action="store_true", help="Omit separate views and component studies"
    )
    args = parser.parse_args()
    if args.color_reference:
        args.output = args.output / "color_reference"
    start = time.monotonic()
    scene = StalingradScene(seed=args.seed, context=not args.no_context, trees=not args.no_trees)
    ground, meshes, reflections = scene.build()
    print(f"Built {sum(len(m.primitives) for m in meshes):,} world faces and lines.")
    renderer_class = SvgRenderer if args.color_reference else PlotterRenderer
    renderer_options = (
        {}
        if args.color_reference
        else {"pen_width": args.pen_width, "crease_angle": args.crease_angle}
    )
    renderer = renderer_class(
        ground,
        meshes,
        reflections=reflections,
        water=scene.canal.water_outline,
        shadows=scene.shadows(),
        **renderer_options,
    )
    suffix = ""
    sheet = args.output / f"stalingrad_four_views_a4{suffix}.svg"
    renderer.sheet(sheet, portrait=args.portrait)
    print(sheet)
    if not args.no_preview:
        preview = render_preview(sheet, 2400)
        if preview:
            print(preview)
    if not args.sheet_only:
        for i, view in enumerate(VIEWS):
            path = args.output / "views" / f"{i + 1:02d}_stalingrad{suffix}.svg"
            renderer.single(path, view)
        components = {
            "rotonde": (Rotonde(position=Vec3(0, 0)), Camera(55, 25)),
            "metro": (ElevatedMetro(), Camera(-65, 20)),
            "metro_underside": (
                ElevatedMetro(Railway(length=48, y_offset=0), spans=3, train=False),
                Camera(55, -12, Vec3(0, 0, 4)),
            ),
            "metro_car": (MetroCar(Vec3(0, 0, 1), cab=1), Camera(35, 18)),
            "fountain": (Fountain(position=Vec3(0, 0)), Camera(40, 40)),
            "trees": (TreeRow(Vec3(-18, 0), Vec3(18, 0), 7), Camera(60, 20)),
        }
        titles = {
            "rotonde": "LA ROTONDE",
            "metro": "LE MÉTRO AÉRIEN",
            "metro_underside": "SOUS LE VIADUC",
            "metro_car": "UNE VOITURE DE LA LIGNE 2",
            "fountain": "LA FONTAINE",
            "trees": "UNE RANGÉE D'ARBRES",
        }
        for name, (component, camera) in components.items():
            detail = renderer_class(Mesh("ground"), [component.build()], **renderer_options)
            path = args.output / "components" / f"{name}{suffix}.svg"
            detail.single(path, View(titles[name], camera))
            if not args.no_preview:
                render_preview(path, 1400)
        canal = Canal()
        detail = renderer_class(
            canal.ground(), [canal.build()], water=canal.water_outline, **renderer_options
        )
        detail.single(
            args.output / "components" / "canal.svg", View("BASSIN ET QUAIS", Camera(45, 50))
        )
        if not args.no_preview:
            render_preview(args.output / "components" / "canal.svg", 1400)
    if args.azimuth is not None:
        path = args.output / f"custom_{args.azimuth:g}_{args.elevation:g}{suffix}.svg"
        renderer.single(path, View("VUE LIBRE", Camera(args.azimuth, args.elevation)))
        if not args.no_preview:
            render_preview(path)
        print(path)
    print(f"Done in {time.monotonic() - start:.1f}s")


if __name__ == "__main__":
    main()
