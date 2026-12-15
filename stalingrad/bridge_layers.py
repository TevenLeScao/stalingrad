"""Whole-bridge passage layers: upper assemblies cover lower assemblies."""

import math
from dataclasses import dataclass

import numpy as np
from shapely import STRtree, get_coordinates, union_all
from shapely.affinity import affine_transform
from shapely.geometry import LineString, MultiPoint, Point, Polygon

from .plotter import HiddenLineSolver, Surface, line_parts, plane_from_points


@dataclass
class BridgeLayer:
    front: int
    front_u: float
    rear: int
    rear_u: float
    window: float
    cells: list
    polygon: object
    tree: object
    front_span: tuple | None = None
    rear_span: tuple | None = None
    front_name: str | None = None
    rear_name: str | None = None


def profile_cells(reference, camera, track, start, end, step=0.3, gap=0.2):
    if getattr(reference, "crossing_outline", "envelope") == "assembly":
        from .bridge_outline import assembly_cells

        return assembly_cells(reference, camera, track, start, end, gap)
    railway = reference.railways[track]
    mesh = reference.tracks[track]
    bays = getattr(mesh, "bay_count", max(8, round(railway.length / reference.options.bay)))
    depth = getattr(mesh, "deck_depth", 0.85)
    height = getattr(mesh, "truss_end_height", 0.9)
    rise = getattr(mesh, "truss_rise", 0.75)
    sections = []
    for station in np.linspace(start, end, math.ceil((end - start) / step) + 1):
        frame = railway.frame(station)
        width = railway.width_at(station)
        crown = (
            height + rise * math.sin(math.pi * ((station / railway.length * bays) % 1))
            if mesh.has_trusses
            else 0
        )
        sections.append(
            [
                camera.project(frame.point(side * width / 2, h * railway.metro_side))
                for side in (-1, 1)
                for h in (-depth, crown)
            ]
        )
    cells = []
    for left, right in zip(sections, sections[1:]):
        points = left + right
        polygon = MultiPoint([(x, y) for x, y, _ in points]).convex_hull.buffer(gap)
        if polygon.area > 1e-9:
            cells.append((polygon, min(d for _, _, d in points) - 0.25))
    return cells


def junction_layers(reference, camera, junction, step=0.3, gap=0.2):
    strands = {s.name: s for s in junction.strands}
    profiles = {}
    for strand in junction.strands:
        railway = reference.railways[strand.track]
        cells = profile_cells(
            reference,
            camera,
            strand.track,
            railway.station_at_parameter(strand.start),
            railway.station_at_parameter(strand.end),
            step,
            gap,
        )
        polygons = [p for p, _ in cells]
        profiles[strand.name] = (cells, union_all(polygons), STRtree(polygons))
    result = []
    for i, name in enumerate(junction.top_to_bottom):
        upper = strands[name]
        cells, polygon, tree = profiles[name]
        for lower_name in junction.top_to_bottom[i + 1 :]:
            lower = strands[lower_name]
            result.append(
                BridgeLayer(
                    upper.track,
                    (upper.start + upper.end) / 2,
                    lower.track,
                    (lower.start + lower.end) / 2,
                    0,
                    cells,
                    polygon,
                    tree,
                    (upper.start, upper.end),
                    (lower.start, lower.end),
                    name,
                    lower_name,
                )
            )
    for connection in junction.connections():
        railway = reference.railways[connection.track]
        cells = profile_cells(
            reference,
            camera,
            connection.track,
            railway.station_at_parameter(connection.start),
            railway.station_at_parameter(connection.end),
            step,
            gap,
        )
        polygons = [p for p, _ in cells]
        polygon = union_all(polygons)
        tree = STRtree(polygons)
        source = strands[connection.source]
        target = strands[connection.target]
        incident = (junction.rank(source), junction.rank(target))
        for strand in junction.strands:
            if strand.name in (connection.source, connection.target):
                continue
            rank = junction.rank(strand)
            if rank > max(incident):
                result.append(
                    BridgeLayer(
                        connection.track,
                        (connection.start + connection.end) / 2,
                        strand.track,
                        (strand.start + strand.end) / 2,
                        0,
                        cells,
                        polygon,
                        tree,
                        (connection.start, connection.end),
                        (strand.start, strand.end),
                        connection.name,
                        strand.name,
                    )
                )
            elif rank < min(incident):
                upper_cells, upper_polygon, upper_tree = profiles[strand.name]
                result.append(
                    BridgeLayer(
                        strand.track,
                        (strand.start + strand.end) / 2,
                        connection.track,
                        (connection.start + connection.end) / 2,
                        0,
                        upper_cells,
                        upper_polygon,
                        upper_tree,
                        (strand.start, strand.end),
                        (connection.start, connection.end),
                        strand.name,
                        connection.name,
                    )
                )
            elif profiles[strand.name][1].intersection(polygon).area > 1e-6:
                raise ValueError(
                    f"Junction connection overlaps an intermediate layer: {connection.name}, {strand.name}"
                )
    return result


