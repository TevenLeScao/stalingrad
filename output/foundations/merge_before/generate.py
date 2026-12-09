"""Five independent composition sketches, based on a saved braid SVG.

No imports or writes to the Stalingrad modules under active refactoring.
Run with the project's Python environment. All saved drawings are unfilled paths.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import re
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
from shapely import union_all
from shapely.geometry import LineString, Point, Polygon, box

HERE = Path(__file__).resolve().parent
SNAPSHOT = HERE / "snapshot"
NS = "{http://www.w3.org/2000/svg}"
INKNS = "http://www.inkscape.org/namespaces/inkscape"
SPEC = importlib.util.spec_from_file_location("study_stroke_font", SNAPSHOT / "stroke_font.py")
FONT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(FONT)


def parts(g):
    if g.is_empty:
        return []
    if g.geom_type == "LineString":
        return [g]
    return [p for item in getattr(g, "geoms", []) for p in parts(item)]


def parse(d):
    n = list(map(float, re.findall(r"-?\d+(?:\.\d+)?", d)))
    return list(zip(n[::2], n[1::2]))


def path_string(coords):
    return "M " + " L ".join(f"{x:.3f},{y:.3f}" for x, y in coords)


def paths_markup(lines):
    return "".join(
        f'<path d="{path_string(line.coords)}"/>' for line in lines if line.length > 0.35
    )


class Drawing:
    def __init__(self):
        self.lines = []

    def line(self, points):
        if len(points) > 1:
            self.lines.append(LineString(points))

    def rect(self, x, y, w, h):
        self.line([(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)])

    def ellipse(self, x, y, rx, ry, start=0, end=math.tau, n=48):
        self.line(
            [(x + rx * math.cos(t), y + ry * math.sin(t)) for t in np.linspace(start, end, n)]
        )

    def add(self, other):
        self.lines.extend(other.lines)

    def clip(self, shape):
        self.lines = [part for line in self.lines for part in parts(line.intersection(shape))]
        return self

    def avoid(self, shape):
        self.lines = [part for line in self.lines for part in parts(line.difference(shape))]
        return self


def rotonde(x, y, w=28, h=22):
    """Sparse front/oblique architectural silhouette at a plotting-friendly scale."""
    d = Drawing()
    roof = y - h * 0.85
    rx, ry = w * 0.34, h * 0.075
    d.ellipse(x, roof, rx, ry)
    d.ellipse(x, roof + 0.65, rx + 0.3, ry)
    d.ellipse(x, roof, w * 0.10, h * 0.025)
    for i in range(10):
        t = i * math.tau / 10
        d.line(
            [
                (x + w * 0.11 * math.cos(t), roof + h * 0.026 * math.sin(t)),
                (x + rx * math.cos(t), roof + ry * math.sin(t)),
            ]
        )
    for side in (-1, 1):
        d.line([(x + side * rx, roof), (x + side * rx, y - h * 0.31)])
    d.ellipse(x, y - h * 0.31, rx, ry * 0.65, 0, math.pi, n=25)
    d.ellipse(x, y - h * 0.57, rx, ry * 0.7, 0, math.pi, n=25)
    for xx in np.linspace(x - w * 0.25, x + w * 0.25, 5):
        d.rect(xx - 0.35, roof + h * 0.16, 0.7, h * 0.06)
    # Seven Tuscan shafts and six semicircular openings.
    shafts = np.linspace(x - w * 0.29, x + w * 0.29, 7)
    z0, z1 = y - h * 0.49, y - h * 0.30
    for xx in shafts:
        d.line([(xx - 0.28, z0), (xx - 0.28, z1), (xx + 0.28, z1), (xx + 0.28, z0)])
        d.line([(xx - 0.5, z0), (xx + 0.5, z0)])
    for a, b in zip(shafts, shafts[1:]):
        mid = (a + b) / 2
        d.ellipse(mid, z0 + 0.6, (b - a) / 2 - 0.3, 0.9, math.pi, math.tau, n=13)
    # Lower portico, triangular fronton, and six clear columns.
    left, right = x - w / 2, x + w / 2
    ped = y - h * 0.20
    d.line([(left, ped), (x, ped - h * 0.105), (right, ped), (left, ped)])
    d.line([(left - 0.5, ped + 0.55), (right + 0.5, ped + 0.55)])
    for xx in np.linspace(left + 1.1, right - 1.1, 6):
        d.rect(xx - 0.4, ped + 0.8, 0.8, y - ped - 0.8)
        d.line([(xx - 0.65, y), (xx + 0.65, y)])
    d.line([(left - 0.8, y + 0.65), (right + 0.8, y + 0.65)])
    d.line([(left - 1, y + 1.2), (right + 1, y + 1.2)])
    return d


def tree(x, y, h=8, w=3.5, seed=1):
    d = Drawing()
    rng = np.random.default_rng(seed)
    pts = []
    for i, t in enumerate(np.linspace(0, math.tau, 13)):
        k = 1 + rng.uniform(-0.1, 0.1)
        pts.append((x + w * 0.5 * math.cos(t) * k, y - h * 0.57 + h * 0.4 * math.sin(t) * k))
    pts[-1] = pts[0]
    d.line(pts)
    d.line([(x, y), (x, y - h * 0.66)])
    d.line([(x, y - h * 0.35), (x - w * 0.3, y - h * 0.60), (x - w * 0.16, y - h * 0.78)])
    d.line([(x, y - h * 0.47), (x + w * 0.3, y - h * 0.72)])
    d.line([pts[2], (x, y - h * 0.5), pts[7]])
    d.line([pts[9], (x + w * 0.1, y - h * 0.6), pts[0]])
    return d


def fountain(x, y, w=12):
    d = Drawing()
    d.line([(x - w / 2, y), (x, y - w * 0.22), (x + w / 2, y), (x, y + w * 0.22), (x - w / 2, y)])
    d.line([(x - w / 2, y + 0.5), (x, y + w * 0.22 + 0.5), (x + w / 2, y + 0.5)])
    d.ellipse(x, y, w * 0.15, w * 0.06, n=28)
    for i in (-1, 0, 1):
        xx = x + i * w * 0.2
        d.line(
            [
                (xx - w * 0.16, y + 0.2),
                (xx - w * 0.11, y - w * 0.14),
                (xx, y - w * 0.21),
                (xx + w * 0.11, y - w * 0.14),
                (xx + w * 0.16, y + 0.2),
            ]
        )
    return d


def basin(x, y, w=42, h=15):
    d = Drawing()
    quad = Polygon([(x, y), (x + w, y + 6), (x + w - 8, y + h), (x - 8, y + h - 6)])
    d.line(list(quad.exterior.coords))
    d.line([(x - 1, y - 1), (x + w + 1, y + 5)])
    for yy in np.arange(y + 2, y + h, 1.8):
        for xx in np.arange(x - 7, x + w, 8):
            for p in parts(LineString([(xx, yy), (xx + 4, yy)]).intersection(quad)):
                d.lines.append(p)
    return d


def roof_plan(x, y, r=22):
    d = Drawing()
    for radius in (r, r - 1, r * 0.28):
        d.ellipse(x, y, radius, radius, n=72)
    for i in range(16):
        a = i * math.tau / 16
        d.line(
            [
                (x + r * 0.31 * math.cos(a), y + r * 0.31 * math.sin(a)),
                (x + (r - 1.2) * math.cos(a), y + (r - 1.2) * math.sin(a)),
            ]
        )
    for side in (-1, 1):
        d.rect(x + side * (r + 2) - 2, y - 6, 4, 12)
        d.rect(x - 6, y + side * (r + 2) - 2, 12, 4)
    return d


def fit_guides(groups):
    anchors = json.loads((SNAPSHOT / "anchors.json").read_text())["routes"]
    a, b = [], []
    for i in range(3):
        lines = groups[f"{i + 1:02d} / METRO ORBIT / metro train"]
        pts = [p for line in lines for p in line.coords]
        tx = (min(p[0] for p in pts) + max(p[0] for p in pts)) / 2
        ty = (min(p[1] for p in pts) + max(p[1] for p in pts)) / 2
        ix, iy = anchors[i]["image_position"]
        a.extend([(ix, 1, 0), (iy, 0, 1)])
        b.extend((tx, ty))
    s, ox, oy = np.linalg.lstsq(np.array(a), np.array(b), rcond=None)[0]
    raw = json.loads((SNAPSHOT / "guides.json").read_text())["routes"]
    guides = []
    for route in raw:
        p = np.array(route["points"])
        f = np.fft.rfftfreq(len(p)) * len(p)
        p = np.fft.irfft(
            np.fft.rfft(p, axis=0) * np.exp(-0.5 * (f / 48) ** 2)[:, None], n=len(p), axis=0
        )
        p = p * s + [ox, oy]
        guides.append(LineString(np.vstack((p, p[0]))))
    return guides


def boat(x, y, angle=0, length=12):
    d = Drawing()
    d.line(
        [
            (-length / 2, 0),
            (-length / 2 + 2, -1.6),
            (length / 2 - 2, -1.6),
            (length / 2, 0),
            (length / 2 - 2, 1.6),
            (-length / 2 + 2, 1.6),
            (-length / 2, 0),
        ]
    )
    d.rect(-length / 2 + 2, -1.1, length - 4, 2.2)
    for xx in np.arange(-length / 2 + 3, length / 2 - 2, 2):
        d.line([(xx, -1.1), (xx, 1.1)])
    c, s = math.cos(angle), math.sin(angle)
    d.lines = [
        LineString([(x + c * px - s * py, y + s * px + c * py) for px, py in line.coords])
        for line in d.lines
    ]
    return d


def colonnade(curve, zone):
    """Stone shafts and arches replace an iron truss along one return."""
    d = Drawing()
    positions = []
    for distance in np.arange(0, curve.length, 3.8):
        p = curve.interpolate(distance)
        if zone.contains(p):
            positions.append(distance)
    runs = []
    for distance in positions:
        if not runs or distance - runs[-1][-1] > 4.1:
            runs.append([distance])
        else:
            runs[-1].append(distance)

    def frame(s):
        p = curve.interpolate(s % curve.length)
        q = curve.interpolate((s + 0.2) % curve.length)
        v = np.array([q.x - p.x, q.y - p.y])
        v /= np.linalg.norm(v)
        n = np.array([-v[1], v[0]])
        if n.dot(np.array([p.x - 116, p.y - 57])) < 0:
            n = -n
        return np.array([p.x, p.y]), v, n

    for run in runs:
        if len(run) < 3:
            continue
        for offset in (2.0, 6.5, 7.0):
            pts = []
            for s in np.linspace(run[0], run[-1], len(run) * 6):
                p, t, n = frame(s)
                pts.append(p + n * offset)
            d.line(pts)
        for s in run:
            p, t, n = frame(s)
            for shift in (-0.35, 0.35):
                d.line([p + t * shift + n * 2, p + t * shift + n * 6.3])
            d.line([p - t * 0.75 + n * 6.3, p + t * 0.75 + n * 6.3])
            d.line([p - t * 0.65 + n * 2.2, p + t * 0.65 + n * 2.2])
        for a, b in zip(run, run[1:]):
            pts = []
            for u in np.linspace(0, 1, 15):
                p, t, n = frame(a + (b - a) * u)
                pts.append(p + n * (3.9 + 1.25 * math.sin(math.pi * u)))
            d.line(pts)
        # A single fronton hints at the portico without introducing a miniature building.
        mid = run[len(run) // 2]
        p, t, n = frame(mid)
        d.line([p - t * 6 + n * 7, p + n * 10.6, p + t * 6 + n * 7])
    return d


def main():
    root = ET.parse(SNAPSHOT / "braid.svg").getroot()
    groups = {}
    for g in root.iter(NS + "g"):
        label = g.attrib.get("data-structure")
        if label:
            groups[label] = [LineString(parse(p.attrib["d"])) for p in g.findall(NS + "path")]
    guides = fit_guides(groups)
    frame = box(8, 17, 289, 196)
    braid_ink = union_all([line for lines in groups.values() for line in lines]).buffer(0.28)
    deck_areas = union_all([curve.buffer(3.0) for curve in guides])
    definitions = {}
    routes = {}
    for i in range(3):
        lines = [
            line for name, ls in groups.items() if name.startswith(f"{i + 1:02d} /") for line in ls
        ]
        routes[i] = lines
        definitions[f"route-{i + 1}"] = paths_markup(lines)
    definitions["frame"] = paths_markup([LineString(frame.exterior.coords)])

    # 1. A modest complete square in the generous upper-left return.
    island = Drawing()
    island.add(rotonde(75.5, 54, 23, 20))
    island.add(fountain(77, 62.5, 11))
    island.line([(61, 55.5), (86, 57), (87, 66), (66, 66)])
    for i, (x, y) in enumerate(((62.5, 56), (65, 65), (87, 56), (86, 66))):
        island.add(tree(x, y, 6.6, 3, i + 10))
    # One quiet grove echoes the other end of the braid.
    for i in range(4):
        island.add(tree(222 + i * 3.4, 172 - i * 0.6, 8, 3, i + 20))
    island.avoid(braid_ink).clip(frame)
    definitions["island"] = paths_markup(island.lines)

    # 2. Water runs in a closed canal ribbon beneath the remaining two metros.
    canal = Drawing()
    curve = guides[1]
    other_decks = union_all([guides[0].buffer(3), guides[2].buffer(3)])
    water = curve.buffer(2.05)
    wx0, wy0, wx1, wy1 = water.bounds
    for yy in np.arange(wy0, wy1, 1.4):
        for xx in np.arange(wx0, wx1, 5.5):
            for p in parts(LineString([(xx, yy), (xx + 2.4, yy)]).intersection(water)):
                canal.lines.append(p)
    # Quay rectangles are placed by distance, not by parameter.
    for s in np.arange(0, curve.length, 8):
        p, q = curve.interpolate(s), curve.interpolate(s + 0.2)
        if 72 < p.y < 154:
            continue
        v = np.array([q.x - p.x, q.y - p.y])
        v /= np.linalg.norm(v)
        n = np.array([-v[1], v[0]])
        center = np.array([p.x, p.y])
        canal.line(
            [
                center + n * 2.1 - v * 1.4,
                center + n * 3.3 - v * 1.4,
                center + n * 3.3 + v * 1.4,
                center + n * 2.1 + v * 1.4,
            ]
        )
    canal.avoid(other_decks).clip(frame)
    # Use the snapshot's visible girder contours as the canal banks, retaining
    # the original crossing order while the interior detail becomes water.
    canal.lines.extend(groups["02 / METRO ORBIT / girder outlines"])
    s = curve.project(Point(186.5, 180.6))
    p, q = curve.interpolate(s), curve.interpolate(s + 0.3)
    boat_detail = boat(p.x, p.y, math.atan2(q.y - p.y, q.x - p.x), 12)
    canal.avoid(union_all(boat_detail.lines).convex_hull.buffer(0.45))
    canal.add(boat_detail)
    definitions["canal"] = paths_markup(canal.lines)

    # 3. Cropped urban fragments colonise the unoccupied paper edges.
    edges = Drawing()
    edges.add(rotonde(260, 56, 40, 29))
    for i in range(8):
        edges.add(tree(216 + i * 9, 80, 10 + (i % 3), 4.7, 40 + i))
    edges.add(basin(23, 168, 63, 24))
    edges.add(fountain(48, 163, 16))
    for i in range(7):
        edges.add(tree(17 + i * 10, 167, 13, 5, 70 + i))
    # Portico fragments, rather than another complete building at the lower edge.
    edges.line([(14, 128), (55, 128), (34.5, 119), (14, 128)])
    edges.line([(13, 129), (56, 129)])
    for x in np.arange(16, 56, 7):
        edges.rect(x, 130, 1.1, 13)
    edges.line([(12, 145), (57, 145)])
    edges.avoid(braid_ink).clip(frame)
    definitions["edge-city"] = paths_markup(edges.lines)

    # 4. The existing upper loop acquires the Rotonde's architectural grammar.
    stone_zone = box(87, 23, 145, 62)
    retained = []
    for label, lines in groups.items():
        if not label.startswith("02 /"):
            continue
        replace = label.endswith(("side arches", "truss bracing", "evenly spaced sleepers"))
        retained.extend(p for line in lines for p in parts(line.difference(stone_zone)) if replace)
        if not replace:
            retained.extend(lines)
    definitions["stone-route-2"] = paths_markup(retained)
    stone = colonnade(guides[1], stone_zone)
    stone.avoid(union_all([guides[0].buffer(2.7), guides[2].buffer(2.7)])).clip(frame)
    definitions["stone"] = paths_markup(stone.lines)

    # 5. One large Rotonde is split into plan, facade and section.
    fragments = Drawing()
    fragments.add(roof_plan(169, 56, 23))
    front = rotonde(69, 143, 60, 38)
    front.clip(box(32, 124, 108, 148))  # retain the big portico, remove the drum here
    fragments.add(front)
    side = rotonde(221, 153, 49, 43)
    side.clip(box(207, 110, 246, 146))  # a cut cylinder / arcade, not a complete second building
    side.line([(207, 111), (207, 145)])
    side.line([(214, 115), (214, 139), (227, 139)])
    fragments.add(side)
    # Broken paving axes tie the three differently oriented fragments together.
    fragments.line([(106, 143), (133, 136)])
    fragments.line([(140, 128), (164, 91)])
    fragments.line([(191, 79), (209, 100)])
    fragments.avoid(deck_areas).clip(frame)
    definitions["fragments"] = paths_markup(fragments.lines)

    variants = [
        ("01-loop-islands", "LOOP ISLANDS", ["route-1", "route-2", "route-3", "island", "frame"]),
        ("02-canal-strand", "A CANAL STRAND", ["canal", "route-1", "route-3", "frame"]),
        (
            "03-city-at-the-edges",
            "CITY AT THE EDGES",
            ["route-1", "route-2", "route-3", "edge-city", "frame"],
        ),
        (
            "04-stone-metamorphosis",
            "STONE METAMORPHOSIS",
            ["route-1", "stone-route-2", "route-3", "stone", "frame"],
        ),
        (
            "05-three-views-one-rotonde",
            "THREE VIEWS / ONE ROTONDE",
            ["fragments", "route-1", "route-2", "route-3", "frame"],
        ),
    ]
    for name, title, refs in variants:
        label = paths_markup(
            [LineString(p) for p in FONT.stroke_text("STALINGRAD / " + title, 8, 6, 3.5)]
        )
        body = label + "".join(f'<g id="{ref}">{definitions[ref]}</g>' for ref in refs)
        svg = f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="297mm" height="210mm" viewBox="0 0 297 210" fill="none" stroke="#000000" stroke-width=".3" stroke-linecap="round" stroke-linejoin="round">
<title>{title}</title><desc>Composition proposal; sparse symbolic architectural additions to the saved metro braid. All marks are black pen paths.</desc>{body}</svg>"""
        path = HERE / (name + ".svg")
        path.write_text(svg)
        subprocess.run(
            [
                "rsvg-convert",
                "-b",
                "white",
                "-w",
                "1800",
                "-o",
                str(path.with_suffix(".png")),
                str(path),
            ],
            check=True,
        )
    (HERE / "gallery-data.json").write_text(
        json.dumps({"definitions": definitions, "variants": variants})
    )
    (HERE / "source-record.json").write_text(
        json.dumps(
            {
                "source": "output/three_body/three_body_metro_a4.svg",
                "snapshot_sha256": hashlib.sha256(
                    (SNAPSHOT / "braid.svg").read_bytes()
                ).hexdigest(),
                "note": "Independent proposal files only. The shared generator and refactored modules were not edited.",
            },
            indent=2,
        )
    )
    print("Generated five independent, lines-only A4 composition studies.")


if __name__ == "__main__":
    main()
