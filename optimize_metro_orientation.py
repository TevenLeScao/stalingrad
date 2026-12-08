#!/usr/bin/env python3
"""Compare smooth roll fields and save the best geometrically valid orientation."""

import argparse
import json
import math
from pathlib import Path

from stalingrad import Camera, Mesh, Vec3, View
from stalingrad.metro_scene import MetroOptions, assemble_meshes
from stalingrad.orbit_checks import audit_system
from stalingrad.orbit_metro import ROLL_PROFILE, SparseMetroRenderer, load_orbits
from stalingrad.preview import render_preview
from stalingrad.roll_optimization import RollSearch


def metrics_json(m):
    return {
        key: (value.tolist() if hasattr(value, "tolist") else value) for key, value in m.items()
    }


def models(railways):
    tracks, trains = assemble_meshes(
        railways, MetroOptions(optimize_pillars=False, refine_center=False)
    )
    return tracks + trains, trains


def train_metrics(trains):
    result = []
    for m in trains:
        angles = [
            math.degrees(math.acos(max(-1, min(1, a.normal.dot(b.normal)))))
            for a, b in zip(m.car_poses, m.car_poses[1:])
        ]
        result.append({"normal_change_degrees": angles, "coach_length": m.car_poses[0].length})
        result[-1]["heading_change_degrees"] = [
            math.degrees(math.acos(max(-1, min(1, a.tangent.dot(b.tangent)))))
            for a, b in zip(m.car_poses, m.car_poses[1:])
        ]
    return result


def summary_metrics(report):
    before, after = report["baseline"], report["optimized"]
    bank = lambda name: max(
        angle for train in report[name] for angle in train["normal_change_degrees"]
    )
    heading = lambda name: max(
        angle for train in report[name] for angle in train["heading_change_degrees"]
    )
    return {
        "peak_car_tilt_change_degrees": {
            "before": bank("baseline_train_geometry"),
            "after": bank("optimized_train_geometry"),
        },
        "peak_car_heading_change_degrees": {
            "before": heading("baseline_train_geometry"),
            "after": heading("optimized_train_geometry"),
        },
        "compressed_truss_view_percent": {
            "before": before["edge_on_fraction"] * 100,
            "after": after["edge_on_fraction"] * 100,
        },
        "diagonal_truss_view_percent": {
            "before": before["diagonal_fraction"] * 100,
            "after": after["diagonal_fraction"] * 100,
        },
        "estimated_ink_variation_reduction_percent": 100
        * (1 - after["ink_variation"] / before["ink_variation"]),
        "estimated_peak_ink_concentration_reduction_percent": 100
        * (1 - after["ink_concentration"] / before["ink_concentration"]),
    }


def render_case(railways, meshes, name):
    path = Path("output/three_body/orientation_search") / name / "drawing.svg"
    ground = Mesh("fixed framing")
    points = [r.center(i / 512) for r in railways for i in range(512)]
    x0, x1 = min(p.x for p in points) - 9.5, max(p.x for p in points) + 9.5
    z0, z1 = min(p.z for p in points) - 9.5, max(p.z for p in points) + 9.5
    ground.line((Vec3(x0, 0, z0), Vec3(x1, 0, z1)), color=None)
    renderer = SparseMetroRenderer(ground, meshes, pen_width=0.3)
    renderer.single(path, View("ORIENTATION / " + name.upper(), Camera(90, 0, Vec3(0, 0, 0))))
    render_preview(path, 1800)
    return renderer.stats["view-01"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ink-priority", type=float, default=1.0)
    args = parser.parse_args()
    railways, _ = load_orbits(optimized=False)
    search = RollSearch(railways, ink_priority=args.ink_priority)
    baseline_models, baseline_trains = models(railways)
    baseline_train_metrics = train_metrics(baseline_trains)
    support_parameters = []
    for r, m, track in zip(railways, baseline_train_metrics, baseline_models[:3]):
        r.orientation_coach_length = m["coach_length"]
        stations = list(dict.fromkeys(s for s, _ in track.pillar_records))
        values = [r.parameter(s) for s in stations]
        r.orientation_support_parameters = tuple(values)
        support_parameters.append(values)
    baseline_stats = render_case(railways, baseline_models, "baseline")
    print("Baseline orientation measured.", flush=True)
    solutions = search.search()
    selected = None
    for rank, (score, parameters) in enumerate(solutions[:5], 1):
        controls = search.controls(parameters)
        for r, c in zip(railways, controls):
            r.set_roll_controls(c)
        try:
            candidate_models, candidate_trains = models(railways)
            audit = audit_system(railways, candidate_models)
            actual = train_metrics(candidate_trains)
            if any(
                abs(a["coach_length"] - b["coach_length"]) > 1e-7
                for a, b in zip(actual, baseline_train_metrics)
            ):
                print(f"Candidate {rank}: rejected changed coach dimensions.", flush=True)
                continue
            selected = (score, parameters, controls, candidate_models, actual, audit)
            print(f"Candidate {rank}: geometry audit passed.", flush=True)
            break
        except ValueError as error:
            print(f"Candidate {rank}: {error}", flush=True)
    if selected is None:
        raise RuntimeError("No searched orientation improved the drawing with a valid train layout")
    score, parameters, controls, candidate_models, actual, audit = selected
    chosen_stats = render_case(railways, candidate_models, "optimized")
    report = {
        "search": "six deterministic coordinate-descent starts; five periodic roll controls per track",
        "evaluations": search.evaluations,
        "objective_weights": {
            "compression": 0.40,
            "concentration": 0.25 * args.ink_priority,
            "variation": 0.20 * args.ink_priority,
            "diagonal_views": 0.15,
            "train_normal_rotation": 0.45,
            "roll_smoothness": 0.045,
        },
        "ink_priority": args.ink_priority,
        "baseline": metrics_json(search.baseline),
        "optimized": metrics_json(search.measure(parameters)),
        "baseline_train_geometry": baseline_train_metrics,
        "optimized_train_geometry": actual,
        "baseline_plot": baseline_stats,
        "optimized_plot": chosen_stats,
        "validated_geometry": audit,
        "controls": controls,
        "support_parameters": support_parameters,
        "support_bay": 7.5,
        "anchor_roll_degrees": (parameters[:, 0] * 180 / math.pi).tolist(),
        "scope": "Roll optimization changes banking and projected truss weight; centerline positions and curvature are fixed.",
    }
    output = Path("output/three_body/orientation_search/report.json")
    report["summary"] = summary_metrics(report)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n")
    ROLL_PROFILE.write_text(
        json.dumps(
            {
                "controls": controls,
                "coach_lengths": [m["coach_length"] for m in baseline_train_metrics],
                "support_parameters": support_parameters,
                "support_bay": 7.5,
                "objective": "balanced truss weight and smooth train banking",
                "report": str(output),
            },
            indent=2,
        )
        + "\n"
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
