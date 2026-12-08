"""Page-space occlusion derived from the actual plotted outlines.

Rail, truss and train cells are opaque; large weave loops can stay transparent.
These polygons are internal visibility geometry and never exported as fills.
"""

from shapely import buffer, maximum_inscribed_circle, union_all
from shapely.geometry import Point, Polygon

from .plotter import line_parts


def polygons(geometry):
    if geometry.is_empty:
        return []
    if geometry.geom_type == "Polygon":
        return [geometry]
    return [p for g in getattr(geometry, "geoms", []) for p in polygons(g)]


def braid_occluder(lines, margin=0.8, pen_width=0.3, *, preserve_loop_interiors=False):
    """A constant printed gap to every exposed curve, including train outlines."""
    # Join the sub-pen gaps at visibility seams, without changing curve shape.
    connection = pen_width
    # Buffer original strokes before unioning. Buffering a noded line union
    # creates thousands of overlapping caps and made this stage take a minute.
    # Buffer distributes over union, so the mask and printed margin are unchanged.
    joined = union_all(buffer(lines, connection, quad_segs=32))
    regions = []
    for p in polygons(joined):
        holes = []
        if preserve_loop_interiors:
            for ring in p.interiors:
                hole = Polygon(ring)
                x0, y0, x1, y1 = hole.bounds
                # Small holes belong to rail, truss or train cells. Larger
                # cavities are the actual weave loops and remain transparent.
                if (
                    min(x1 - x0, y1 - y0) > 7.2
                    and maximum_inscribed_circle(hole, tolerance=0.025).length > 3.6
                ):
                    holes.append(ring.coords)
        regions.append(Polygon(p.exterior, holes))
    screen = union_all(regions)
    # Two half-pen widths separate the centre paths by margin + pen_width.
    return screen.buffer(margin + pen_width - connection, quad_segs=32)


def foreground_occluder(solid_silhouette, lines, margin=0.8, pen_width=0.3):
    """Use the same printed gap when the architecture is in front of a track."""
    if not lines:
        return solid_silhouette.buffer(margin + pen_width, quad_segs=32)
    # Hidden rear geometry must not create a larger, invisible white margin.
    # The closed, visible plot outline is the authoritative front silhouette.
    return braid_occluder(lines, margin, pen_width)


def background_parts(line, occluder, core=None, *, keep_lower=False):
    """Long wall profiles end at their first occlusion, without lower peeks."""
    clipped = line.intersection(core) if core is not None else line
    parts = line_parts(clipped.difference(occluder))
    x0, y0, x1, y1 = line.bounds
    if not keep_lower and x1 - x0 < 0.002 and y1 - y0 > 10:
        top = Point(min(line.coords, key=lambda p: p[1]))
        return [p for p in parts if p.distance(top) < 0.002]
    return parts
