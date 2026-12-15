"""Pure metro crossing pairing, order selection and central-face rules."""

import itertools
import math
from dataclasses import dataclass

from .geometry import Vec3


@dataclass(frozen=True)
class MetroCrossingRules:
    symmetry: str = "original"
    variant: int = 1
    central_order: str = "original"
    match_b_bank: bool = False
    central_ab_order: str = "original"
    central_radius: float = 6.0
    b_bank_degrees: float = 0.0
    clearance: float = 56.0
    lift_blend_length: float = 26.0
    protected_train_radius: float = 25.0
    central_structure_clearance: float = 0.5

    def __post_init__(self):
        if self.symmetry not in ("original", "point", "axis"):
            raise ValueError("Metro symmetry must be original, point or axis")
        if self.central_order not in ("original", "underside_over"):
            raise ValueError("Central order must be original or underside_over")
        if self.central_ab_order not in ("original", "a_under_b", "underside_a_over_b"):
            raise ValueError("Central A/B order must be original, a_under_b or underside_a_over_b")
        if not math.isfinite(self.b_bank_degrees) or not 0 <= self.b_bank_degrees <= 20:
            raise ValueError("Local B banking adjustment must be between zero and twenty degrees")
        if self.variant not in (1, 2, 3):
            raise ValueError("Metro variant must be 1, 2 or 3")
        if not all(
            math.isfinite(v) and v > 0
            for v in (
                self.clearance,
                self.lift_blend_length,
                self.protected_train_radius,
                self.central_radius,
                self.central_structure_clearance,
            )
        ):
            raise ValueError("Metro clearance and protected lengths must be finite and positive")


def central_a_crossing(reference):
    railway = reference.railways[0]
    crossing = min(
        (c for c in reference.crossings if c.a == c.b == 0),
        key=lambda c: railway.center(c.ua).x ** 2 + railway.center(c.ua).z ** 2,
    )
    frames = [railway.frame(railway.station_at_parameter(u)) for u in (crossing.ua, crossing.ub)]
    facing = [f.normal.y * railway.metro_side for f in frames]
    if facing[0] * facing[1] >= 0:
        raise ValueError("Central A passages must show opposite material faces")
    return crossing, (1 if facing[0] < 0 else -1)


def paired_crossings(reference):
    """Pair A/B encounters by their opposite positions on the page."""
    crossings = [c for c in reference.crossings if (c.a, c.b) == (0, 1)]
    pairs, seen = [], set()
    positions = [reference.railways[0].center(c.ua) for c in crossings]
    cx = sum(p.x for p in positions) / len(positions)
    cz = sum(p.z for p in positions) / len(positions)
    for i, c in enumerate(crossings):
        if i in seen:
            continue

        def error(j):
            p, q = positions[i], positions[j]
            return math.hypot(p.x + q.x - 2 * cx, p.z + q.z - 2 * cz)

        j = min((j for j in range(len(crossings)) if j != i), key=error)
        if j in seen or error(j) > 0.5:
            raise ValueError("A/B crossings do not form opposite pairs")
        pairs.append((i, j))
        seen.update((i, j))
    return crossings, pairs


def assignments(reference, rule, count=3):
    crossings, pairs = paired_crossings(reference)
    original = [
        1 if reference.railways[0].center(c.ua).y > reference.railways[1].center(c.ub).y else -1
        for c in crossings
    ]
    ordered = sorted(range(len(crossings)), key=lambda i: crossings[i].ua)
    candidates = []
    for choices in itertools.product((-1, 1), repeat=len(pairs)):
        signs = [0] * len(crossings)
        for (i, j), sign in zip(pairs, choices):
            signs[i], signs[j] = sign, (-sign if rule == "point" else sign)
        if abs(sum(signs)) > 0:
            continue
        flips = sum(a != b for a, b in zip(signs, original))
        repeats = sum(signs[a] == signs[b] for a, b in zip(ordered, ordered[1:] + ordered[:1]))
        candidates.append(((flips, repeats), signs))
    candidates.sort(key=lambda row: (row[0], row[1]))
    selected = [candidates[0]]
    # A low-disruption version, a more alternating weave, and a distinct rhythm.
    remaining = [r for r in candidates if r[1] != selected[0][1]]
    selected.append(min(remaining, key=lambda r: (r[0][1], r[0][0], r[1])))
    remaining = [r for r in remaining if all(r[1] != s[1] for s in selected)]
    selected.append(
        min(
            remaining,
            key=lambda r: (
                r[0][0] - 0.7 * min(sum(a != b for a, b in zip(r[1], s[1])) for s in selected),
                r[0][1],
                r[1],
            ),
        )
    )
    return crossings, pairs, selected[:count]


def symmetric_self_orders(reference, rule, central_order="underside_over"):
    """Match the two local branches by their projected tangent directions."""
    crossings = [c for c in reference.crossings if c.a == c.b and c.a < 2]
    positions = [reference.railways[c.a].center(c.ua) for c in crossings]
    center = Vec3(
        sum(p.x for p in positions) / len(positions),
        0,
        sum(p.z for p in positions) / len(positions),
    )
    signs = [
        1 if reference.railways[c.a].center(c.ua).y > reference.railways[c.b].center(c.ub).y else -1
        for c in crossings
    ]
    seen, rows = set(), []
    for i, c in enumerate(crossings):
        if i in seen:
            continue
        j = min(
            (j for j, q in enumerate(crossings) if q.a == c.a),
            key=lambda j: math.hypot(
                positions[i].x + positions[j].x - 2 * center.x,
                positions[i].z + positions[j].z - 2 * center.z,
            ),
        )
        seen.update((i, j))
        railway = reference.railways[c.a]

        def tangent(u):
            d = railway.center(u + 0.00001) - railway.center(u - 0.00001)
            return Vec3(d.x, 0, d.z).unit()

        t = tangent(c.ua) * -1
        q = crossings[j]
        swapped = abs(t.dot(tangent(q.ub))) > abs(t.dot(tangent(q.ua)))
        multiplier = (-1 if rule == "point" else 1) * (-1 if swapped else 1)
        exempt = i == j
        if not exempt:
            signs[j] = signs[i] * multiplier
        rows.append(
            dict(
                track=c.a,
                first_parameter=c.ua,
                opposite_parameter=q.ua,
                swapped_branches=swapped,
                fixed_center_exception=exempt,
            )
        )
    result = dict(zip(crossings, signs))

    if central_order == "underside_over":
        central, central_sign = central_a_crossing(reference)
        result[central] = central_sign
    return result, rows


def apply_central_ab_rule(reference, crossings, signs, rules):
    """Override only A/B intersections in the specified central disk."""
    desired = list(signs)
    changed = []
    if rules.central_ab_order != "original":
        for i, crossing in enumerate(crossings):
            railway = reference.railways[0]
            p = railway.center(crossing.ua)
            if p.x * p.x + p.z * p.z <= rules.central_radius**2:
                if rules.central_ab_order == "a_under_b":
                    target = -1
                else:
                    frame = railway.frame(railway.station_at_parameter(crossing.ua))
                    target = 1 if frame.normal.y * railway.metro_side < 0 else -1
                if desired[i] != target:
                    changed.append(i)
                desired[i] = target
    return desired, changed
