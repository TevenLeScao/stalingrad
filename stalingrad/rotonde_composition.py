"""Reusable corner placement and weave occlusion for the Rotonde drawing."""

import math
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass
from pathlib import Path
from time import perf_counter

from shapely import STRtree, union_all
from shapely.affinity import affine_transform, translate
from shapely.geometry import LineString, box

from .composition_occlusion import background_parts, braid_occluder
from .geometry import Mesh
from .iteration_cache import module_dependencies, source_fingerprint
from .plotter import PlotterRenderer, line_parts
from .projection import Page
from .rotonde_views import project_rotonde
from .stroke_font import stroke_text
from .svg import parse_polyline_path
from .vector_cache import vector_key

REFERENCE_BRAID = Path(__file__).resolve().parents[1] / "references/rotondes/braid.svg"
NS = "{http://www.w3.org/2000/svg}"


def bounds(lines):
    if not lines:
        raise ValueError("Cannot fit an empty drawing")
    return (
        min(l.bounds[0] for l in lines),
        min(l.bounds[1] for l in lines),
        max(l.bounds[2] for l in lines),
        max(l.bounds[3] for l in lines),
    )


def path_markup(lines):
    return "".join(f'<path d="{PlotterRenderer._path(line.coords)}"/>' for line in lines)


@dataclass(frozen=True)
class RotondeCompositionOptions:
    reference_width: float = 106.0
    cutaway_scale: float = 0.85
    braid_rotation: float = -17.0
    reference_rotation: float = -14.0
    track_margin: float = 0.8
    pen_width: float = 0.3

    def __post_init__(self):
        if not all(math.isfinite(v) for v in asdict(self).values()):
            raise ValueError("Composition options must be finite")
        if (
            min(self.reference_width, self.cutaway_scale, self.pen_width) <= 0
            or self.track_margin < 0
        ):
            raise ValueError("Widths and scales must be positive; track margin cannot be negative")


@dataclass(frozen=True)
class CornerPlacement:
    width: float
    corner: str
    anchor: tuple

    def apply(self, lines):
        """Uniform scaling of the retained drawing, anchored at a frame corner."""
        if (
            not math.isfinite(self.width)
            or self.width <= 0
            or self.corner not in {"lower-left", "upper-right"}
            or not all(math.isfinite(v) for v in self.anchor)
        ):
            raise ValueError("A positive width and a supported corner are required")
        x0, y0, x1, y1 = bounds(lines)
        if x1 <= x0:
            raise ValueError("The drawing must have nonzero width")
        scale = self.width / (x1 - x0)
        sized = [affine_transform(line, [scale, 0, 0, scale, 0, 0]) for line in lines]
        ax, ay = self.anchor
        dx, dy = (
            (ax - x0 * scale, ay - y1 * scale)
            if self.corner == "lower-left"
            else (ax - x1 * scale, ay - y0 * scale)
        )
        return [translate(line, dx, dy) for line in sized], scale


def retained_rotonde(view):
    """Keep the complete exterior or the cutaway's cylindrical core and counter."""
    projection = view.projection
    factor = 1 / projection.scale
    lines = [
        affine_transform(
            line,
            [factor, 0, 0, factor, -factor * projection.offset_x, -factor * projection.offset_y],
        )
        for line in view.lines
    ]
    if view.name == "cutaway":
        _, y0, _, y1 = bounds(lines)
        half = view.radius + 0.58
        core = box(view.horizontal_center - half, -1000, view.horizontal_center + half, 1000)
        lines = [
            part
            for line in lines
            if line.bounds[1] <= y1 - (y1 - y0) * 0.09
            for part in line_parts(line.intersection(core))
        ]
    return lines


def fit_braid(groups, rotation_delta):
    """Rigid rotation followed by a single uniform page fit for every track part."""
    angle = math.radians(rotation_delta)
    c, s = math.cos(angle), math.sin(angle)
    cx, cy = 148.5, 106.5
    rotation = [c, -s, s, c, cx - c * cx + s * cy, cy - s * cx - c * cy]
    turned = affine_transform(union_all([line for lines in groups for line in lines]), rotation)
    x0, y0, x1, y1 = turned.bounds
    factor = min(274 / (x1 - x0), 172 / (y1 - y0))
    matrix = [
        factor * c,
        -factor * s,
        factor * s,
        factor * c,
        factor * rotation[4] + cx - factor * (x0 + x1) / 2,
        factor * rotation[5] + cy - factor * (y0 + y1) / 2,
    ]

    def transform(line):
        moved = affine_transform(line, matrix)
        return LineString([(round(x, 3), round(y, 3)) for x, y in moved.coords])

    return [[transform(line) for line in lines] for lines in groups], matrix, factor


