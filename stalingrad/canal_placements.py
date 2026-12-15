"""Compare twist locations at one scale without replacing the accepted drawing."""

import json
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from .canal_detail_sheet import path_string
from .canal_export import export_canal
from .canal_iteration import build_cached_itinerary
from .canal_itinerary_check import export_fixed_itinerary
from .canal_profile import TWISTED_PROFILE, CanalDetailOptions
from .metro_export import validate_plot
from .preview import render_preview
from .stroke_font import stroke_text
from .svg import parse_polyline_path


@dataclass(frozen=True)
class TwistPlacement:
    key: str
    title: str
    description: str
    start: float

    def profile(self):
        span = 0.257
        return replace(
            TWISTED_PROFILE,
            twist_spans=(
                (self.start, self.start + span),
                (self.start + 0.5, self.start + 0.5 + span),
            ),
        )


PLACEMENTS = (
    TwistPlacement(
        "01-knot-exits",
        "1 / KNOT EXITS",
        "Turns move towards the two exits of the central knot.",
        0.185,
    ),
    TwistPlacement(
        "02-outer-bends",
        "2 / OUTER BENDS",
        "Turns move around the outer bends, opening the central weave.",
        0.290,
    ),
    TwistPlacement(
        "03-approaches-returns",
        "3 / APPROACHES AND RETURNS",
        "Turns occupy the incoming and returning diagonals, crossing the loop seam.",
        0.420,
    ),
)

OUTER_AND_CENTRAL_PROFILE = replace(
    PLACEMENTS[1].profile(),
    twist_spans=tuple(
        sorted((*PLACEMENTS[1].profile().twist_spans, (0.914, 1.428), (0.414, 0.928)))
    ),
    allow_overlap=True,
    depth_spacing=4,
    twist_degrees=-180,
    flatten_at_locks_only=True,
)

CURRENT_DETAILS = CanalDetailOptions(
    level_lock_phases=(0.067,),
    boat_scale=2.3,
    boat_outside=True,
    boat_phase=0.918,
    boat_from_below=True,
    head_pools=False,
)
CURRENT_OUTPUT = Path("output/canal_braid/twist_placements/04-outer-and-central")


def generate_outer_and_central(root, output, *, preview_width=2200):
    root, output = Path(root), Path(output)
    from .braid_design import ORIGINAL_DESIGN, build_design, write_design_settings

    scene = build_design(root, ORIGINAL_DESIGN)
    path, _ = export_fixed_itinerary(
        scene, output, preview_width=preview_width, ink=ORIGINAL_DESIGN.ink
    )
    write_current_settings(output)
    write_design_settings(ORIGINAL_DESIGN, output)
    return path


def write_current_settings(output):
    record = {
        "title": "Outer bends and double-length central turns",
        "twist_spans": OUTER_AND_CENTRAL_PROFILE.twist_spans,
        "twist_degrees": OUTER_AND_CENTRAL_PROFILE.twist_degrees,
        "profile": asdict(OUTER_AND_CENTRAL_PROFILE),
        "details": asdict(CURRENT_DETAILS),
    }
    (Path(output) / "placement.json").write_text(json.dumps(record, indent=2) + "\n")


def engineering_paths(source):
    source = Path(source)
    root = validate_plot(source)
    projection = json.loads(source.with_name("plot_statistics.json").read_text())["projection"]
    paths = []
    for group in root.iter():
        owner = group.attrib.get("data-structure")
        if not owner:
            continue
        for child in group:
            if "d" in child.attrib:
                points = [
                    (
                        (x - projection["offset_x"]) / projection["scale"],
                        (y - projection["offset_y"]) / projection["scale"],
                    )
                    for x, y in parse_polyline_path(child.attrib["d"])
                ]
                paths.append((owner, points))
    return paths


def make_placement_sheet(entries, destination, *, preview_width=3000):
    """Undo individual page fits and give all four drawings a shared fit."""
    drawings = [(title, engineering_paths(source)) for title, source in entries]
    points = [point for _, paths in drawings for _, line in paths for point in line]
    x0, y0 = min(p[0] for p in points), min(p[1] for p in points)
    x1, y1 = max(p[0] for p in points), max(p[1] for p in points)
    scale = min(132 / (x1 - x0), 82 / (y1 - y0))
    namespace = "http://www.w3.org/2000/svg"
    ET.register_namespace("", namespace)
    root = ET.Element(
        f"{{{namespace}}}svg",
        {
            "width": "297mm",
            "height": "210mm",
            "viewBox": "0 0 297 210",
            "fill": "none",
            "stroke": "#000000",
            "stroke-width": ".18",
            "stroke-linecap": "round",
            "stroke-linejoin": "round",
        },
    )

    def label(text, x, y, height):
        for line in stroke_text(text, x, y, height):
            ET.SubElement(root, f"{{{namespace}}}path", {"d": path_string(line)})

    label("STALINGRAD / TWIST PLACEMENTS", 8, 5, 4)
    for index, (title, paths) in enumerate(drawings):
        x, y = 8 + (index % 2) * 142, 21 + (index // 2) * 94
        label(title, x, y - 5, 2.8)
        ox = x + 66 - (x0 + x1) * scale / 2
        oy = y + 41 - (y0 + y1) * scale / 2
        group = ET.SubElement(
            root, f"{{{namespace}}}g", {"id": f"placement-{index}", "data-structure": title}
        )
        for _, line in paths:
            transformed = [(px * scale + ox, py * scale + oy) for px, py in line]
            length = sum(
                ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5
                for a, b in zip(transformed, transformed[1:])
            )
            if length >= 0.56:
                ET.SubElement(group, f"{{{namespace}}}path", {"d": path_string(transformed)})
    destination = Path(destination)
    ET.ElementTree(root).write(destination, encoding="utf-8", xml_declaration=True)
    validate_plot(destination)
    if preview_width is not None:
        render_preview(destination, preview_width)
    return destination


def generate_placements(root, output, *, sheet_only=False, preview_width=1800):
    root, output = Path(root), Path(output)
    output.mkdir(parents=True, exist_ok=True)
    current = root / "output/canal_braid/outer_weave/fixed_itinerary/canal_braid_a4.svg"
    entries = [("0 / CLASSIC - LONG OUTER REACHES", current)]
    records = []
    for placement in PLACEMENTS:
        destination = output / placement.key
        profile = placement.profile()
        if not sheet_only:
            scene = build_cached_itinerary(root, profile=profile)
            export_canal(scene, destination, preview_width=preview_width, detail_sheet=False)
        source = destination / "canal_braid_a4.svg"
        for name in ("canal_geometry_report", "canal_crossing_report", "canal_member_report"):
            if not json.loads((destination / (name + ".json")).read_text())["checks_passed"]:
                raise ValueError(f"Unvalidated placement: {placement.title}")
        record = {
            "key": placement.key,
            "title": placement.title,
            "description": placement.description,
            "twist_spans": profile.twist_spans,
        }
        (destination / "placement.json").write_text(json.dumps(record, indent=2) + "\n")
        records.append(record)
        entries.append((placement.title, source))
    (output / "placements.json").write_text(json.dumps(records, indent=2) + "\n")
    return make_placement_sheet(
        entries,
        output / "twist_placements_a4.svg",
        preview_width=3000 if preview_width is not None else None,
    )
