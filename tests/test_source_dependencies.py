"""Relative package imports participate in source and cache dependency graphs."""

import tempfile
import unittest
from pathlib import Path

from stalingrad.iteration_cache import module_dependencies, source_fingerprint


class SourceDependencyTests(unittest.TestCase):
    def test_from_package_imports_and_cycles_are_included(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "model.py").write_text("from .geometry import Point\nfrom . import palette\n")
            (root / "geometry.py").write_text("from . import model\nclass Point: pass\n")
            (root / "palette.py").write_text("STONE = 1\n")
            (root / "unrelated.py").write_text("VALUE = 1\n")
            modules = module_dependencies(root, ("model",))
            self.assertEqual(set(modules), {"model", "geometry", "palette"})
            key = source_fingerprint(root, modules)
            (root / "unrelated.py").write_text("VALUE = 2\n")
            self.assertEqual(key, source_fingerprint(root, modules))
            (root / "palette.py").write_text("STONE = 2\n")
            self.assertNotEqual(key, source_fingerprint(root, modules))