def passage_layers(reference, camera, central_radius=6.0, window=12.0, step=0.3, gap=0.2):
    junction = getattr(reference, "junction_spec", None)
    if junction is not None:
        return junction_layers(reference, camera, junction, step, gap)
    layers = []
    for crossing in reference.crossings:
        if crossing.a > 1 or crossing.b > 1:
            continue
        a = reference.railways[crossing.a].center(crossing.ua)
        b = reference.railways[crossing.b].center(crossing.ub)
        if central_radius is not None and math.hypot(a.x, a.z) > central_radius:
            continue
        front, fu, rear, ru = (
            (crossing.a, crossing.ua, crossing.b, crossing.ub)
            if a.y > b.y
            else (crossing.b, crossing.ub, crossing.a, crossing.ua)
        )
        railway = reference.railways[front]
        station = railway.station_at_parameter(fu)
        cells = profile_cells(
            reference, camera, front, station - window, station + window, step, gap
        )
        if cells:
            polygons = [p for p, _ in cells]
            layers.append(
                BridgeLayer(
                    front, fu, rear, ru, window, cells, union_all(polygons), STRtree(polygons)
                )
            )
    return layers


def matches_passage(layer, parameter, railway):
    if layer.rear_span is not None:
        return layer.rear_span[0] <= parameter % 1 <= layer.rear_span[1]
    return abs((parameter - layer.rear_u + 0.5) % 1 - 0.5) * railway.length < layer.window + 3


def carrier_parameters(reference, mesh, primitive):
    values = getattr(primitive, "braid_parameters", None)
    if values is None:
        stations = getattr(primitive, "metro_stations", None)
        if stations is not None:
            railway = reference.railways[mesh.railway_index]
            values = tuple(railway.parameter(s) % 1 for s in stations)
    return values if values is not None and len(values) == len(primitive.points) else None


