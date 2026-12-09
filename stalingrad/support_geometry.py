"""One support model shared by construction, placement and central omission."""

from dataclasses import dataclass

from . import palette as P
from .architecture import Column
from .geometry import Mesh, Vec3
from .ribbon_geometry import transform_mesh


@dataclass(frozen=True)
class SupportStyle:
    depth: float = 8.6
    column_height: float = 8.44
    radius: float = 0.32
    lateral_fraction: float = 0.38
    base_height: float = 0.36
    capital_height: float = 0.26
    header_width: float = 0.55
    header_depth: float = 0.32
    visible_start: float = 0.7
    visible_end: float = 8.15
    exclusion_margin: float = 0.6


DEFAULT_SUPPORT_STYLE = SupportStyle()


def support_axes(railway, station, metro_side, *, full=False, style=DEFAULT_SUPPORT_STYLE):
    frame = railway.frame(station)
    width = railway.width_at(station)
    ends = (0.0, style.depth) if full else (style.visible_start, style.visible_end)
    return tuple(
        tuple(
            frame.point(metro_side * lateral * width * style.lateral_fraction, -metro_side * depth)
            for depth in ends
        )
        for lateral in (-1, 1)
    )


def add_support_pair(mesh, railway, station, metro_side, style=DEFAULT_SUPPORT_STYLE):
    """Attach a complete capital and two columns to the underside of the deck."""
    frame = railway.frame(station)
    width = railway.width_at(station)
    owner = mesh.owner + " / simple iron columns"
    base_z, height = -style.depth, style.column_height

    def pose(point):
        return (
            frame.origin
            + frame.tangent * point.x
            + frame.across * (metro_side * point.y)
            + frame.normal * (metro_side * point.z)
        )

    mesh.support_stations.append(station)
    for side in (-1, 1):
        source = Column(
            Vec3(0, side * width * style.lateral_fraction, base_z),
            height,
            style.radius,
            P.STEEL,
            iron=True,
        ).build()
        sparse = []
        for piece in source.primitives:
            lower = min(q.z - base_z for q in piece.points)
            upper = max(q.z - base_z for q in piece.points)
            shaft = upper - lower > 2
            if len(piece.points) != 4 or not (
                upper <= style.base_height + 1e-6
                or lower >= height - style.capital_height - 1e-6
                or shaft
            ):
                continue
            if shaft:
                piece.points = tuple(
                    Vec3(
                        q.x,
                        q.y,
                        base_z
                        + (
                            style.base_height if q.z - base_z < 1 else height - style.capital_height
                        ),
                    )
                    for q in piece.points
                )
            piece.details = []
            piece.stroke = None
            sparse.append(piece)
        source.primitives = sparse
        column = transform_mesh(source, pose, owner)
        foot = sum((p.center for p in column.primitives[:6]), Vec3(0, 0, 0)) * (1 / 6)
        mesh.pillar_records.append((station, foot))
        mesh.extend(column)
    headers = Mesh(mesh.owner + " / pillar crossbar")
    headers.box(
        Vec3(0, 0, -style.header_depth / 2),
        Vec3(style.header_width, width, style.header_depth),
        P.STEEL,
        transform=pose,
        stroke=None,
    )
    vertices = tuple({q for p in headers.primitives for q in p.points})
    mesh.header_records.append((station, vertices))
    # Preserve the flush bearing geometry, but avoid drawing its top perimeter
    # across the rails. Its bottom and corners belong to the underside view.
    bottom = [
        Vec3(x, y, -style.header_depth)
        for x, y in (
            (-style.header_width / 2, -width / 2),
            (style.header_width / 2, -width / 2),
            (style.header_width / 2, width / 2),
            (-style.header_width / 2, width / 2),
        )
    ]
    outline = headers.line([pose(point) for point in bottom + bottom[:1]])
    outline.surface_facing = (frame.normal * -metro_side,) * len(outline.points)
    for point in bottom:
        corner = headers.line((pose(point), pose(Vec3(point.x, point.y, 0))))
        corner.surface_facing = (frame.normal * -metro_side,) * 2
    mesh.extend(headers)
