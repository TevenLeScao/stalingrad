"""The front-A default, command surface and repository dependency boundary."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from stalingrad.__main__ import main
from stalingrad.cache import module_dependencies
from stalingrad.settings import BASELINE

ROOT = Path(__file__).resolve().parents[1]


class BaselineTests(unittest.TestCase):
    def test_baseline_selects_exact_front_a_geometry_and_visibility(self):
        self.assertEqual(BASELINE.ink.crossing_occlusion, "whole_bridge")
        self.assertEqual(BASELINE.ink.crossing_outline, "assembly")
        self.assertTrue(BASELINE.ink.paired_arches)
        self.assertFalse(BASELINE.ink.crossing_pen_clearance)
        self.assertEqual(BASELINE.ink.crossing_gap, 0)
        self.assertEqual(len(BASELINE.junction.strands), 10)
        self.assertEqual({s.number for s in BASELINE.crossings.stops}, set(range(1, 16)))
        self.assertTrue(BASELINE.extra_supports)
        self.assertIn("A-wide-center", BASELINE.junction.top_to_bottom)
        self.assertIn("A-small-center", BASELINE.junction.top_to_bottom)

    def test_default_command_and_front_a_alias_use_the_same_builder(self):
        for command in ([], ["front_a"]):
            with self.subTest(command=command), tempfile.TemporaryDirectory() as folder:
                scene = object()
                with (
                    patch("stalingrad.__main__.build_scene", return_value=scene) as build,
                    patch(
                        "stalingrad.__main__.export_scene",
                        return_value=("front_a.svg", {"paths": 1}),
                    ) as export,
                    contextlib.redirect_stdout(io.StringIO()),
                ):
                    main(command + ["--output", folder, "--no-preview"])
                build.assert_called_once()
                self.assertIs(export.call_args.args[0], scene)
                self.assertEqual(export.call_args.args[1], Path(folder))
                self.assertIsNone(export.call_args.kwargs["preview_width"])

    def test_old_study_selectors_are_rejected(self):
        for selector in ("canal", "metro", "tracks"):
            with self.subTest(selector=selector), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as error:
                    main([selector])
                self.assertEqual(error.exception.code, 2)

    def test_every_implementation_module_belongs_to_the_baseline_path(self):
        directory = ROOT / "stalingrad"
        actual = {path.stem for path in directory.glob("*.py")}
        reachable = set(module_dependencies(directory, ("__main__", "__init__")))
        self.assertEqual(actual - reachable, set())


if __name__ == "__main__":
    unittest.main()
