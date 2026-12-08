"""Place paired supports against visible ink in the final drawing projection.

A cyclic shortest-path search bounds each consecutive span to 80--120% of
the mean. Local costs measure shaft visibility, separation and nearby ink;
coordinate descent also avoids supports belonging to the other circuits.
"""

import math
from dataclasses import dataclass

import numpy as np
from shapely import STRtree, distance, intersection, length
from shapely.geometry import LineString, Point

from .geometry import Mesh
from .metro_rendering import SparseMetroRenderer
from .plotter import HiddenLineSolver
from .projection import Page, Projection
from .support_geometry import support_axes


@dataclass
class SupportCandidate:
    station: float
    axes: tuple
    visible_fraction: float
    separation: float
    shaft_length: float
    ink_density: float
    ink_conflict: float
    cost: float
    visible_fractions: tuple = ()


class PillarPlacement:
    def __init__(
        self,
        railways,
        meshes,
        camera,
        *,
        supports=5,
        pen_width=0.3,
        spacing_tolerance=0.2,
        candidate_step=2.0,
        page=Page(),
    ):
        if supports < 1 or not 0 < spacing_tolerance < 1 or candidate_step <= 0:
            raise ValueError(
                "Positive supports, candidate step and a spacing tolerance in (0,1) are required"
            )
        self.railways = railways
        self.supports = supports
        self.tolerance = spacing_tolerance
        self.camera = camera
        renderer = SparseMetroRenderer(Mesh("ground"), meshes, pen_width=pen_width)
        primitives = renderer.primitives
        self.projection = Projection.fit(primitives, camera, page.drawing_rect)
        self.scale = self.projection.scale
        self.pen = pen_width / self.scale
        self.solver = HiddenLineSolver(renderer._surfaces(primitives, camera))
        ink = []
        for _, path in renderer._strokes(primitives, camera, scale=self.scale):
            for a, b in zip(path, path[1:]):
                for segment in self.solver.segment(a, b):
                    line = LineString(segment)
                    if line.length * self.scale >= 0.1:
                        ink.append(line)
        self.ink = np.array(ink, dtype=object)
        self.tree = STRtree(self.ink)
        self.candidates = []
        for r in railways:
            n = max(supports * 24, math.ceil(r.length / candidate_step / supports) * supports)
            self.candidates.append([self.candidate(r, r.length * i / n) for i in range(n)])
        self.evaluations = sum(map(len, self.candidates))

    def nearby_ink(self, region):
        indices = self.tree.query(region, predicate="intersects")
        return float(length(intersection(self.ink[indices], region)).sum()) if len(indices) else 0.0

    def candidate(self, r, station):
        side = r.metro_side
        projected = []
        fractions = []
        axes = []
        for world_axis in support_axes(r, station, side):
            ends = [self.camera.project(q) for q in world_axis]
            axis = LineString([q[:2] for q in ends])
            axes.append(axis)
            projected.append(np.array(axis.coords))
            visible = sum(LineString(part).length for part in self.solver.segment(*ends))
            fractions.append(visible / max(axis.length, 1e-9))
        delta = projected[1][0] - projected[0][0]
        vector = projected[0][1] - projected[0][0]
        shaft_length = float(np.linalg.norm(vector))
        # Perpendicular distance matters: tip separation alone permits two
        # nearly collinear shafts to appear stacked on top of each other.
        separation = abs(float(delta[0] * vector[1] - delta[1] * vector[0])) / max(
            shaft_length, 1e-9
        )
        corridor = axes[0].buffer(self.pen * 2.2).union(axes[1].buffer(self.pen * 2.2))
        conflict = self.nearby_ink(corridor) / max(2 * shaft_length, 1)
        center = (projected[0].mean(axis=0) + projected[1].mean(axis=0)) / 2
        context = Point(center).buffer(6 / self.scale)
        density = self.nearby_ink(context) / context.area
        visible = min(fractions)
        separation_mm = separation * self.scale
        length_mm = shaft_length * self.scale
        cost = (
            2 * density
            + 6 * conflict
            + 35 * max(0.65 - visible, 0) ** 2
            + 4 * sum(0.02 < f < 0.25 for f in fractions)
        )
        # With a 0.3 mm pen, separate the shafts by more than three strokes.
        # Short or collinear pairs cannot be repaired by reducing nearby ink.
        if separation_mm < self.pen * self.scale * 3.5 or length_mm < self.pen * self.scale * 11.5:
            cost = math.inf
        return SupportCandidate(
            float(station),
            tuple(axes),
            float(visible),
            float(separation),
            shaft_length,
            float(density),
            float(conflict),
            float(cost),
            tuple(fractions),
        )

    def route_layout(self, route, other=()):
        candidates = self.candidates[route]
        costs = np.array([c.cost for c in candidates])
        if other:
            other_axes = np.array([a for c in other for a in c.axes], dtype=object)
            for i, c in enumerate(candidates):
                nearest = min(float(distance(a, other_axes).min()) for a in c.axes) * self.scale
                costs[i] += 12 * max(1.6 - nearest, 0) ** 2
        if self.supports == 1:
            if not np.isfinite(costs.min()):
                raise ValueError("No pillar station meets the shaft legibility bounds")
            return [int(costs.argmin())], float(costs.min())
        n = len(candidates)
        per = n // self.supports
        stations = np.array([c.station for c in candidates]).reshape(self.supports, per)
        costs = costs.reshape(self.supports, per)
        mean = self.railways[route].length / self.supports

        def transition(gap):
            ratio = gap / mean
            return np.where(
                (ratio >= 1 - self.tolerance - 1e-9) & (ratio <= 1 + self.tolerance + 1e-9),
                8 * ((ratio - 1) / self.tolerance) ** 2,
                np.inf,
            )

        transitions = [
            transition(stations[i + 1][None, :] - stations[i][:, None])
            for i in range(self.supports - 1)
        ]
        closing = transition(
            stations[0][None, :] + self.railways[route].length - stations[-1][:, None]
        )
        best = (math.inf, None)
        for first in range(per):
            values = np.full(per, np.inf)
            values[first] = costs[0, first]
            parents = []
            for i, t in enumerate(transitions):
                options = values[:, None] + t
                parent = options.argmin(axis=0)
                values = options[parent, np.arange(per)] + costs[i + 1]
                parents.append(parent)
            final = values + closing[:, first]
            last = int(final.argmin())
            if final[last] < best[0]:
                path = [last]
                for parent in reversed(parents):
                    path.append(int(parent[path[-1]]))
                path.reverse()
                best = float(final[last]), [i * per + j for i, j in enumerate(path)]
        if best[1] is None:
            raise ValueError(
                "No pillar arrangement meets both the cyclic spacing and shaft legibility bounds"
            )
        return best[1], best[0]

    def optimize(self):
        paths = [self.route_layout(i)[0] for i in range(len(self.railways))]
        for _ in range(4):
            changed = False
            for route in range(len(self.railways)):
                other = [
                    self.candidates[i][j] for i, p in enumerate(paths) if i != route for j in p
                ]
                path, _ = self.route_layout(route, other)
                changed |= path != paths[route]
                paths[route] = path
            if not changed:
                break
        stations = [tuple(self.candidates[i][j].station for j in p) for i, p in enumerate(paths)]
        return stations, {
            "candidate_count": self.evaluations,
            "spacing_tolerance": self.tolerance,
            "spacing_measure": "distance along each loop in the drawing plane, including the seam",
            "projection_scale_mm_per_unit": self.scale,
            "minimum_pair_separation_mm": self.pen * self.scale * 3.5,
            "minimum_projected_shaft_length_mm": self.pen * self.scale * 11.5,
            "method": "cyclic shortest paths, followed by coordination between the three routes",
            "occlusion_note": "Pillars behind the deck or another track remain hidden by real geometry.",
            "optimized": self.measure(stations),
        }

    def measure(self, stations):
        routes = []
        selected = []
        for r, values in zip(self.railways, stations):
            ordered = sorted(s % r.length for s in values)
            gaps = np.diff(ordered + [ordered[0] + r.length])
            mean = r.length / len(ordered)
            candidates = [self.candidate(r, s) for s in ordered]
            selected.extend(candidates)
            routes.append(
                {
                    "route": r.index + 1,
                    "stations": ordered,
                    "parameters": [r.parameter(s) for s in ordered],
                    "spacing_ratios": (gaps / mean).tolist(),
                    "min_pair_separation_mm": min(c.separation for c in candidates) * self.scale,
                    "min_visible_shaft_fraction": min(c.visible_fraction for c in candidates),
                    "mean_nearby_ink_density": float(np.mean([c.ink_density for c in candidates])),
                    "mean_shaft_ink_conflict": float(np.mean([c.ink_conflict for c in candidates])),
                    "pairs": [
                        {
                            "station": c.station,
                            "separation_mm": c.separation * self.scale,
                            "shaft_length_mm": c.shaft_length * self.scale,
                            "visible_fraction": c.visible_fraction,
                        }
                        for c in candidates
                    ],
                }
            )
        return {
            "routes": routes,
            "max_spacing_deviation": max(
                abs(ratio - 1) for route in routes for ratio in route["spacing_ratios"]
            ),
            "min_pair_separation_mm": min(c.separation for c in selected) * self.scale,
            "min_visible_shaft_fraction": min(c.visible_fraction for c in selected),
            "mean_nearby_ink_density": float(np.mean([c.ink_density for c in selected])),
            "mean_shaft_ink_conflict": float(np.mean([c.ink_conflict for c in selected])),
            "mean_visible_shaft_fraction": float(np.mean([c.visible_fraction for c in selected])),
        }