class WholeBridgeVisibility:
    """Clip only the identified lower passage; never trim the upper assembly."""

    def __init__(self, reference, camera, gap=0.2, central_radius=6.0):
        self.reference = reference
        self.camera = camera
        self.layers = passage_layers(reference, camera, gap=gap, central_radius=central_radius)
        unique = {}
        for layer in self.layers:
            unique.setdefault(layer.front_name or id(layer.cells), layer.cells)
        self.shadow_solver = HiddenLineSolver(
            [Surface(p, (0, 0, d)) for cells in unique.values() for p, d in cells]
        )
        self.strand_masks = {}
        junction = getattr(reference, "junction_spec", None)
        if junction is not None:
            for strand in tuple(junction.strands) + junction.connections():
                polygons = [
                    layer.polygon for layer in self.layers if layer.rear_name == strand.name
                ]
                self.strand_masks[strand.name] = union_all(polygons) if polygons else None
        self.connection_solvers = {}
        if junction is not None:
            for strand in junction.strands:
                if strand.name not in unique:
                    railway = reference.railways[strand.track]
                    unique[strand.name] = profile_cells(
                        reference,
                        camera,
                        strand.track,
                        railway.station_at_parameter(strand.start),
                        railway.station_at_parameter(strand.end),
                        gap=gap,
                    )
            connection_profiles = {}
            for connection in junction.connections():
                railway = reference.railways[connection.track]
                connection_profiles[connection.name] = unique.get(connection.name) or profile_cells(
                    reference,
                    camera,
                    connection.track,
                    railway.station_at_parameter(connection.start),
                    railway.station_at_parameter(connection.end),
                    gap=gap,
                )
            # Connections are joins, not additional crossings with their ends.
            for item in tuple(junction.strands) + junction.connections():
                shadow_cells = []
                for connection in junction.connections():
                    if item.name in (connection.name, connection.source, connection.target):
                        continue
                    shadow_cells.extend(connection_profiles[connection.name])
                self.connection_solvers[item.name] = HiddenLineSolver(
                    [Surface(p, (0, 0, d)) for p, d in shadow_cells]
                )
            unique.update(connection_profiles)
            all_cells = [cell for cells in unique.values() for cell in cells]
            self.shadow_solver = HiddenLineSolver([Surface(p, (0, 0, d)) for p, d in all_cells])
        self.local_solvers = {}
        self.junction_surface_ids = set()
        if junction is not None:
            items = tuple(junction.strands) + junction.connections()
            for item in items:
                spans = [(item.start, item.end)]
                for connection in junction.connections():
                    if item.name in (connection.source, connection.target):
                        spans.append((connection.start, connection.end))
                    elif item.name == connection.name:
                        spans.extend(
                            (s.start, s.end)
                            for s in junction.strands
                            if s.name in (connection.source, connection.target)
                        )
                surfaces = []
                for primitive in reference.tracks[item.track].primitives:
                    values = carrier_parameters(reference, reference.tracks[item.track], primitive)
                    if not primitive.fill or not hasattr(primitive, "deck_role") or values is None:
                        continue
                    first = values[0]
                    mid = (
                        first + sum((v - first + 0.5) % 1 - 0.5 for v in values) / len(values)
                    ) % 1
                    if self.visibility_occurrence(item.track, mid) or junction.connection(
                        item.track, mid
                    ):
                        self.junction_surface_ids.add(id(primitive))
                    if not any(start <= mid <= end for start, end in spans):
                        continue
                    points = [
                        camera.project(p)
                        for p in getattr(primitive, "braid_source_points", primitive.points)
                    ]
                    plane = plane_from_points(points)
                    polygon = Polygon([p[:2] for p in points])
                    if plane and polygon.is_valid and polygon.area > 1e-9:
                        surfaces.append(Surface(polygon, plane))
                self.local_solvers[item.name] = HiddenLineSolver(surfaces)
        self.carriers = {}
        for mesh in reference.tracks:
            if mesh.railway_index > 1:
                continue
            for primitive in mesh.primitives:
                values = carrier_parameters(reference, mesh, primitive)
                if values is not None:
                    self.carriers[id(primitive)] = (mesh.railway_index, values)

    def visibility_occurrence(self, track, parameter):
        """Keep a strand's lifted approach attached to the same assembly.

        Depth blends extend beyond the fixed band. Treating those approaches
        as unrelated ink makes a strand's own profile cut its continuing edge.
        Selection uses carrier stations, including the periodic seam.
        """
        junction = getattr(self.reference, "junction_spec", None)
        if junction is None:
            return None
        strand = junction.occurrence(track, parameter)
        if strand is not None or junction.connection(track, parameter):
            return strand
        railway = self.reference.railways[track]
        station = railway.station_at_parameter(parameter % 1)
        candidates = []
        for item in junction.strands:
            if item.track != track:
                continue
            distance = min(
                abs(
                    (station - railway.station_at_parameter(u) + railway.length / 2)
                    % railway.length
                    - railway.length / 2
                )
                for u in (item.start, item.end)
            )
            if distance <= junction.blend_length + 1e-8:
                candidates.append((distance, item.name, item))
        return min(candidates, key=lambda row: row[:2])[2] if candidates else None

    def forbidden_joins(self, owner, projection):
        """Keep ordinary continuity repairs outside actual upper-passage masks."""
        track = next(
            (mesh.railway_index for mesh in self.reference.tracks if owner.startswith(mesh.owner)),
            None,
        )
        junction = getattr(self.reference, "junction_spec", None)
        named = (
            next(
                (
                    strand.name
                    for strand in junction.strands
                    if f" / strand {strand.name} / " in owner
                ),
                None,
            )
            if junction
            else None
        )
        if named is not None:
            mask = self.strand_masks[named]
            if mask is None:
                return None
            return affine_transform(
                mask,
                [
                    projection.scale,
                    0,
                    0,
                    projection.scale,
                    projection.offset_x,
                    projection.offset_y,
                ],
            )
        polygons = [layer.polygon for layer in self.layers if layer.rear == track]
        if not polygons:
            return None
        return affine_transform(
            union_all(polygons),
            [projection.scale, 0, 0, projection.scale, projection.offset_x, projection.offset_y],
        )

    def shadow_clip(self, a, b, solver=None):
        line = LineString((a[:2], b[:2]))
        if line.length < 1e-9:
            return []
        active = solver or self.shadow_solver
        if not active.surfaces:
            return [(a, b)]
        visible = active.segment(a, b)
        if (
            len(visible) == 1
            and all(abs(x - y) < 1e-10 for x, y in zip(visible[0][0], a[:2]))
            and all(abs(x - y) < 1e-10 for x, y in zip(visible[0][-1], b[:2]))
        ):
            return [(a, b)]
        result = []
        for piece in visible:
            points = []
            for xy in (piece[0], piece[-1]):
                t = line.project(Point(xy)) / line.length
                points.append((xy[0], xy[1], a[2] + (b[2] - a[2]) * t))
            result.append(tuple(points))
        return result

    def segment_carrier(self, primitive, index, a, b):
        carrier = self.carriers.get(id(primitive))
        if carrier is None:
            return None
        track, values = carrier
        u0, u1 = values[index : index + 2]
        du = (u1 - u0 + 0.5) % 1 - 0.5
        original_a = np.array(self.camera.project(primitive.points[index]))
        direction = np.array(self.camera.project(primitive.points[index + 1])) - original_a
        norm = float(direction.dot(direction))
        t = (
            float((np.array(a) + np.array(b) - 2 * original_a).dot(direction) / (2 * norm))
            if norm > 1e-12
            else 0.5
        )
        return track, (u0 + du * t) % 1

    def assembly_name(self, owner):
        return next((name for name in self.local_solvers if f" / strand {name} / " in owner), None)

    def local_clip(self, primitive, index, a, b, owner):
        if owner.endswith(("/ girder outlines", "/ underside girders")):
            # Boundary curves stay continuous within their own carrier.
            # Arches and braces still obey physical local slab occlusion.
            return [(a, b)]
        name = self.assembly_name(owner)
        source = getattr(primitive, "braid_source_points", primitive.points)
        solver = self.local_solvers.get(name)
        if source is None or solver is None or not solver.surfaces:
            return [(a, b)]
        original_a, original_b = [self.camera.project(p) for p in source[index : index + 2]]
        direction = np.array(original_b[:2]) - np.array(original_a[:2])
        norm = float(direction.dot(direction))
        if norm < 1e-12:
            return []
        t0 = float((np.array(a[:2]) - np.array(original_a[:2])).dot(direction) / norm)
        t1 = float((np.array(b[:2]) - np.array(original_a[:2])).dot(direction) / norm)
        da = original_a[2] + (original_b[2] - original_a[2]) * t0 + 0.045
        db = original_a[2] + (original_b[2] - original_a[2]) * t1 + 0.045
        line = LineString((a[:2], b[:2]))
        result = []
        for piece in solver.segment((a[0], a[1], da), (b[0], b[1], db)):
            ends = []
            for xy in (piece[0], piece[-1]):
                t = line.project(Point(xy)) / line.length
                ends.append((xy[0], xy[1], a[2] + (b[2] - a[2]) * t))
            result.append(tuple(ends))
        return result

    def stroke_owner(self, primitive, index, a, b, owner):
        junction = getattr(self.reference, "junction_spec", None)
        carrier = self.segment_carrier(primitive, index, a, b)
        strand = (
            self.visibility_occurrence(*carrier)
            if junction is not None and carrier is not None
            else None
        )
        if strand is None and junction is not None and carrier is not None:
            strand = junction.connection(*carrier)
        if strand is None or " / " not in owner:
            return owner
        prefix, detail = owner.rsplit(" / ", 1)
        arch_row = (
            f" / arch row {primitive.panel[1]}"
            if getattr(self.reference, "paired_arches", False)
            and hasattr(primitive, "panel")
            and owner.endswith(("/ side arches", "/ truss bracing"))
            else ""
        )
        return f"{prefix} / strand {strand.name}{arch_row} / {detail}"

    def clip(self, primitive, index, a, b):
        carrier = self.segment_carrier(primitive, index, a, b)
        if carrier is None:
            return self.shadow_clip(a, b)
        track, u = carrier
        junction = getattr(self.reference, "junction_spec", None)
        strand = self.visibility_occurrence(track, u) if junction else None
        if strand is None and junction is not None:
            strand = junction.connection(track, u)
        if strand is not None:
            mask = self.strand_masks[strand.name]
            if mask is None:
                return self.shadow_clip(a, b, self.connection_solvers.get(strand.name))
        elif junction is not None:
            return self.shadow_clip(a, b)
        else:
            railway = self.reference.railways[track]
            masks = [
                layer.polygon
                for layer in self.layers
                if layer.rear == track and matches_passage(layer, u, railway)
            ]
            if not masks:
                return [(a, b)]
            mask = union_all(masks)
        line = LineString((a[:2], b[:2]))
        if line.length < 1e-9:
            return []
        result = []
        for piece in line_parts(line.difference(mask)):
            ends = []
            for xy in (piece.coords[0], piece.coords[-1]):
                t = line.project(Point(xy)) / line.length
                ends.append((xy[0], xy[1], a[2] + (b[2] - a[2]) * t))
            pieces = (
                self.shadow_clip(*ends, self.connection_solvers.get(strand.name))
                if strand is not None and junction
                else [tuple(ends)]
            )
            result.extend(pieces)
        return result


