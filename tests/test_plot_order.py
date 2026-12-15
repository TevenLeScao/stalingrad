"""The plotter copy may change stroke order, never the drawing."""

import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from shapely.geometry import LineString, MultiLineString

from stalingrad.plot_order import write_plot_order
from stalingrad.svg import parse_polyline_path


def drawing(paths):
    body = "".join(
        '<path d="M ' + " L ".join(f"{x},{y}" for x, y in path) + '"/>' for path in paths
    )
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="80mm" '
        'viewBox="0 0 100 80" fill="none" stroke="#000000" stroke-width="0.3">'
        f'<g data-structure="test">{body}</g></svg>'
    )


def svg_lines(path):
    root = ET.parse(path).getroot()
    return MultiLineString(
        [
            LineString(parse_polyline_path(node.attrib["d"]))
            for node in root.iter("{http://www.w3.org/2000/svg}path")
        ]
    )


class PlotOrderTests(unittest.TestCase):
    def test_joined_and_reordered_copy_keeps_exact_lines_and_reduces_travel(self):
        paths = [
            [(10, 10), (20, 10)],
            [(80, 60), (90, 60)],
            [(20, 10), (30, 10)],
            [(90, 60), (90, 70)],
            [(31, 10), (40, 10)],
        ]
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "drawing.svg"
            source.write_text(drawing(paths))
            report = write_plot_order(source)
            plot = Path(folder) / report["file"]
            self.assertTrue(svg_lines(source).equals(svg_lines(plot)))
            self.assertEqual(report["plot_paths"], 3)
            self.assertLess(report["plot_pen_up_mm"], report["source_pen_up_mm"])
            self.assertEqual(ET.parse(plot).getroot().attrib["stroke-width"], "0.3")

    def test_test_patch_keeps_scale_and_clips_lines_to_the_window(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "drawing.svg"
            source.write_text(drawing([[(0, 20), (40, 20)]]))
            report = write_plot_order(source, Path(folder) / "patch.svg", crop=(10, 10, 20, 15))
            root = ET.parse(Path(folder) / report["file"]).getroot()
            self.assertEqual((root.attrib["width"], root.attrib["height"]), ("30mm", "25mm"))
            self.assertEqual(
                parse_polyline_path(root.find(".//{*}path").attrib["d"]), [(5, 15), (25, 15)]
            )


if __name__ == "__main__":
    unittest.main()