@dataclass
class RotondeComposition:
    options: RotondeCompositionOptions
    models: dict
    tracks: list
    layout: dict
    timings: dict
    cache_hits: dict

    def geometry_markup(self):
        return "".join(
            f'<g id="{name}">{path_markup(lines)}</g>' for name, lines in self.models.items()
        ) + "".join(
            f'<g id="swap-weave-{i}">{path_markup(lines)}</g>'
            for i, lines in enumerate(self.tracks, 1)
        )

    def document(self):
        labels = path_markup(
            [LineString(p) for p in stroke_text("STALINGRAD / ROTONDES INVERSEES", 8, 6, 3.5)]
        )
        frame = (
            '<g id="swap-frame">'
            + path_markup([LineString([(289, 17), (289, 196), (8, 196), (8, 17), (289, 17)])])
            + "</g>"
        )
        renderer = PlotterRenderer(Mesh("ground"), [], pen_width=self.options.pen_width)
        return renderer._document(297, 210, labels + self.geometry_markup() + frame)


def compose_rotondes(options=None, *, braid_path=REFERENCE_BRAID, cache=None):
    options = options or RotondeCompositionOptions()
    timings, hits, start = {}, {}, perf_counter()
    root = ET.parse(braid_path).getroot()
    groups = []
    for i in range(1, 4):
        group = root.find(f'.//*[@id="layered-metro-{i}"]')
        if group is None:
            raise ValueError(f"Missing braid route {i}")
        groups.append(
            [LineString(parse_polyline_path(p.attrib["d"])) for p in group.findall(NS + "path")]
        )
    tracks, matrix, fit_scale = fit_braid(
        groups, options.braid_rotation - options.reference_rotation
    )
    flat_tracks = [line for lines in tracks for line in lines]
    timings["braid_fit_s"] = perf_counter() - start
    start = perf_counter()
    directory = Path(__file__).parent
    source = source_fingerprint(
        directory, module_dependencies(directory, ("composition_occlusion",))
    )
    key = vector_key(
        source,
        {
            "margin": options.track_margin,
            "pen_width": options.pen_width,
            "preserve_loop_interiors": True,
        },
        flat_tracks,
    )
    stored = cache.load("masks", key) if cache else None
    hits["mask"] = stored is not None and stored[0].geom_type in {"Polygon", "MultiPolygon"}
    mask = (
        stored[0]
        if hits["mask"]
        else braid_occluder(
            flat_tracks, options.track_margin, options.pen_width, preserve_loop_interiors=True
        )
    )
    if cache and not hits["mask"]:
        cache.save("masks", key, mask)
    timings["track_mask_s"] = perf_counter() - start
    start = perf_counter()
    views = {
        name: project_rotonde(name, pen_width=options.pen_width, cache=cache)
        for name in ("cutaway", "exterior")
    }
    hits.update({name: view.cache_hit for name, view in views.items()})
    timings["architectural_views_s"] = perf_counter() - start
    start = perf_counter()
    models, layout = {}, {}
    tree = STRtree(flat_tracks)
    for name, placement in (
        (
            "cutaway",
            CornerPlacement(
                options.reference_width * options.cutaway_scale, "lower-left", (9.2, 194.8)
            ),
        ),
        ("exterior", CornerPlacement(options.reference_width, "upper-right", (286, 20))),
    ):
        placed, scale = placement.apply(retained_rotonde(views[name]))
        model_bounds = bounds(placed)
        visible = [
            part
            for line in placed
            for part in background_parts(line, mask, keep_lower=True)
            if part.length >= 0.55
        ]
        # The exported coordinates are authoritative for clearance checks.
        visible = [
            LineString([(round(x, 3), round(y, 3)) for x, y in line.coords]) for line in visible
        ]
        if not visible:
            raise ValueError(f"No visible {name} linework")
        _, distances = tree.query_nearest(visible, all_matches=False, return_distance=True)
        clearance = float(min(distances))
        if clearance < options.track_margin + options.pen_width - 0.003:
            raise ValueError(f"{name} violates the printed track clearance")
        x0, y0, x1, y1 = model_bounds
        fx, fy, fw, fh = Page().drawing_rect
        if not (fx <= x0 < x1 <= fx + fw and fy <= y0 < y1 <= fy + fh):
            raise ValueError(f"{name} does not fit inside the drawing frame")
        models[f"swap-{name}-{placement.corner}"] = visible
        layout[name] = {
            "corner": placement.corner,
            "azimuth": views[name].projection.camera.azimuth,
            "elevation": views[name].projection.camera.elevation,
            "bounds": model_bounds,
            "world_scale_mm_per_unit": scale,
            "total_width_mm": x1 - x0,
            "footprint_area_mm2": (x1 - x0) * (y1 - y0),
            "visible_paths": len(visible),
            "minimum_track_clearance_mm": clearance,
        }
    timings["placement_and_clipping_s"] = perf_counter() - start
    layout["composition"] = {
        "options": asdict(options),
        "foreground": "weave",
        "braid_relative_affine": matrix,
        "braid_relative_scale": fit_scale,
        "cutaway_to_exterior_footprint_area": layout["cutaway"]["footprint_area_mm2"]
        / layout["exterior"]["footprint_area_mm2"],
    }
    return RotondeComposition(options, models, tracks, layout, timings, hits)
