"""Convert a TBO3 three-body orbit into the model-coordinate trajectory format."""

import argparse
import json
from pathlib import Path

from stalingrad.trajectories import sample_timed_orbit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--name")
    parser.add_argument("--samples", type=int, default=512)
    parser.add_argument("--scale", type=float, default=40)
    parser.add_argument("--phase", type=float, default=0)
    parser.add_argument("--source-url", default="")
    args = parser.parse_args()
    try:
        source = sample_timed_orbit(
            args.input, name=args.name, samples=args.samples, scale=args.scale, phase=args.phase
        )
    except (ValueError, OSError) as error:
        parser.error(str(error))
    data = {
        "schema_version": 1,
        "name": source.name,
        "source_url": args.source_url,
        "period": source.period,
        "phase": source.phase,
        "normal_sides": list(source.normal_sides),
        "requires_weaving": source.requires_weaving,
        "curves": [curve.tolist() for curve in source.curves],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")
    print(args.output)


if __name__ == "__main__":
    main()
