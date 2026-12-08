"""Camera projections of the shared architectural model, independent of layout."""

import math
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

from shapely.geometry import LineString, MultiLineString

from .geometry import Camera, Mesh
from .iteration_cache import module_dependencies, source_fingerprint
from .projection import Projection
from .rotonde_geometry import ExactRotondeRenderer, RotondeStudy
from .svg import SVG_HEADER, View, parse_polyline_path
from .vector_cache import vector_key

DETAIL_RECT = (8, 15, 134, 115)
CAMERAS = {
    "exterior": Camera(45, 23),
    "cutaway": Camera(90, 13),
    "frontal": Camera(90, 8),
    "plan": Camera(90, 90),
}
NS = "{http://www.w3.org/2000/svg}"


@dataclass(frozen=True)
class RotondeView:
    name: str
    lines: tuple
    projection: Projection
    radius: float
    horizontal_center: float
    cache_hit: bool = False


def project_rotonde(name, *, camera=None, model=None, pen_width=0.3, cache=None):
    if name not in CAMERAS:
        raise ValueError(f"Unknown Rotonde view: {name}")
    camera = camera or CAMERAS[name]
    model = model or RotondeStudy()
    directory = Path(__file__).parent
    source = source_fingerprint(directory, module_dependencies(directory, ("rotonde_views",)))
    key = vector_key(
        source,
        {
            "view": name,
            "camera": [
                camera.azimuth,
                camera.elevation,
                camera.target.x,
                camera.target.y,
                camera.target.z,
            ],
            "rect": DETAIL_RECT,
            "model": [model.radius, model.height, model.bays],
            "pen_width": pen_width,
        },
    )
    stored = cache.load("views", key) if cache else None
    if stored and stored[0].geom_type == "MultiLineString":
        geometry, metadata = stored
        try:
            projection = Projection(camera, *metadata["projection"])
            if projection.scale <= 0 or not all(
                math.isfinite(v)
                for v in [
                    projection.scale,
                    projection.offset_x,
                    projection.offset_y,
                    metadata["horizontal_center"],
                ]
            ):
                raise ValueError("Invalid cached projection")
            return RotondeView(
                name,
                tuple(geometry.geoms),
                projection,
                model.radius,
                metadata["horizontal_center"],
                True,
            )
        except (KeyError, TypeError, ValueError):
            pass
    mesh = model.cutaway() if name == "cutaway" else model.exterior()
    projection = Projection.fit(mesh.primitives, camera, DETAIL_RECT)
    renderer = ExactRotondeRenderer(Mesh("ground"), [mesh], pen_width=pen_width, crease_angle=36)
    raw = renderer._view(View(name.upper(), camera), DETAIL_RECT, "detail-" + name)
    root = ET.fromstring(f"<svg {SVG_HEADER}>{raw}</svg>")
    lines = tuple(
        LineString(parse_polyline_path(p.attrib["d"]))
        for group in root.iter(NS + "g")
        if "data-structure" in group.attrib
        for p in group.findall(NS + "path")
    )
    horizontal_center = (75 - projection.offset_x) / projection.scale
    if cache:
        cache.save(
            "views",
            key,
            MultiLineString(lines),
            {
                "projection": [projection.scale, projection.offset_x, projection.offset_y],
                "horizontal_center": horizontal_center,
            },
        )
    return RotondeView(name, lines, projection, model.radius, horizontal_center)
