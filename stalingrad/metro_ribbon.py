"""Sparse deck, underside, paired trusses and supports on any ribbon path."""

import math
from dataclasses import dataclass

from . import palette as P
from .geometry import Mesh
from .metro_meshes import RibbonMesh
from .ribbon_geometry import RibbonPath
from .support_geometry import add_support_pair


@dataclass
class SparseMetroRibbon:
    railway: RibbonPath
    number: int = 1
    bay: float = 6.5
    supports: int = 2
    step: float = 0.6
    arches: bool = False
    gauge: float = 1.8
    metro_side: int = 1
    open_train_station: float | None = None
    open_train_length: float = 30
    truss_end_height: float = 0.9
    truss_rise: float = 0.75
    truss_panels: int = 2
    support_stations: tuple[float, ...] | None = None
    underside_depth: float = 0.85

    @property
    def label(self):
        return f"{self.number:02d} / METRO ORBIT"

    def layout_stations(self):
        """Choose the starting support grid without constructing a mesh."""
        r = self.railway
        bays = max(8, round(r.length / self.bay))
        stations = []
        if self.support_stations is not None and len(self.support_stations) != self.supports:
            raise ValueError("One station is required for each pillar pair")
        for i in range(self.supports):
            # Pick a bay in each regular sector where the shafts are legible
            # in the plan view, rather than pointing straight at the viewer.
            fixed = getattr(r, "orientation_support_parameters", ())
            if self.support_stations is not None:
                s = self.support_stations[i] % r.length
            elif (
                len(fixed) == self.supports
                and abs(self.bay - getattr(r, "orientation_support_bay", self.bay)) < 1e-8
            ):
                s = r.station_at_parameter(fixed[i])
            else:
                candidates = [
                    k
                    for k in range(bays)
                    if (i + 0.12) / self.supports <= k / bays <= (i + 0.88) / self.supports
                ]
                k = max(
                    candidates or [round(bays * (i + 0.5) / self.supports)],
                    key=lambda k: math.hypot(
                        r.frame(r.length * k / bays).normal.x, r.frame(r.length * k / bays).normal.z
                    ),
                )
                s = r.length * k / bays
            stations.append(s)
        return tuple(stations)

    def build(self):
        r = self.railway
        label = self.label
        m = RibbonMesh(
            label, getattr(r, "index", self.number - 1), self.metro_side, self.gauge, self.arches
        )
        if self.metro_side not in (-1, 1):
            raise ValueError("metro_side must be +1 or -1")
        if self.truss_end_height <= 0 or self.truss_rise <= 0 or self.truss_panels < 1:
            raise ValueError("Truss height, rise and panel count must be positive")
        separate_faces = getattr(r, "shape", "orbit") == "orbit"
        steps = max(64, math.ceil(r.length / self.step))
        stations = [r.length * i / steps for i in range(steps + 1)]
        frames = [r.frame(s) for s in stations]
        widths = [r.width_at(s) for s in stations]

        for part in self._deck_meshes(stations, frames, widths, separate_faces):
            m.extend(part)
        for part in self._bay_meshes(frames, widths, separate_faces):
            m.extend(part)

        for station in self.layout_stations():
            add_support_pair(m, r, station, self.metro_side)
        return m

    def _deck_meshes(self, stations, frames, widths, separate_faces):
        r = self.railway
        label = self.label
        steps = len(frames) - 1
        surfaces = Mesh(label + " / visibility geometry")
        for i in range(steps):
            a, b = frames[i : i + 2]
            wa, wb = widths[i] / 2, widths[i + 1] / 2
            # The deck hides true over/under passages. Side openings are real
            # space: opaque walls would clip the running rails and the arches.
            center = (stations[i] + stations[i + 1]) / 2
            open_panel = (
                self.open_train_station is not None
                and abs((center - self.open_train_station + r.length / 2) % r.length - r.length / 2)
                < self.open_train_length / 2
            )
            if open_panel:
                # A local open lattice lets the underside metro be seen through
                # the bridge, while continuous edge girders remain structural.
                quads = [
                    (a.point(-wa), b.point(-wb), b.point(-1.45), a.point(-1.45)),
                    (a.point(1.45), b.point(1.45), b.point(wb), a.point(wa)),
                ]
            else:
                quads = [(a.point(-wa), b.point(-wb), b.point(wb), a.point(wa))]
            for p, q, t, v in quads:
                surfaces.face((p, q, t), P.STEEL, stroke=None, two_sided=True)
                surfaces.face((p, t, v), P.STEEL, stroke=None, two_sided=True)

        chords = Mesh(label + " / girder outlines")
        for side in (-1, 1):
            # The two deck edges are continuous. Height-offset, face-filtered
            # copies used to leave dangling parallel fragments at the rolls.
            chords.line([f.point(side * w / 2, 0) for f, w in zip(frames, widths)])
        rails = Mesh(label + " / running rails")
        for lateral in (-1, 1):
            # Pen rails lie on the shared deck surface. Duplicated raised rails
            # on both faces produced the short ghost strokes in the screenshots.
            line = rails.line([f.point(lateral * self.gauge / 2, 0) for f in frames])
            if separate_faces:
                line.surface_facing = [f.normal * self.metro_side for f in frames]

        return surfaces, chords, rails

    def _bay_meshes(self, frames, widths, separate_faces):
        r = self.railway
        label = self.label
        half_height = 1.45 if self.arches else 0.62
        # The underside is a beam frame, rather than a second set of tracks.
        # These strokes sit below the opaque deck and disappear in a top view.
        under = Mesh(label + " / underside girders")
        for side in (-1, 1):
            under.line(
                [
                    f.point(side * w / 2, -self.metro_side * self.underside_depth)
                    for f, w in zip(frames, widths)
                ]
            )
        crossbeams = Mesh(label + " / underside cross beams")
        underbraces = Mesh(label + " / underside diagonal bracing")

        detail = Mesh(label + " / evenly spaced sleepers")
        arches = Mesh(label + " / side arches")
        bracing = Mesh(label + " / truss bracing")
        bays = max(8, round(r.length / self.bay))
        for i in range(bays):
            a, b = r.length * i / bays, r.length * (i + 1) / bays
            f = r.frame(a)
            wa = r.width_at(a)
            sleeper = detail.line(
                (f.point(-(self.gauge + 1.1) / 2, 0), f.point((self.gauge + 1.1) / 2, 0))
            )
            if separate_faces:
                sleeper.surface_facing = [f.normal * self.metro_side] * 2
            # A wide outlined cross-beam contrasts with the short top sleepers.
            z = -self.metro_side * self.underside_depth
            beam = crossbeams.line(
                [
                    f.point(side * wa / 2, z) + f.tangent * offset
                    for side, offset in (
                        (-1, -0.28),
                        (1, -0.28),
                        (1, 0.28),
                        (-1, 0.28),
                        (-1, -0.28),
                    )
                ]
            )
            beam.surface_facing = [f.normal * (-self.metro_side)] * 5
            for side in (-1, 1):
                crossbeams.line((f.point(side * wa / 2, 0), f.point(side * wa / 2, z)))
            if i % 3 == 0:
                points = []
                for j in range(17):
                    t = j / 16
                    s = a + (b - a) * t
                    w = r.width_at(s)
                    across = (2 * t - 1) * (1 if (i // 3) % 2 == 0 else -1) * w / 2
                    points.append(r.point(s, across, z))
                underbraces.line(points)
            for side in (-1, 1):
                low, high = (
                    (-half_height, half_height) if i % 2 == 0 else (half_height, -half_height)
                )
                if self.arches:
                    # Paris line 2 has an arched top chord ABOVE the deck:
                    # upright end posts and a higher crown on the train face.
                    self._add_truss_row(arches, bracing, i, a, b, side)
                else:
                    diagonal = []
                    for j in range(17):
                        s = a + (b - a) * j / 16
                        w = r.width_at(s)
                        diagonal.append(r.point(s, side * w / 2, low + (high - low) * j / 16))
                    detail.line(diagonal)
                    if i % 2 == 0:
                        detail.line(
                            (
                                r.point(a, side * wa / 2, -half_height),
                                r.point(a, side * wa / 2, half_height),
                            )
                        )
        parts = [detail, arches, bracing]
        if separate_faces:
            parts.extend((under, crossbeams, underbraces))
        return parts

    def _add_truss_row(self, arches, bracing, i, a, b, side):
        r = self.railway
        wa, wb = r.width_at(a), r.width_at(b)
        normal = self.metro_side
        points = []
        side_facing = []
        frame = r.frame((a + b) / 2)
        for j in range(25):
            s = a + (b - a) * j / 24
            w = r.width_at(s)
            points.append(
                r.point(
                    s,
                    side * w / 2,
                    normal * (self.truss_end_height + self.truss_rise * math.sin(math.pi * j / 24)),
                )
            )
            side_facing.append(frame.across * side)
        line = arches.line(points)
        line.panel = (i, side, normal)
        line.stations = tuple(a + (b - a) * j / 24 for j in range(25))
        line.arch_side = normal
        line.two_sided = True
        line.side_facing = side_facing
        for s, w in ((a, wa), (b, wb)):
            # Both ends belong to this bay. Relying on the next
            # bay's first post left an unsupported end when that
            # neighbor turned away from the camera.
            post = arches.line(
                (
                    r.point(s, side * w / 2, 0),
                    r.point(s, side * w / 2, normal * self.truss_end_height),
                )
            )
            post.panel = line.panel
            post.two_sided = True
            post.side_facing = [frame.across * side] * 2
        for j in range(1, self.truss_panels):
            fraction = j / self.truss_panels
            s = a + (b - a) * fraction
            w = r.width_at(s)
            height = self.truss_end_height + self.truss_rise * math.sin(math.pi * fraction)
            post = bracing.line(
                (
                    r.point(s, side * w / 2, 0),
                    r.point(s, side * w / 2, normal * height),
                )
            )
            post.panel = line.panel
            post.two_sided = True
            post.stations = (s, s)
            post.side_facing = [frame.across * side] * 2
        for j in range(self.truss_panels):
            u0, u1 = j / self.truss_panels, (j + 1) / self.truss_panels
            h0 = self.truss_end_height + self.truss_rise * math.sin(math.pi * u0)
            h1 = self.truss_end_height + self.truss_rise * math.sin(math.pi * u1)
            for z0, z1 in ((0, h1), (h0, 0)):
                points = []
                samples = []
                for k in range(9):
                    t = k / 8
                    s = a + (b - a) * (u0 + (u1 - u0) * t)
                    w = r.width_at(s)
                    points.append(r.point(s, side * w / 2, normal * (z0 + (z1 - z0) * t)))
                    samples.append(s)
                diagonal = bracing.line(points)
                diagonal.panel = line.panel
                diagonal.two_sided = True
                diagonal.stations = tuple(samples)
                diagonal.side_facing = [frame.across * side] * len(points)
