"""Search smooth roll fields for train comfort and balanced projected trusses.

The objective is a drawing surrogate: it scores projected truss compression,
an ink-weight heatmap, and track-normal rotation near each train. Candidate
curves never move. Final candidates must also pass the actual geometry audit.
"""

import math
from dataclasses import dataclass

import numpy as np


def smooth_grid(grid):
    for _ in range(2):
        p = np.pad(grid, ((1, 1), (1, 1)))
        grid = 0.5 * p[1:-1, 1:-1] + 0.25 * (p[1:-1, :-2] + p[1:-1, 2:])
        p = np.pad(grid, ((1, 1), (1, 1)))
        grid = 0.5 * p[1:-1, 1:-1] + 0.25 * (p[:-2, 1:-1] + p[2:, 1:-1])
    return grid


@dataclass
class RollSearch:
    railways: list
    samples: int = 640
    cell_size: float = 8.0
    ink_priority: float = 1.0

    def __post_init__(self):
        self.features = []
        self.evaluations = 0
        for r in self.railways:
            q = np.arange(self.samples) / self.samples
            frames = [r.spatial_frame(float(s)) for s in q * r.spatial_length]
            array = lambda name: np.array(
                [[getattr(f, name).x, getattr(f, name).y, getattr(f, name).z] for f in frames]
            )
            p, t, w, n = (array(name) for name in ("origin", "tangent", "across", "normal"))
            anchor = r.spatial_at_parameter(r.snapshot_u) / r.spatial_length
            basis = np.column_stack(
                (
                    np.ones(self.samples),
                    np.sin(math.tau * q),
                    np.cos(math.tau * q),
                    np.sin(2 * math.tau * q),
                    np.cos(2 * math.tau * q),
                )
            )
            at_anchor = np.array(
                [
                    1,
                    math.sin(math.tau * anchor),
                    math.cos(math.tau * anchor),
                    math.sin(2 * math.tau * anchor),
                    math.cos(2 * math.tau * anchor),
                ]
            )
            anchored = basis.copy()
            anchored[:, 1:] -= at_anchor[None, 1:]
            derivative = (
                np.column_stack(
                    (
                        np.zeros(self.samples),
                        math.tau * np.cos(math.tau * q),
                        -math.tau * np.sin(math.tau * q),
                        2 * math.tau * np.cos(2 * math.tau * q),
                        -2 * math.tau * np.sin(2 * math.tau * q),
                    )
                )
                / r.spatial_length
            )
            plan = np.linalg.norm(np.roll(p, -1, axis=0)[:, [0, 2]] - p[:, [0, 2]], axis=1)
            train_distance = np.abs((q - anchor + 0.5) % 1 - 0.5) * r.spatial_length
            train = np.exp(-0.5 * (train_distance / 13) ** 2)
            feature = {
                "p": p,
                "t": t,
                "w": w,
                "n": n,
                "basis": anchored,
                "raw_basis": basis,
                "anchor_basis": at_anchor,
                "derivative": derivative,
                "plan": plan,
                "train": train,
                "train_core": train_distance < 16,
                "side": r.metro_side,
                "ds": r.spatial_length / self.samples,
            }
            self.features.append(feature)
        allp = np.concatenate([f["p"][:, [0, 2]] for f in self.features])
        self.minimum = allp.min(axis=0) - 20
        maximum = allp.max(axis=0) + 20
        self.shape = tuple((np.ceil((maximum - self.minimum) / self.cell_size) + 1).astype(int))
        center = np.zeros(self.shape)
        for f in self.features:
            self.accumulate(center, f["p"][:, [0, 2]], f["plan"])
        self.center = smooth_grid(center)
        self.mask = self.center > 0.05
        self.baseline = self.measure(np.zeros((3, 5)))

    def accumulate(self, grid, points, weights):
        cell = (points - self.minimum) / self.cell_size
        indices = np.floor(cell).astype(int)
        fraction = cell - indices
        for x, y in ((0, 0), (0, 1), (1, 0), (1, 1)):
            ix = np.clip(indices[:, 0] + x, 0, self.shape[0] - 1)
            iy = np.clip(indices[:, 1] + y, 0, self.shape[1] - 1)
            wx = fraction[:, 0] if x else 1 - fraction[:, 0]
            wy = fraction[:, 1] if y else 1 - fraction[:, 1]
            np.add.at(grid, (ix, iy), weights * wx * wy)

    def measure(self, parameters):
        heat = np.zeros(self.shape)
        comforts = []
        visibility = 0.0
        roughness = 0.0
        edge_sum = 0.0
        diagonal_sum = 0.0
        plan_sum = 0.0
        for f, controls in zip(self.features, parameters):
            angle = f["basis"] @ controls
            co, si = np.cos(angle)[:, None], np.sin(angle)[:, None]
            w = f["w"] * co + f["n"] * si
            n = f["n"] * co - f["w"] * si
            up = n * f["side"]
            t = f["t"]
            projected = np.sqrt(np.maximum(1 - t[:, 1] ** 2, 1e-9))
            height = np.clip(np.abs(w[:, 1]) / projected, 0, 1)
            width = np.clip(np.abs(n[:, 1]) / projected, 0, 1)
            signed = up[:, 1] / projected
            core = f["train_core"]
            visibility += float(np.mean(np.maximum(0.42 - signed[core], 0) ** 2))
            normal_change = (np.roll(up, -1, axis=0) - up) / f["ds"]
            comforts.append(
                float(np.sum(np.sum(normal_change**2, axis=1) * f["train"]) / f["train"].sum())
            )
            rate = f["derivative"] @ controls
            roughness += float(np.mean(rate**2) / (math.tau / (f["ds"] * self.samples)) ** 2)
            visibility += float(np.mean(np.maximum(np.abs(rate) - 0.035, 0) ** 2)) * 300
            diagonal = np.abs(n[:, 1] * t[:, 1]) / (np.abs(w[:, 1]) + 0.08 * projected)
            surcharge = (
                1
                + 2.5 * (1 - height) ** 4
                + 1.5 * (1 - width) ** 4
                + 0.3 * np.minimum(diagonal, 2) ** 2
            )
            # Project the actual local top chord, two X panels and shared posts.
            tp = t[:, [0, 2]] / projected[:, None]
            np_ = up[:, [0, 2]]
            norm = lambda x: np.linalg.norm(x, axis=1)
            top = norm(3.75 * tp + 0.75 * np_) + norm(3.75 * tp - 0.75 * np_)
            diagonals = sum(norm(3.75 * tp + h * np_) for h in (1.65, -0.9, 0.9, -1.65))
            ink = (top + diagonals + 2.55 * norm(np_)) / 7.5
            weights = f["plan"] * ink * surcharge
            for side in (-1, 1):
                location = f["p"][:, [0, 2]] + side * 2.6 * w[:, [0, 2]] + 1.3 * np_
                self.accumulate(heat, location, weights)
            edge_sum += float(np.sum(f["plan"] * ((height < 0.25) | (width < 0.25))))
            diagonal_sum += float(np.sum(f["plan"] * (diagonal > 0.85)))
            plan_sum += float(f["plan"].sum())
        heat = smooth_grid(heat)
        density = heat / (np.sqrt(self.center) + 0.5)
        values = density[self.mask]
        mean = float(values.mean())
        return {
            "comfort": np.array(comforts),
            "visibility_penalty": visibility,
            "roll_roughness": roughness / 3,
            "ink_concentration": float(np.percentile(values, 95) / mean),
            "ink_variation": float(values.std() / mean),
            "edge_on_fraction": edge_sum / plan_sum,
            "diagonal_fraction": diagonal_sum / plan_sum,
        }

    def score(self, parameters):
        self.evaluations += 1
        m = self.measure(parameters)
        b = self.baseline
        ratios = m["comfort"] / np.maximum(b["comfort"], 1e-9)
        return (
            0.40 * m["edge_on_fraction"] / max(b["edge_on_fraction"], 1e-9)
            + 0.25 * self.ink_priority * m["ink_concentration"] / b["ink_concentration"]
            + 0.20 * self.ink_priority * m["ink_variation"] / b["ink_variation"]
            + 0.15 * m["diagonal_fraction"] / max(b["diagonal_fraction"], 1e-9)
            + 0.45 * float(ratios.mean())
            + 0.045 * m["roll_roughness"]
            + 60 * float(np.maximum(ratios - 1.08, 0).sum() ** 2)
            + 200 * m["visibility_penalty"]
        )

    def controls(self, parameters):
        result = []
        for p, f in zip(parameters, self.features):
            values = p.copy()
            values[0] -= float(p[1:] @ f["anchor_basis"][1:])
            result.append(values.tolist())
        return result

    def search(self, starts=6, seed=27):
        rng = np.random.default_rng(seed)
        solutions = []
        limits = np.tile([math.pi / 6, 2.2, 2.2, 1.6, 1.6], (3, 1))
        for start in range(starts):
            p = np.zeros((3, 5)) if start == 0 else rng.normal(0, 0.2, (3, 5))
            p = np.clip(p, -limits, limits)
            score = self.score(p)
            for step in (0.4, 0.2, 0.1, 0.05, 0.025):
                for sweep in range(5):
                    improved = False
                    for i in rng.permutation(15):
                        row, col = divmod(int(i), 5)
                        best = (score, p)
                        for direction in (-1, 1):
                            candidate = p.copy()
                            candidate[row, col] = np.clip(
                                candidate[row, col] + direction * step,
                                -limits[row, col],
                                limits[row, col],
                            )
                            value = self.score(candidate)
                            if value < best[0] - 1e-7:
                                best = value, candidate
                        if best[0] < score - 1e-7:
                            score, p = best
                            improved = True
                    if not improved:
                        break
            solutions.append((score, p.copy()))
            print(f"Roll search {start + 1}/{starts}: score {score:.4f}", flush=True)
        solutions.sort(key=lambda item: item[0])
        return solutions