def audit_whole_bridge_layers(reference, camera, clearance=0.5, gap=0.2, central_radius=6.0):
    layers = passage_layers(reference, camera, gap=gap, central_radius=central_radius)
    minimum = math.inf
    checked = 0
    conflicts = []
    for layer in layers:
        railway = reference.railways[layer.rear]
        for primitive in reference.tracks[layer.rear].primitives:
            if primitive.owner.endswith("/ simple iron columns"):
                continue
            values = carrier_parameters(reference, reference.tracks[layer.rear], primitive)
            if values is None or not any(matches_passage(layer, u, railway) for u in values):
                continue
            projected = [camera.project(p) for p in primitive.points]
            if primitive.fill:
                polygon = Polygon([p[:2] for p in projected])
                plane = plane_from_points(projected)
                carrier_plane = plane_from_points(
                    [
                        (p[0], p[1], (u - layer.rear_u + 0.5) % 1 - 0.5)
                        for p, u in zip(projected, values)
                    ]
                )
                if plane is None or carrier_plane is None or polygon.area < 1e-9:
                    continue
                for j in layer.tree.query(polygon):
                    cell, upper = layer.cells[int(j)]
                    coords = get_coordinates(polygon.intersection(cell))
                    for x, y in coords:
                        gap = upper - (plane[0] * x + plane[1] * y + plane[2])
                        checked += 1
                        minimum = min(minimum, gap)
                        if gap < clearance:
                            u = (
                                layer.rear_u
                                + carrier_plane[0] * x
                                + carrier_plane[1] * y
                                + carrier_plane[2]
                            ) % 1
                            conflicts.append(
                                dict(
                                    clearance=float(gap),
                                    rear=layer.rear,
                                    rear_parameter=float(u),
                                    front=layer.front,
                                    position=(float(x), float(y)),
                                )
                            )
            elif primitive.stroke:
                for i, (a, b) in enumerate(zip(projected, projected[1:])):
                    du = (values[i + 1] - values[i] + 0.5) % 1 - 0.5
                    u = (values[i] + du / 2) % 1
                    if not matches_passage(layer, u, railway):
                        continue
                    line = LineString((a[:2], b[:2]))
                    if line.length < 1e-9:
                        continue
                    for j in layer.tree.query(line):
                        cell, upper = layer.cells[int(j)]
                        for piece in line_parts(line.intersection(cell)):
                            for x, y in (piece.coords[0], piece.coords[-1]):
                                t = line.project(Point(x, y)) / line.length
                                gap = upper - (a[2] + (b[2] - a[2]) * t)
                                checked += 1
                                minimum = min(minimum, gap)
                                if gap < clearance:
                                    du = (values[i + 1] - values[i] + 0.5) % 1 - 0.5
                                    conflicts.append(
                                        dict(
                                            clearance=float(gap),
                                            rear=layer.rear,
                                            rear_parameter=float((values[i] + du * t) % 1),
                                            front=layer.front,
                                            position=(float(x), float(y)),
                                        )
                                    )
    return dict(
        checks_passed=not conflicts and checked > 0,
        definition="The complete upper deck-and-arch assembly covers all lower assembly ink",
        passage_layers=len(layers),
        geometry_points_checked=checked,
        minimum_clearance=minimum if checked else None,
        conflicts=conflicts[:12],
        worst_conflict=min(conflicts, key=lambda c: c["clearance"]) if conflicts else None,
    )
