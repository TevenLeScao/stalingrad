#!/usr/bin/env python3
"""Compare twist placements or render the accepted combined composition."""

import argparse
from pathlib import Path

from stalingrad.canal_placements import generate_outer_and_central, generate_placements

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "output/canal_braid/twist_placements")
    parser.add_argument(
        "--sheet-only", action="store_true", help="Reuse existing validated variants"
    )
    parser.add_argument("--no-preview", action="store_true")
    parser.add_argument(
        "--outer-plus-central",
        action="store_true",
        help="Render the current outer-bend and long central turns",
    )
    args = parser.parse_args()
    if args.outer_plus_central:
        print(
            generate_outer_and_central(
                ROOT,
                args.output / "04-outer-and-central",
                preview_width=None if args.no_preview else 2200,
            )
        )
        return
    print(
        generate_placements(
            ROOT,
            args.output,
            sheet_only=args.sheet_only,
            preview_width=None if args.no_preview else 1800,
        )
    )


if __name__ == "__main__":
    main()
