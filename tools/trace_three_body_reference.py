"""One-time trace of the supplied orbit image; runtime drawing uses the JSON.

Run with ``uv run --with pillow --with scikit-image python tools/trace_three_body_reference.py``.
Image crossings are connected by their tangents, then inspected as three routes.
"""

import itertools
import json
from collections import defaultdict
from pathlib import Path

import networkx as nx
import numpy as np
from PIL import Image
from scipy.ndimage import binary_dilation, gaussian_filter1d, label
from skimage.morphology import skeletonize

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "references" / "three_body" / "orbit_reference.png"


def main():
    a = np.array(Image.open(SOURCE).convert("RGB"))
    mask = (a[:, :, 0] > 220) & (a[:, :, 1] > 170) & (a[:, :, 2] > 135)
    mask[:200] = mask[1790:] = False
    mask[:, :200] = mask[:, 1950:] = False
    sk = skeletonize(mask)
    offsets = [(dy, dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dy or dx]
    pixels = set(map(tuple, np.argwhere(sk)))
    neighbors = {
        p: [(p[0] + dy, p[1] + dx) for dy, dx in offsets if (p[0] + dy, p[1] + dx) in pixels]
        for p in pixels
    }
    nodes_mask = np.zeros(sk.shape, dtype=bool)
    for p, ns in neighbors.items():
        if len(ns) != 2:
            nodes_mask[p] = True
    # A crossing is a small cluster, not a single perfectly aligned pixel.
    nodes_mask = binary_dilation(nodes_mask, iterations=10) & sk
    labels, count = label(nodes_mask, np.ones((3, 3)))
    node_pixels = {i: set(map(tuple, np.argwhere(labels == i))) for i in range(1, count + 1)}
    centers = {i: np.mean(list(ps), axis=0)[::-1] for i, ps in node_pixels.items()}
    endpoints = defaultdict(list)
    edges = []
    visited = set()
    for node, ps in node_pixels.items():
        for p in ps:
            for q in neighbors[p]:
                if labels[q] or (p, q) in visited:
                    continue
                path = [p, q]
                visited.add((p, q))
                visited.add((q, p))
                previous, current = p, q
                while labels[current] == 0:
                    following = [v for v in neighbors[current] if v != previous]
                    if len(following) != 1:
                        raise ValueError(("nonlinear chain", current, following))
                    following = following[0]
                    visited.add((current, following))
                    visited.add((following, current))
                    path.append(following)
                    previous, current = current, following
                end = int(labels[current])
                coords = np.array(path)[:, ::-1].astype(float)
                if node == end and len(coords) < 12:
                    continue
                eid = len(edges)
                edges.append((node, end, coords))
                endpoints[node].append((eid, 0))
                endpoints[end].append((eid, 1))
    # Almost tangent luminous paths sometimes share a few pixels, producing
    # two Y junctions rather than one X. Join that short common interval into
    # one routing node before selecting the smooth continuations.
    parent = {n: n for n in node_pixels}

    def find(n):
        while parent[n] != n:
            parent[n] = parent[parent[n]]
            n = parent[n]
        return n

    degrees = {n: len(items) for n, items in endpoints.items()}
    for n, end, path in sorted(edges, key=lambda e: len(e[2])):
        nn, ee = find(n), find(end)
        if nn != ee and degrees.get(nn, 0) % 2 and degrees.get(ee, 0) % 2 and len(path) < 110:
            parent[ee] = nn
            degrees[nn] = degrees[nn] + degrees[ee] - 2
    new_edges = []
    endpoints = defaultdict(list)
    for n, end, path in edges:
        nn, ee = find(n), find(end)
        if nn == ee and n != end:
            continue
        eid = len(new_edges)
        new_edges.append((nn, ee, path))
        endpoints[nn].append((eid, 0))
        endpoints[ee].append((eid, 1))
    edges = new_edges
    pairings = {}

    def tangent(endpoint):
        eid, side = endpoint
        path = edges[eid][2]
        if side:
            path = path[::-1]
        vector = path[min(24, len(path) - 1)] - path[0]
        return vector / np.linalg.norm(vector)

    for node, items in endpoints.items():
        if len(items) % 2:
            print("ODD NODE", node, "center", centers[node].tolist(), "ends", items)
            raise ValueError("Odd graph degree; inspect threshold or junction region")
        graph = nx.Graph()
        graph.add_nodes_from(items)
        for a, b in itertools.combinations(items, 2):
            pa = edges[a[0]][2][-1 if a[1] else 0]
            pb = edges[b[0]][2][-1 if b[1] else 0]
            distance = np.linalg.norm(pa - pb)
            cost = 4 * (1 + tangent(a).dot(tangent(b))) + distance**2 / 10000
            graph.add_edge(a, b, weight=float(cost))
        best = nx.min_weight_matching(graph, weight="weight")
        for a, b in best:
            pairings[a], pairings[b] = b, a

    routes = []
    remaining = set(range(len(edges)))
    while remaining:
        start = (min(remaining), 0)
        current = start
        pieces = []
        while True:
            eid, side = current
            if eid not in remaining:
                if current != start:
                    raise ValueError("Route merged into an already used edge")
                break
            remaining.remove(eid)
            node, end, path = edges[eid]
            pieces.append(path if side == 0 else path[::-1])
            current = pairings[(eid, 1 - side)]
        route = np.concatenate(pieces)
        routes.append(route)
    routes.sort(key=lambda p: -len(p))
    if len(routes) != 3:
        raise ValueError(f"Expected three orbit routes, found {len(routes)}")
    guides = []
    for route in routes:
        closed = np.vstack((route, route[0]))
        lengths = np.r_[0, np.cumsum(np.linalg.norm(np.diff(closed, axis=0), axis=1))]
        dense = np.linspace(0, lengths[-1], 4096, endpoint=False)
        smooth = np.column_stack([np.interp(dense, lengths, closed[:, axis]) for axis in (0, 1)])
        smooth = gaussian_filter1d(smooth, 2.2, axis=0, mode="wrap")
        guides.append(np.round(smooth[::8], 3).tolist())
    data = {
        "source": "orbit_reference.png",
        "description": "Three smooth closed guides traced from the supplied three-body orbit image; artistic depth and ribbon roll are added separately.",
        "image_size": [2148, 1960],
        "routes": [
            {"name": name, "points": points}
            for name, points in zip(
                ["01 / THE INNER LOOPS", "02 / THE UPRIGHT ORBIT", "03 / THE OUTER ORBIT"], guides
            )
        ],
    }
    template = ROOT / "references" / "three_body" / "orbit_guides.json"
    template.parent.mkdir(parents=True, exist_ok=True)
    template.write_text(json.dumps(data, separators=(",", ":")) + "\n")
    work = ROOT / "output" / "three_body" / "work"
    work.mkdir(parents=True, exist_ok=True)
    np.savez(work / "raw_routes.npz", **{f"route_{i}": r for i, r in enumerate(routes)})
    colors = ["#db4e44", "#2c80a9", "#8b9e4e", "#9b61b0", "#333333"]
    body = ""
    for i, route in enumerate(routes):
        points = " ".join(f"{x:.1f},{y:.1f}" for x, y in route[::2])
        body += f'<polyline points="{points}" fill="none" stroke="{colors[i % len(colors)]}" stroke-width="5"/>'
        x, y = route[len(route) // 3]
        body += (
            f'<text x="{x}" y="{y}" font-size="36" fill="{colors[i % len(colors)]}">{i + 1}</text>'
        )
        print(
            "route",
            i + 1,
            "pixels",
            len(route),
            "bounds",
            route.min(axis=0).tolist(),
            route.max(axis=0).tolist(),
        )
    (work / "traced_routes.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="2148" height="1960" viewBox="0 0 2148 1960"><rect width="2148" height="1960" fill="#f7f5ef"/>{body}</svg>'
    )
    print("junctions", count, "edges", len(edges), "routes", len(routes))


if __name__ == "__main__":
    main()
