"""Require every closed return of a track to weave over and under other tracks.

A lobe is a projected return between two visits to a self-crossing. Both arcs
of each return are checked, including the arc across the parameter seam, as is
each complete circuit. This is the requested visual weaving constraint, not a
claim about the link's mathematical knot type.
"""

from dataclasses import dataclass


class KnottingError(ValueError):
    pass


@dataclass(frozen=True)
class Lobe:
    track: int
    start: float
    span: float
    closure: int | None
    encounters: tuple[tuple[int, int], ...]

    @property
    def label(self):
        if self.closure is None:
            return f"track {self.track + 1} complete circuit"
        return f"track {self.track + 1} lobe {self.start:.6f} to {(self.start + self.span) % 1:.6f}"


def closed_lobes(crossings, track_count):
    events = [[] for _ in range(track_count)]
    for i, c in enumerate(crossings):
        if c.a == c.b:
            continue
        events[c.a].append((c.ua, i, 1))
        events[c.b].append((c.ub, i, -1))
    lobes = []
    for track, visits in enumerate(events):
        lobes.append(Lobe(track, 0, 1, None, tuple((i, direction) for _, i, direction in visits)))
        for i, c in enumerate(crossings):
            if c.a != track or c.b != track:
                continue
            for start, end in ((c.ua, c.ub), (c.ub, c.ua)):
                span = (end - start) % 1
                if span < 1e-8:
                    continue
                encounters = []
                for u, j, direction in visits:
                    delta = (u - start) % 1
                    if delta <= span + 1e-8 or delta >= 1 - 1e-8:
                        encounters.append((j, direction))
                lobes.append(Lobe(track, start, span, i, tuple(encounters)))
    return lobes


def dominant_lobes(lobes, orders):
    return [
        lobe
        for lobe in lobes
        if not {-1, 1}.issubset({orders[i] * direction for i, direction in lobe.encounters})
    ]


def choose_weaving_orders(crossings, track_count, initial, costs):
    """Exact minimum number of order reversals, then minimum disruption cost."""
    lobes = closed_lobes(crossings, track_count)
    for lobe in lobes:
        if len({i for i, _ in lobe.encounters}) < 2:
            raise KnottingError(lobe.label + " needs at least two crossings with other tracks")
    before = dominant_lobes(lobes, initial)
    if not before:
        return list(initial), [], lobes, before
    best = None
    seen = set()

    def search(changed):
        nonlocal best
        if changed in seen:
            return
        seen.add(changed)
        if best is not None and len(changed) > best[0][0]:
            return
        orders = [-value if i in changed else value for i, value in enumerate(initial)]
        bad = dominant_lobes(lobes, orders)
        if not bad:
            score = (len(changed), sum(costs[i] for i in changed), tuple(sorted(changed)))
            if best is None or score < best[0]:
                best = (score, orders)
            return
        if best is not None and len(changed) >= best[0][0]:
            return
        # Any valid superset must reverse an unchanged encounter in this lobe.
        lobe = min(bad, key=lambda l: len({i for i, _ in l.encounters if i not in changed}))
        candidates = {i for i, _ in lobe.encounters if i not in changed}
        for i in sorted(candidates, key=lambda i: (costs[i], i)):
            search(changed | {i})

    search(frozenset())
    if best is None:
        raise KnottingError("No over/under assignment satisfies all closed lobes")
    return best[1], list(best[0][2]), lobes, before


def lobe_report(lobes, orders):
    rows = []
    for lobe in lobes:
        states = [orders[i] * direction for i, direction in lobe.encounters]
        rows.append(
            {
                "track": lobe.track + 1,
                "start": lobe.start,
                "span": lobe.span,
                "wraps_seam": lobe.start + lobe.span > 1 + 1e-8,
                "complete_circuit": lobe.closure is None,
                "over": states.count(1),
                "under": states.count(-1),
                "crossings": [i for i, _ in lobe.encounters],
            }
        )
    return rows


def audit_knotting(railways, crossings=None):
    from .orbit_paths import reference_crossings

    if crossings is None:
        crossings = reference_crossings([r.guide for r in railways])
    orders = []
    minimum = float("inf")
    for c in crossings:
        delta = railways[c.a].center(c.ua).y - railways[c.b].center(c.ub).y
        minimum = min(minimum, abs(delta))
        orders.append(1 if delta > 0 else (-1 if delta < 0 else 0))
    lobes = closed_lobes(crossings, len(railways))
    bad = dominant_lobes(lobes, orders)
    if bad:
        raise KnottingError(
            "Closed lobe stays entirely over or under other tracks: " + bad[0].label
        )
    if minimum < 9.99:
        raise KnottingError("Woven crossing has insufficient depth clearance")
    return {
        "closed_returns_checked": len(lobes),
        "uniformly_layered_lobes": 0,
        "minimum_crossing_clearance": round(minimum, 9),
        "lobes": lobe_report(lobes, orders),
    }
