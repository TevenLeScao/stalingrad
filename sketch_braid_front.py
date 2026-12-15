#!/usr/bin/env python3
"""Render the isolated central underside / frontmost topside A study."""

import argparse
import copy
import pickle
from dataclasses import replace
from pathlib import Path

from stalingrad.braid_design import write_design_settings
from stalingrad.braid_front_study import add_lifted_supports, build_front_a, front_a_design
from stalingrad.canal_export import export_canal
from stalingrad.iteration_cache import source_fingerprint


def main():
    root = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-margins", action="store_true", help="Clip at the exact upper profile")
    parser.add_argument(
        "--more-pillars", action="store_true", help="Add pillars in the open spaces"
    )
    args = parser.parse_args()
    snapshot = root / ".cache/front-a-scene.pkl"
    signature_file = snapshot.with_suffix(".source-key")
    signature = source_fingerprint(root / "stalingrad", ("braid_geometry", "braid_front_study"))
    current_snapshot = (
        snapshot.exists()
        and signature_file.exists()
        and signature_file.read_text().strip() == signature
    )
    if args.no_margins and current_snapshot:
        design = front_a_design()
        with snapshot.open("rb") as stream:
            scene = pickle.load(stream)
    else:
        design, scene = build_front_a(root)
    if args.no_margins:
        design = replace(
            design,
            ink=replace(
                design.ink,
                crossing_gap=0,
                crossing_pen_clearance=False,
                crossing_outline="assembly",
                paired_arches=True,
            ),
        )
    with (root / ".cache/front-a-scene.pkl").open("wb") as stream:
        pickle.dump(scene, stream)
    signature_file.write_text(signature + "\n")
    if args.more_pillars:
        scene = add_lifted_supports(copy.deepcopy(scene))
    name = "front-a-no-margins" if args.no_margins else "front-a"
    if args.more_pillars:
        name += "-more-pillars"
    output = root / "output/braid_center" / name
    export_canal(scene, output, preview_width=2200, detail_sheet=False, ink=design.ink)
    write_design_settings(design, output)
    print(output / "canal_braid_a4.svg")


if __name__ == "__main__":
    main()
