"""Plotter-ready stroke order for a finished black-line SVG.

The artwork SVG remains the source of truth. This pass only joins strokes whose
ends meet and orders them to reduce pen-up travel, so geometry changes made
upstream reach the plotting file whenever the artwork is exported again.
"""

import argparse
import math
import xml.etree.ElementTree as ET
from collections import defaultdict, deque
from pathlib import Path

import numpy as np
from shapely.geometry import LineString, box

from .metro_export import validate_plot
from .svg import SVG_HEADER, num, parse_polyline_path

SVG = "{http://www.w3.org/2000/svg}"
JOIN_TOLERANCE = 0.01


def read_paths(svg):
    root = ET.parse(svg).getroot()
    return root, [parse_polyline_path(node.attrib["d"]) for node in root.iter(SVG + "path")]


def ink_length(paths):
    return sum(math.dist(a, b) for path in paths for a, b in zip(path, path[1:]))


def pen_up_length(paths, origin=None):
    total = sum(math.dist(a[-1], b[0]) for a, b in zip(paths, paths[1:]))
    if origin is not None and paths:
        total += math.dist(origin, paths[0][0]) + math.dist(paths[-1][-1], origin)
    return total


def join_paths(paths, tolerance=JOIN_TOLERANCE):
    """Chain strokes whose endpoints meet, reversing a stroke when needed."""
    paths = [tuple(map(tuple, path)) for path in paths if len(path) >= 2]
    buckets = defaultdict(list)

    def cell(point):
        return (math.floor(point[0] / tolerance), math.floor(point[1] / tolerance))

    for index, path in enumerate(paths):
        for side, point in ((0, path[0]), (1, path[-1])):
            buckets[cell(point)].append((index, side))
    used = [False] * len(paths)

    def nearest(point):
        x, y = cell(point)
        best = None
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for index, side in buckets.get((x + dx, y + dy), ()):
                    if used[index]:
                        continue
                    distance = math.dist(point, paths[index][-side])
                    if distance <= tolerance and (best is None or (distance, index) < best[:2]):
                        best = (distance, index, side)
        return best

    chains = []
    for start, path in enumerate(paths):
        if used[start]:
            continue
        used[start] = True
        chain = deque([path])
        while match := nearest(chain[-1][-1]):
            _, index, side = match
            used[index] = True
            chain.append(paths[index] if side == 0 else paths[index][::-1])
        while match := nearest(chain[0][0]):
            _, index, side = match
            used[index] = True
            chain.appendleft(paths[index] if side == 1 else paths[index][::-1])
        points = list(chain[0])
        for piece in list(chain)[1:]:
            points.extend(piece[1:] if math.dist(points[-1], piece[0]) < 1e-9 else piece)
        chains.append(points)
    return chains


def order_paths(paths, origin=(0.0, 0.0), passes=250):
    """Greedy nearest-neighbour order, refined by reversible two-opt moves."""
    remaining = [list(path) for path in paths]
    if not remaining:
        return []
    starts = np.array([path[0] for path in remaining], dtype=float)
    ends = np.array([path[-1] for path in remaining], dtype=float)
    available = np.ones(len(remaining), dtype=bool)
    position = np.asarray(origin, dtype=float)
    ordered = []
    for _ in remaining:
        to_start = np.linalg.norm(starts - position, axis=1)
        to_end = np.linalg.norm(ends - position, axis=1)
        to_start[~available] = np.inf
        to_end[~available] = np.inf
        first, last = int(to_start.argmin()), int(to_end.argmin())
        if to_start[first] <= to_end[last]:
            index, path = first, remaining[first]
        else:
            index, path = last, remaining[last][::-1]
        available[index] = False
        ordered.append(path)
        position = np.asarray(path[-1], dtype=float)

    # Fixed origin nodes make the first and last pen-up moves part of the tour.
    starts = np.array([origin] + [path[0] for path in ordered] + [origin], dtype=float)
    ends = np.array([origin] + [path[-1] for path in ordered] + [origin], dtype=float)
    count = len(ordered)
    for _ in range(passes):
        improved = False
        for first in range(1, count + 1):
            last = np.arange(first, count + 1)
            delta = (
                np.linalg.norm(ends[last] - ends[first - 1], axis=1)
                + np.linalg.norm(starts[last + 1] - starts[first], axis=1)
                - np.linalg.norm(starts[first] - ends[first - 1])
                - np.linalg.norm(starts[last + 1] - ends[last], axis=1)
            )
            choice = int(delta.argmin())
            if delta[choice] >= -1e-9:
                continue
            last = first + choice
            ordered[first - 1 : last] = [path[::-1] for path in reversed(ordered[first - 1 : last])]
            reversed_starts = ends[first : last + 1][::-1].copy()
            ends[first : last + 1] = starts[first : last + 1][::-1]
            starts[first : last + 1] = reversed_starts
            improved = True
        if not improved:
            break
    return ordered


