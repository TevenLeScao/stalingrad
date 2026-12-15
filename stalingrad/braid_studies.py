"""Opt-in metro transformations, separate from the original composition build."""

import numpy as np

from .braid_cleanup import clean_crossings
from .braid_crossings import (
    apply_central_ab_rule,
    assignments,
    paired_crossings,
    symmetric_self_orders,
)
from .braid_geometry import (
    flattened_reference,
    mesh_parameters,
    resolve_passage_layers,
    solve_lifts,
)
from .bridge_layers import audit_whole_bridge_layers
from .canal_iteration import build_cached_itinerary
from .canal_itinerary import assemble_fixed_itinerary, prepare_fixed_itinerary
from .canal_rules import ORIGINAL_CROSSINGS
from .knot_junction import audit_junction_orders, junction_depths, validate_junction_coverage
from .metro_occlusion import audit_central_a_shell
from .projection import Projection


def build_modified_design(root, design):
    """Apply only the transformations explicitly selected by a design."""
    rules = design.metro_crossings
    baseline = build_cached_itinerary(
        root,
        profile=design.profile,
        details=design.details,
        options=design.metro,
        rules=ORIGINAL_CROSSINGS,
    )
    reference = (
        flattened_reference(baseline)
        if rules.match_b_bank
        else flattened_reference(baseline, bank_degrees=rules.b_bank_degrees)
        if rules.b_bank_degrees
        else baseline.reference
    )
    crossings, pairs = paired_crossings(reference)
    if rules.symmetry == "original":
        signs = [
            1 if reference.railways[0].center(c.ua).y > reference.railways[1].center(c.ub).y else -1
            for c in crossings
        ]
        score = (0, 0)
    else:
        _, _, candidates = assignments(reference, rules.symmetry)
        score, signs = candidates[rules.variant - 1]
    signs, central_changes = apply_central_ab_rule(reference, crossings, signs, rules)
    initial = [
        1 if reference.railways[0].center(c.ua).y > reference.railways[1].center(c.ub).y else -1
        for c in crossings
    ]
    ordered = sorted(range(len(crossings)), key=lambda i: crossings[i].ua)
    score = (
        sum(a != b for a, b in zip(signs, initial)),
        sum(signs[a] == signs[b] for a, b in zip(ordered, ordered[1:] + ordered[:1])),
    )
    if design.junction is not None:
        coverage = validate_junction_coverage(reference, design.junction)
        reference.junction_spec = design.junction
        for i, crossing in enumerate(crossings):
            target = design.junction.crossing_sign(crossing)
            if target is not None:
                signs[i] = target
        score = (
            sum(a != b for a, b in zip(signs, initial)),
            sum(signs[a] == signs[b] for a, b in zip(ordered, ordered[1:] + ordered[:1])),
        )
    parameters = mesh_parameters(reference)
    if design.junction is not None:
        shifts = junction_depths(reference, design.junction)
    elif design.changes_metro:
        shifts = solve_lifts(
            reference,
            signs,
            clearance=rules.clearance,
            rule=None if rules.symmetry == "original" else rules.symmetry,
            central_order=rules.central_order,
            blend_length=rules.lift_blend_length,
            protected_train_radius=rules.protected_train_radius,
        )
    else:
        shifts = [np.zeros(2048), np.zeros(2048)]
    changed, occlusion = resolve_passage_layers(
        reference,
        shifts,
        parameters,
        clearance=rules.central_structure_clearance,
        blend_length=rules.lift_blend_length,
        protected_train_radius=rules.protected_train_radius,
        whole_bridge=design.ink.crossing_occlusion == "whole_bridge",
        camera=reference.view.camera,
        gap=design.ink.crossing_gap,
        central_radius=design.ink.crossing_radius,
    )
    plan = prepare_fixed_itinerary(
        changed, profile=design.profile, details=design.details, rules=design.crossings
    )
    scene = assemble_fixed_itinerary(changed, plan, details=design.details)
    if design.junction is not None:
        junction_report = audit_junction_orders(changed, design.junction)
        if not junction_report["checks_passed"]:
            raise ValueError(f"Junction strand order is inconsistent: {junction_report}")
        junction_report["coverage"] = coverage
        scene.reports["junction_report"] = junction_report
    rows = []
    for i, (c, expected) in enumerate(zip(crossings, signs)):
        a, b = changed.railways[0].center(c.ua), changed.railways[1].center(c.ub)
        delta = a.y - b.y
        if expected * delta <= 0 or (
            design.changes_metro and expected * delta < rules.clearance - 0.1
        ):
            raise ValueError("A/B crossing order or clearance failed")
        rows.append(
            dict(
                index=i,
                a_parameter=c.ua,
                b_parameter=c.ub,
                position=(a.x, a.z),
                a_over_b=expected == 1,
                clearance=abs(delta),
            )
        )
    if rules.symmetry != "original":
        for i, j in pairs:
            if (signs[i] != signs[j]) != (rules.symmetry == "point"):
                raise ValueError("Paired crossing rule failed")
        self_signs, self_pairs = symmetric_self_orders(
            reference, rules.symmetry, central_order=rules.central_order
        )
        for c, expected in self_signs.items():
            delta = changed.railways[c.a].center(c.ua).y - changed.railways[c.b].center(c.ub).y
            if expected * delta < rules.clearance - 0.1:
                raise ValueError("Self-crossing order or clearance failed")
    else:
        self_pairs = []
    scene.reports["braid_symmetry_report"] = dict(
        key=f"{rules.symmetry}-{rules.variant:02d}",
        rule=rules.symmetry,
        self_crossing_pairs=self_pairs,
        crossing_pairs=pairs,
        crossings=rows,
        a_over=signs.count(1),
        a_under=signs.count(-1),
        changes_from_original=score[0],
        consecutive_same_orders=score[1],
        central_order=rules.central_order,
        central_ab_order=rules.central_ab_order,
        central_radius=rules.central_radius,
        central_ab_changes=central_changes,
        b_bank_degrees=rules.b_bank_degrees,
    )
    verification = audit_central_a_shell(changed, clearance=rules.central_structure_clearance)
    if not verification["checks_passed"]:
        raise ValueError(f"Central shell changed during assembly: {verification}")
    if not occlusion["checks_passed"]:
        raise ValueError(f"Central A structure violates its full-deck occlusion: {occlusion}")
    scene.reports["metro_occlusion_report"] = occlusion
    scene.reports["reference_metro_audit"] = {
        "checks_passed": True,
        "scope": "Verified A/B orders and central full-deck/rear-A separation",
        "crossings_checked": len(crossings),
        "central_shell": occlusion,
    }
    changed.reports["invariant_report"] = scene.reports["reference_metro_audit"]
    if design.ink.crossing_occlusion == "whole_bridge":
        projection = Projection.fit(
            [p for m in scene.meshes for p in m.primitives],
            scene.view.camera,
            scene.page.drawing_rect,
        )
        gap = design.ink.effective_crossing_gap(scene.options.pen_width, projection.scale)
        visibility = audit_whole_bridge_layers(
            changed,
            scene.view.camera,
            gap=gap,
            central_radius=design.ink.crossing_radius,
        )
        if not visibility["checks_passed"]:
            raise ValueError(f"Whole bridge assembly order is inconsistent: {visibility}")
        scene.reports["whole_bridge_report"] = visibility
    if design.cleanup.enabled:
        clean_crossings(scene, detail_radius=design.cleanup.detail_radius, gap=design.cleanup.gap)
    return scene
