#!/usr/bin/env python3
"""A local original-based study: A under B at center, with modest B banking."""

import argparse
from pathlib import Path

from stalingrad.braid_design import (
    build_design,
    center_a_over_b_study,
    center_a_under_b_whole_study,
    center_canal_inverse_study,
    write_design_settings,
)
from stalingrad.canal_export import export_canal


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--above-b",
        action="store_true",
        help="Broad A above B with whole-bridge crossing occlusion",
    )
    parser.add_argument(
        "--whole-bridge", action="store_true", help="Keep whole-bridge visibility when A is below B"
    )
    parser.add_argument("--bank-degrees", type=float, default=6)
    parser.add_argument(
        "--canal-inverse-left",
        action="store_true",
        help="Canal above the left B occurrence and below the right in the left loop",
    )
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()
    output = args.output or Path(
        "output/braid_center/canal-inverse-left"
        if args.canal_inverse_left
        else "output/braid_center/a-over-b-whole"
        if args.above_b
        else "output/braid_center/a-under-b-whole"
    )
    preset = center_a_over_b_study if args.above_b else center_a_under_b_whole_study
    if args.canal_inverse_left:
        preset = center_canal_inverse_study
    design = preset(args.bank_degrees)
    scene = build_design(Path(__file__).resolve().parent, design)
    path, _ = export_canal(scene, output, preview_width=2200, detail_sheet=False, ink=design.ink)
    write_design_settings(design, output)
    print(path)


if __name__ == "__main__":
    main()