def crop_paths(paths, rectangle, margin=5.0):
    x, y, width, height = rectangle
    window = box(x, y, x + width, y + height)
    cropped = []
    for path in paths:
        pieces = LineString(path).intersection(window)
        for piece in getattr(pieces, "geoms", [pieces]):
            if piece.geom_type == "LineString" and piece.length > 0:
                cropped.append([(px - x + margin, py - y + margin) for px, py in piece.coords])
    return cropped, width + 2 * margin, height + 2 * margin


def write_plot_svg(destination, paths, *, width, height, pen_width, source_name):
    body = "".join(
        f'<path d="M {" L ".join(f"{num(x)},{num(y)}" for x, y in path)}"/>' for path in paths
    )
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        f"""<?xml version="1.0" encoding="UTF-8"?>
<svg {SVG_HEADER} width="{num(width)}mm" height="{num(height)}mm" viewBox="0 0 {num(width)} {num(height)}" fill="none" stroke="#000000" stroke-width="{num(pen_width)}" stroke-linecap="round" stroke-linejoin="round">
<title>Stalingrad — pen-plotter order</title>
<desc>Generated from {source_name}. Same visible lines as the artwork, joined at shared endpoints and ordered for less pen-up travel.</desc>
<g id="plot-order" inkscape:groupmode="layer" inkscape:label="1 Pen">{body}</g>
</svg>
""",
        encoding="utf-8",
    )


def write_plot_order(source, destination=None, *, tolerance=JOIN_TOLERANCE, crop=None):
    """Write the plotter copy of an exported SVG and verify that no ink was lost."""
    source = Path(source)
    destination = Path(destination or source.with_name(source.stem + "_plot.svg"))
    root, paths = read_paths(source)
    width = float(root.attrib["width"].removesuffix("mm"))
    height = float(root.attrib["height"].removesuffix("mm"))
    pen_width = float(root.attrib["stroke-width"])
    if crop is not None:
        paths, width, height = crop_paths(paths, crop)
    origin = (0.0, 0.0)
    source_ink = ink_length(paths)
    source_pen_up = pen_up_length(paths, origin)
    joined = join_paths(paths, tolerance)
    ordered = order_paths(joined, origin)
    plot_ink = ink_length(ordered)
    source_segments = sum(len(path) - 1 for path in paths)
    plot_segments = sum(len(path) - 1 for path in ordered)
    connectors = plot_segments - source_segments
    if connectors < 0 or abs(plot_ink - source_ink) > connectors * tolerance + 1e-6:
        raise ValueError("Plot ordering changed the drawn ink")
    write_plot_svg(
        destination,
        ordered,
        width=width,
        height=height,
        pen_width=pen_width,
        source_name=source.name,
    )
    validate_plot(destination)
    return {
        "file": destination.name,
        "source_paths": len(paths),
        "plot_paths": len(ordered),
        "drawn_mm": round(plot_ink, 3),
        "source_pen_up_mm": round(source_pen_up, 1),
        "plot_pen_up_mm": round(pen_up_length(ordered, origin), 1),
        "join_tolerance_mm": tolerance,
        "joined_endpoint_gaps": connectors,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument(
        "--crop",
        nargs=4,
        type=float,
        metavar=("X", "Y", "WIDTH", "HEIGHT"),
        help="Write a same-scale test patch in millimetres",
    )
    args = parser.parse_args()
    output = args.output
    if output is None and args.crop is not None:
        _, _, width, height = args.crop
        output = args.source.with_name(f"{args.source.stem}_test_{num(width)}x{num(height)}mm.svg")
    report = write_plot_order(args.source, output, crop=args.crop)
    print(
        f"{report['file']}: {report['source_paths']} -> {report['plot_paths']} strokes; "
        f"pen-up travel {report['source_pen_up_mm'] / 1000:.1f} m -> "
        f"{report['plot_pen_up_mm'] / 1000:.1f} m"
    )


if __name__ == "__main__":
    main()
