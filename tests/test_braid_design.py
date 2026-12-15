"""The original is stable; independent rule edits stay explicit and invalidate caches."""

import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from test_canal import Circle

from stalingrad.braid_design import (
    ORIGINAL_DESIGN,
    build_design,
    symmetry_study,
    write_design_settings,
)
from stalingrad.canal_iteration import depth_key
from stalingrad.canal_itinerary import InvalidCachedDepth, prepare_fixed_itinerary
from stalingrad.canal_rules import ORIGINAL_CROSSINGS
from stalingrad.render_rules import ORIGINAL_INK


class BraidDesignTests(unittest.TestCase):
    def test_original_never_applies_experimental_transformations_or_cleanup(self):
        self.assertFalse(ORIGINAL_DESIGN.changes_metro)
        self.assertFalse(ORIGINAL_DESIGN.cleanup.enabled)
        self.assertEqual(ORIGINAL_DESIGN.metro_crossings.symmetry, "original")
        self.assertIsNone(ORIGINAL_DESIGN.ink.detail_minimum_fragment)
        result = object()
        with patch("stalingrad.braid_design.build_cached_itinerary", return_value=result) as build:
            self.assertIs(build_design(Path("."), ORIGINAL_DESIGN), result)
        self.assertEqual(build.call_args.kwargs["rules"], ORIGINAL_CROSSINGS)
        self.assertEqual(build.call_args.kwargs["profile"], ORIGINAL_DESIGN.profile)

    def test_ink_edits_reuse_geometry_and_do_not_enable_cleanup(self):
        changed = replace(ORIGINAL_DESIGN, ink=replace(ORIGINAL_INK, simplify=0.01))
        with patch(
            "stalingrad.braid_design.build_cached_itinerary", return_value="same geometry"
        ) as build:
            self.assertEqual(build_design(Path("."), changed), "same geometry")
        self.assertNotIn("ink", build.call_args.kwargs)
        self.assertFalse(changed.cleanup.enabled)
        self.assertEqual(ORIGINAL_DESIGN.ink.simplify, 0.025)

    def test_modes_windows_and_clearances_each_invalidate_the_depth_cache(self):
        root = Path(__file__).resolve().parents[1]
        design = ORIGINAL_DESIGN
        original = depth_key(root, "metro", design.profile, design.details, design.crossings)
        rules = design.crossings
        window = replace(
            rules,
            stops=tuple(
                replace(s, start=s.start + 0.001) if s.number == 2 else s for s in rules.stops
            ),
        )
        for changed in (rules.with_modes({2: "under"}), window, replace(rules, member_margin=0.5)):
            self.assertNotEqual(
                original, depth_key(root, "metro", design.profile, design.details, changed)
            )
        self.assertEqual(ORIGINAL_CROSSINGS.stops[1].mode, "over")

    def test_cached_depth_rejects_same_phases_with_changed_windows_or_clearance(self):
        source = Circle()
        reference = SimpleNamespace(railways=[None, None, source])
        original = ORIGINAL_CROSSINGS
        payload = dict(
            values=np.zeros(4096),
            length=source.length,
            report=dict(
                samples=4096,
                itinerary=[dict(stop=s.number, phase=s.phase, mode=s.mode) for s in original.stops],
                crossing_rules=original.signature(),
            ),
        )
        window = replace(
            original,
            stops=tuple(
                replace(s, end=s.end + 0.001) if s.number == 2 else s for s in original.stops
            ),
        )
        for rules in (window, replace(original, member_margin=0.5)):
            with self.assertRaises(InvalidCachedDepth):
                prepare_fixed_itinerary(reference, rules=rules, depth_data=payload)

    def test_rule_errors_fail_before_building_geometry(self):
        with self.assertRaisesRegex(ValueError, "Unknown crossing numbers"):
            ORIGINAL_CROSSINGS.with_modes({99: "under"})
        with self.assertRaisesRegex(ValueError, "Unknown crossing mode"):
            ORIGINAL_CROSSINGS.with_modes({2: "maybe"})
        with self.assertRaisesRegex(ValueError, "anchors"):
            replace(ORIGINAL_CROSSINGS, anchors=())
        with self.assertRaises(ValueError):
            replace(ORIGINAL_INK, detail_minimum_fragment=-1)

    def test_experimental_presets_are_opt_in_and_do_not_mutate_original(self):
        study = symmetry_study("point", 2, clean=True)
        self.assertTrue(study.changes_metro)
        self.assertTrue(study.cleanup.enabled)
        self.assertEqual(study.metro_crossings.central_order, "underside_over")
        self.assertEqual(study.crossings.stops[2].mode, "free")
        self.assertEqual(ORIGINAL_CROSSINGS.stops[2].mode, "middle")
        self.assertFalse(ORIGINAL_DESIGN.cleanup.enabled)

    def test_saved_design_contains_actual_rules_and_render_settings(self):
        import json

        changed = replace(ORIGINAL_DESIGN, crossings=ORIGINAL_CROSSINGS.with_modes({2: "under"}))
        with tempfile.TemporaryDirectory() as directory:
            write_design_settings(changed, directory)
            saved = json.loads((Path(directory) / "design.json").read_text())
        self.assertEqual(saved["crossings"]["stops"][1]["mode"], "under")
        self.assertFalse(saved["cleanup"]["enabled"])
        self.assertIsNone(saved["ink"]["detail_minimum_fragment"])
