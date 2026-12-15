"""Verify front-A exported ink and make an actual before/after render."""

import argparse
import json
import pickle
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from shapely import union_all
from shapely.geometry import LineString

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from stalingrad.bridge_layers import WholeBridgeVisibility, profile_cells  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-margins", action="store_true")
    args = parser.parse_args()
    output = ROOT / "output/braid_center" / ("front-a-no-margins" if args.no_margins else "front-a")
    with (ROOT / ".cache/front-a-scene.pkl").open("rb") as stream:
        scene = pickle.load(stream)
    ink = json.loads((output / "design.json").read_text())["ink"]
    scene.reference.crossing_outline = ink.get("crossing_outline", "envelope")
    scene.reference.paired_arches = ink.get("paired_arches", False)
    visibility = WholeBridgeVisibility(scene.reference, scene.view.camera, gap=0)
    fit = json.loads((output / "plot_statistics.json").read_text())["projection"]
    tree = ET.parse(output / "canal_braid_a4.svg")
    radius = 0.15 / fit["scale"]
    areas, counts = {}, {}
    for name, mask in visibility.strand_masks.items():
        area, count = 0.0, 0
        for group in tree.iter("{http://www.w3.org/2000/svg}g"):
            if f" / strand {name} / " not in group.get("data-structure", ""):
                continue
            for path in group.iter("{http://www.w3.org/2000/svg}path"):
                values = list(map(float, re.findall(r"-?\d+(?:\.\d+)?", path.get("d"))))
                xy = [
                    ((x - fit["offset_x"]) / fit["scale"], (y - fit["offset_y"]) / fit["scale"])
                    for x, y in zip(values[::2], values[1::2])
                ]
                count += 1
                if mask is not None:
                    checked_mask = (
                        mask.buffer(-radius - 0.001) if args.no_margins else mask.buffer(radius)
                    )
                    area += LineString(xy).buffer(radius).intersection(checked_mask).area
        areas[name], counts[name] = area, count
    junction = scene.reference.junction_spec
    strand = next(s for s in junction.strands if s.name == "A-small-center")
    railway = scene.reference.railways[0]
    profile = union_all(
        [
            p
            for p, d in profile_cells(
                scene.reference,
                scene.view.camera,
                0,
                railway.station_at_parameter(strand.start),
                railway.station_at_parameter(strand.end),
                gap=0,
            )
        ]
    )
    higher = visibility.strand_masks[strand.name]
    foreground_overlap = profile.intersection(higher).area if higher is not None else 0.0
    crossings = []
    for crossing in scene.reference.crossings:
        if crossing.a == 0 and crossing.b == 2 and strand.contains(crossing.ua):
            a = railway.center(crossing.ua)
            canal = scene.canal.path.frame(
                scene.canal.path.source.station_at_parameter(crossing.ub)
            ).origin
            crossings.append(
                dict(
                    a_parameter=crossing.ua,
                    canal_parameter=crossing.ub,
                    canal_above_a=canal.y > a.y,
                    gap=canal.y - a.y,
                )
            )
    center_ab = [
        c
        for c in scene.reference.crossings
        if c.a == 0
        and c.b == 1
        and junction.occurrence(0, c.ua) is not None
        and junction.occurrence(0, c.ua).name == "A-wide-center"
    ]
    arch_rows = {
        str(side): sum(
            1
            for group in tree.iter("{http://www.w3.org/2000/svg}g")
            if f" / strand A-small-center / arch row {side} / side arches"
            in group.get("data-structure", "")
            for path in group.iter("{http://www.w3.org/2000/svg}path")
        )
        for side in (-1, 1)
    }
    report = dict(
        checks_passed=all(v < 1e-8 for v in areas.values())
        and all(counts.values())
        and foreground_overlap < 1e-8
        and len(crossings) == 2
        and all(c["canal_above_a"] for c in crossings)
        and len(center_ab) == 2
        and (not ink.get("paired_arches", False) or all(arch_rows.values())),
        painted_overlap=areas,
        named_paths=counts,
        topside_profile_covered_by_other_metro=foreground_overlap,
        canal_crossings=crossings,
        central_underside_crossings=len(center_ab),
        lifted_topside_arch_rows=arch_rows,
        outline=scene.reference.crossing_outline,
        edge_policy="Exact profile; touching stroke caps covered by the upper outline"
        if args.no_margins
        else "Visible pen clearance",
    )
    (output / "rendered_front_check.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    assert report["checks_passed"]
    comparison = Image.new("RGB", (1880, 750), "white")
    draw = ImageDraw.Draw(comparison)
    font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 28)
    for column, (directory, label) in enumerate(
        (
            (
                output.parent
                / ("front-a-first-no-margins" if args.no_margins else "canal-inverse-left"),
                "Previous envelope / missing arch side" if args.no_margins else "Previous order",
            ),
            (
                output,
                "Actual assembly edges / both arch sides"
                if args.no_margins
                else "Central underside / foreground topside A",
            ),
        )
    ):
        source = Image.open(directory / "canal_braid_a4.png").convert("RGB")
        projection = json.loads((directory / "plot_statistics.json").read_text())["projection"]
        k = source.width / 297

        def page(x, z):
            return (
                (x * projection["scale"] + projection["offset_x"]) * k,
                (-z * projection["scale"] + projection["offset_y"]) * k,
            )

        crop = source.crop((*page(-28, 19), *page(28, -19))).resize(
            (900, 611), Image.Resampling.LANCZOS
        )
        x = 25 + 940 * column
        draw.text((x, 25), label, font=font, fill="black")
        comparison.paste(crop, (x, 90))
        if column == 1:
            crop.save(output / "center.png")
    comparison.save(output / "comparison.png")


if __name__ == "__main__":
    main()
