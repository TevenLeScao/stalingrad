#!/usr/bin/env python3
"""Render the retained experimental presets; the main CLI renders the original."""

import argparse
import json
from pathlib import Path

from stalingrad.braid_design import build_design, symmetry_study, write_design_settings
from stalingrad.canal_export import export_canal


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("output/braid_symmetry"))
    parser.add_argument(
        "--only", choices=[f"{rule}-{n:02d}" for rule in ("point", "axis") for n in (1, 2, 3)]
    )
    parser.add_argument("--clean", action="store_true")
    parser.add_argument("--width", type=int, default=2200)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    for symmetry in ("point", "axis"):
        for number in (1, 2, 3):
            key = f"{symmetry}-{number:02d}"
            if args.only and args.only != key:
                continue
            design = symmetry_study(symmetry, number, clean=args.clean)
            scene = build_design(root, design)
            output = root / args.output / key
            path, _ = export_canal(
                scene, output, preview_width=args.width, detail_sheet=False, ink=design.ink
            )
            write_design_settings(design, output)
            print(path, flush=True)
    reports = [
        json.loads(p.read_text())
        for p in sorted((root / args.output).glob("*/braid_symmetry_report.json"))
    ]
    reports.sort(key=lambda r: (r["rule"] != "point", r["key"]))
    (root / args.output / "variants.json").write_text(json.dumps(reports, indent=2) + "\n")


if __name__ == "__main__":
    main()
