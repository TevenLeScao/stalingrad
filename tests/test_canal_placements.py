"""Variant comparisons must show the same geometry at the same scale."""

import json
import math
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from stalingrad.canal_placements import PLACEMENTS, engineering_paths, make_placement_sheet
from stalingrad.svg import parse_polyline_path


class PlacementSheetTests(unittest.TestCase):
    def test_all_placements_preserve_long_half_turns_and_symmetric_spacing(self):
        for placement in PLACEMENTS:
            profile = placement.profile()
            self.assertEqual(profile.twist_degrees, 180)
            first, second = profile.twist_spans
            self.assertAlmostEqual(first[1] - first[0], 0.257)
            self.assertAlmostEqual(second[0] - first[0], 0.5)
            self.assertAlmostEqual(second[1] - first[1], 0.5)

    def test_comparison_undoes_individual_page_fits_and_uses_one_scale(self):
        with tempfile.TemporaryDirectory() as folder:
            paths = []
            for name, scale, ox, oy in (("a", 1, 30, 30), ("b", 2, 10, 20)):
                root = Path(folder) / name
                root.mkdir()
                source = root / "canal_braid_a4.svg"
                source.write_text(
                    f'<svg xmlns="http://www.w3.org/2000/svg" width="297mm" '
                    f'height="210mm" fill="none" stroke="#000000" stroke-width=".3">'
                    f'<g data-structure="line"><path d="M {ox},{oy} L {20 * scale + ox},{10 * scale + oy}"/>'
                    "</g></svg>"
                )
                (root / "plot_statistics.json").write_text(
                    json.dumps({"projection": {"scale": scale, "offset_x": ox, "offset_y": oy}})
                )
                paths.append(source)
            self.assertEqual(engineering_paths(paths[0]), engineering_paths(paths[1]))
            output = Path(folder) / "comparison.svg"
            make_placement_sheet([("A", paths[0]), ("B", paths[1])], output, preview_width=None)
            groups = [
                node for node in ET.parse(output).getroot() if "data-structure" in node.attrib
            ]
            a, b = [parse_polyline_path(group[0].attrib["d"]) for group in groups]
            self.assertAlmostEqual(math.dist(*a), math.dist(*b))
            for first, second in zip(a, b):
                self.assertAlmostEqual(second[0] - first[0], 142)
                self.assertAlmostEqual(second[1] - first[1], 0)


if __name__ == "__main__":
    unittest.main()
