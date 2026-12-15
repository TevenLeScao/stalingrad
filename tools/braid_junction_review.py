"""Inspect exported ink for every occurrence in the central junction."""

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from shapely.geometry import LineString

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from stalingrad.braid_design import (  # noqa: E402
    ORIGINAL_DESIGN,
    build_design,
    center_a_under_b_whole_study,
)
from stalingrad.braid_geometry import (  # noqa: E402
    flattened_reference,
    lifted_reference,
    mesh_parameters,
)
from stalingrad.bridge_layers import WholeBridgeVisibility  # noqa: E402
from stalingrad.knot_junction import junction_depths  # noqa: E402
from stalingrad.metro_export import validate_plot  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, default=ROOT / "output/braid_center/consistent-three-way"
    )
    parser.add_argument("--before", default="a-under-b-whole")
    args = parser.parse_args()
    output = args.output.resolve()
    baseline = build_design(ROOT, ORIGINAL_DESIGN)
    reference = flattened_reference(baseline, bank_degrees=6)
    junction = center_a_under_b_whole_study().junction
    reference.junction_spec = junction
    reference = lifted_reference(
        reference, junction_depths(reference, junction), mesh_parameters(reference)
    )
    visibility = WholeBridgeVisibility(reference, reference.view.camera, gap=0)
    stats = json.loads((output / "plot_statistics.json").read_text())
    fit = stats["projection"]
    radius = stats["pen_width_mm"] / 2 / fit["scale"]
    tree = ET.parse(output / "canal_braid_a4.svg")
    overlaps, counts = {}, {}
    for name, mask in visibility.strand_masks.items():
        area, count = 0.0, 0
        for group in tree.iter("{http://www.w3.org/2000/svg}g"):
            if f" / strand {name} / " not in group.get("data-structure", ""):
                continue
            for path in group.iter("{http://www.w3.org/2000/svg}path"):
                values = list(map(float, re.findall(r"-?\d+(?:\.\d+)?", path.get("d"))))
                points = [
                    (
                        (x - fit["offset_x"]) / fit["scale"],
                        (y - fit["offset_y"]) / fit["scale"],
                    )
                    for x, y in zip(values[::2], values[1::2])
                ]
                count += 1
                if mask is not None:
                    area += LineString(points).buffer(radius).intersection(mask.buffer(radius)).area
        overlaps[name], counts[name] = area, count
    report = dict(
        checks_passed=all(v < 1e-8 for v in overlaps.values()) and all(counts.values()),
        painted_ink_overlap_with_higher_strands=overlaps,
        named_paths=counts,
    )
    (output / "rendered_junction_check.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    assert report["checks_passed"]
    validate_plot(output / "canal_braid_a4.svg", min_fragment=0.55)

    comparison = Image.new("RGB", (1640, 750), "white")
    draw = ImageDraw.Draw(comparison)
    font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 26)
    for column, (folder, label) in enumerate(
        ((args.before, "Previous crossings"), (output.name, "Current crossings"))
    ):
        directory = output.parent / folder
        source = Image.open(directory / "canal_braid_a4.png").convert("RGB")
        projection = json.loads((directory / "plot_statistics.json").read_text())["projection"]
        k = source.width / 297

        def page(x, z):
            return (
                (x * projection["scale"] + projection["offset_x"]) * k,
                (-z * projection["scale"] + projection["offset_y"]) * k,
            )

        crop = source.crop((*page(-23, 17), *page(17, -16))).resize(
            (780, 644), Image.Resampling.LANCZOS
        )
        x = 25 + 820 * column
        draw.text((x, 25), label, font=font, fill="black")
        comparison.paste(crop, (x, 75))
        if column == 1:
            crop.save(output / "center.png")
    comparison.save(output / "comparison.png")

    loops = Image.new("RGB", (1640, 750), "white")
    draw = ImageDraw.Draw(loops)
    for column, (bounds, label) in enumerate(
        (
            ((-29, 6, -5, -17), "Left loop / canal over left, under right"),
            ((5, 17, 29, -6), "Opposite loop / inverse order"),
        )
    ):
        source = Image.open(output / "canal_braid_a4.png").convert("RGB")
        k = source.width / 297
        x0, z0, x1, z1 = bounds
        box = (
            (x0 * fit["scale"] + fit["offset_x"]) * k,
            (-z0 * fit["scale"] + fit["offset_y"]) * k,
            (x1 * fit["scale"] + fit["offset_x"]) * k,
            (-z1 * fit["scale"] + fit["offset_y"]) * k,
        )
        crop = source.crop(box).resize((672, 644), Image.Resampling.LANCZOS)
        x = 25 + 820 * column
        draw.text((x, 25), label, font=font, fill="black")
        loops.paste(crop, (x, 75))
    loops.save(output / "canal_loops.png")


if __name__ == "__main__":
    main()
