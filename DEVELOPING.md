# Working on Stalingrad

Run commands from the project root containing `pyproject.toml` and `stalingrad/`. Read [AGENTS.md](AGENTS.md) before editing. The trajectory/track API below is for new work; the approved decorated canal keeps its existing presets, depth solver, details and caches.

## Commands and output

```sh
uv run python -m stalingrad canal --quick
uv run python -m stalingrad canal
uv run python -m stalingrad metro --draft
uv run python -m stalingrad tracks --tracks metro canal ribbon --no-trains --draft
uv run python -m stalingrad tracks --trajectory examples/three_loops.json --tracks metro canal ribbon --no-trains
uv run python -m unittest discover -s tests -q
uv run ruff check .
uv run ruff format --check .
```

The legacy canal and metro scripts use the same implementations. `--output` selects a separate directory. The latest delivered `stalingrad.svg/png` is preserved separately; the canal baseline command does not copy over it. Front-A/support studies remain explicit commands, including `sketch_braid_front.py --no-margins --more-pillars`.

## Add a trajectory

`stalingrad/trajectories.py` defines `TrajectorySource`. A source has a name, metadata, weaving/refinement policies, a `build(width, optimized=...)` method returning paths and crossings, and `anchor_targets()` returning model positions at the shared snapshot. The accepted `Nc1Trajectory` retains its reference-pixel mapping and independent binary audit. New sources have their own anchors and do not inherit NC.1 banking, coach lengths or central refinement.

### Sampled JSON

Pass a JSON path directly to either `tracks --trajectory` or `metro --trajectory`. The format is:

```json
{
  "schema_version": 1,
  "name": "my-orbit",
  "period": 12.0,
  "phase": 0.25,
  "source_url": "",
  "normal_sides": [1, 1, -1],
  "requires_weaving": false,
  "curves": [[], [], []]
}
```

Fill each curve with at least eight `[x, z]` samples in model units. All three curves must have the same sample count, at uniform physical times over one period. Omit the repeated endpoint. `phase` is in `[0, 1)` and gives the shared time `phase * period`. A full valid example is [examples/three_loops.json](examples/three_loops.json).

The periodic curve interpolator closes the routes and the frame transport closes their architectural frames. The source preserves the supplied planar coordinates. Depth is solved separately for artistic crossings. Optional `depths` supplies three arrays with one depth per curve sample. Explicit depth is audited and must separate projected crossings by at least ten model units. `requires_weaving=true` additionally requires each closed lobe to pass both over and under other tracks; some trajectories cannot satisfy that constraint.

Choose samples dense enough for tight turns and keep the seam smooth. Coincident/shared curve segments need a separately designed carrier arrangement; they do not define discrete over/under crossings. Imported trajectories are checked for finite coordinates, stationing, frame continuity and clearance, rather than silently changing the original source.

### TBO3 data

The existing Hermite sampler can read other TBO3 three-body binaries:

```sh
uv run python -m tools.import_trajectory path/to/orbit.bin references/three_body/my_orbit.json --name my-orbit --samples 512 --scale 40 --phase 0.25
uv run python -m stalingrad tracks --trajectory references/three_body/my_orbit.json --tracks metro canal ribbon --no-trains
```

The importer evaluates all three bodies at the same physical times. The scale maps the orbit's coordinates to model units. For a solver or another file format, construct a `SampledTrajectory` from its three sampled curves, or implement `TrajectorySource` for a specialized carrier arrangement.

### Python sources and presets

```python
import numpy as np
from stalingrad.trajectories import SampledTrajectory, register_trajectory
from stalingrad.scene import build_track_scene


# positions has shape (sample_count, 3, 2), in model (x, z) coordinates.
def my_source():
    positions = np.load("references/three_body/my_positions.npy")
    return SampledTrajectory(
        "my-orbit",
        tuple(positions[:, body, :] for body in range(3)),
        phase=0.25,
        period=12.0,
    )


register_trajectory("my-orbit", my_source)
scene = build_track_scene("my-orbit", ("metro", "canal", "ribbon"))
```

Registrations are process-local and reject duplicate names. Put a permanent preset in `TRAJECTORIES`, or import your registration module before constructing a scene. CLI invocations load the built-in registry anew. Path interpolation and frame transport remain in `orbit_paths.py`; a new source does not require editing the renderer.

## Add or change a track type

`stalingrad/tracks.py` defines three builders:

- `MetroTrack`: bays, support count, arches and optional trains. It reuses the real metro deck, paired arches, supports and coach construction.
- `CanalTrack`: water, banks and quays, configured with `CanalStyle`. It reuses the curvature-limited canal path and ribbon. The approved locks and boat are assembled separately by the decorated-canal pipeline.
- `PlainRibbonTrack`: a small reference implementation with two continuous edges and triangulated surfaces for physical occlusion.

A style implements `build(path, number) -> list[Mesh]`. `RibbonPath` supplies `length`, `width`, `frame(station)`, `point(station, offset, z)` and `width_at(station)`. A `RibbonFrame` supplies origin, tangent, across and normal. Use these material axes for geometry. Station zero and `length` join at the seam. Metro builders also use the orbital path's snapshot, body index and plan/spatial station conversions.

For example, a minimal centerline style can be added without touching trajectory or export code:

```python
from dataclasses import dataclass
from stalingrad.geometry import Mesh
from stalingrad.tracks import register_track_type
from stalingrad.scene import build_track_scene


@dataclass(frozen=True)
class CenterlineTrack:
    samples: int = 256

    def build(self, path, number):
        mesh = Mesh(f"{number:02d} / CENTERLINE")
        mesh.line(
            tuple(
                path.frame(path.length * i / self.samples).origin for i in range(self.samples + 1)
            )
        )
        return [mesh]


register_track_type("centerline", CenterlineTrack)
scene = build_track_scene("nc1", ("centerline", "canal", "metro"))
```

The scene assigns each returned mesh its carrier index and runs geometry audits. Give parts stable owner names for SVG groups. Solid faces are internal visibility geometry; the plotting exporter emits only strokes. `export_scene(scene, output, name="my_tracks")` writes a checked SVG, optional preview, trajectory/settings report and drawing statistics. If export fails, the previous drawing remains available.

Use typed options from Python for individual styles:

```python
from stalingrad.canal_geometry import CanalStyle
from stalingrad.scene import build_track_scene
from stalingrad.tracks import MetroTrack, CanalTrack, PlainRibbonTrack

scene = build_track_scene(
    "nc1",
    (
        MetroTrack(bay=9, supports=3, trains=False),
        CanalTrack(CanalStyle(water_width=8, quay_width=2)),
        PlainRibbonTrack(step=0.8),
    ),
)
```

The new `tracks` command starts from the source's frames and uniform metro supports. The standalone `metro` command keeps the pillar search and the approved NC.1 central refinement. The decorated `canal` command keeps its artist-approved crossing/layout presets. These entry points share geometry and rendering while preserving each composition's settings.

## Original braid and editable rules

`braid_design.ORIGINAL_DESIGN` is the default composition. It preserves the drawing
from before the symmetry experiments: original metro geometry and depth order,
original banking, complete lattice detail, and the accepted canal and decorations.
`sketch_canal_itinerary.py` renders this design. Every run writes `design.json` with
the actual shape, decoration, crossing and ink settings.

| Change | Source |
| --- | --- |
| Compose or copy a complete design | `stalingrad/braid_design.py` / `BraidDesign` |
| Canal shape, twist spans and decoration poses | `stalingrad/canal_placements.py` |
| Canal crossing modes, phase windows, middle anchors and iron clearance | `stalingrad/canal_rules.py` / `CanalCrossingRules` |
| Metro crossing symmetry, selected variant, central order and train protection | `stalingrad/braid_crossings.py` / `MetroCrossingRules` |
| Optional banking and depth transformations | `stalingrad/braid_geometry.py` |
| Pen fragments, simplification and rail continuity | `stalingrad/render_rules.py` / `InkRules` |
| Optional local crossing-ink removal | `stalingrad/braid_cleanup.py` / `CleanupRules` |

Crossing rules are data; pairing and order selection do not construct meshes.
Metro vertices retain exact `metro_stations`; depth lifts use those stations for
decks, arches, braces and supports. `metro_ribbon.py` builds the actual deck floor
and fascia as internal occlusion surfaces. `metro_occlusion.py` independently
checks the frontmost complete A shell against rear A arches and girders. If a
rear member protrudes, the depth stage moves its whole carrier smoothly before
solving the canal; it does not delete the member or add a page-space mask.
Modified-reference reports become successful only after those checks pass.

`InkRules.crossing_occlusion="whole_bridge"` selects passage-level opacity.
`bridge_layers.py` sweeps the complete deck/arch profile, closes its lattice
openings for occlusion, and trims only the identified lower passage. Upper
assembly details are retained. Its depth audit compares every lower component
against a conservative minimum depth of the full upper assembly. The current
central repair uses `crossing_radius=6`; `None` selects every metro crossing.
A small `crossing_gap` prevents lower stroke caps from touching the upper outline.
The physical policy remains the default for the original composition.

`center_a_over_b_study()` places broad A above B at the central junction while
retaining the smaller A passage below B and B’s six-degree banking adjustment.
Render it with `uv run python sketch_braid_center.py --above-b`.
`braid_studies.py` applies explicit experimental settings, constructs the changed
reference, solves the canal and audits the result. The original build bypasses
this path. Cleanup is disabled by default, and an audit report never changes
rendering settings. `braid_symmetry.py` is only a compatibility import surface.

### Consistent three-way junctions

Whole-bridge ink can use `InkRules.crossing_outline="assembly"`. This builds its
opaque silhouette from the actual slab faces and arch-side curtains in
`bridge_outline.py`, retaining concave arch valleys. `paired_arches=True` keeps
both two-sided arch rows and lets local deck depth hide the obstructed portions.
The former convex envelope remains the default for retained studies. For the
front-A variant, `sketch_braid_front.py --no-margins` selects the actual assembly
outline, both arch rows, and zero pen padding. The output review verifies each
lifted arch row separately, rather than accepting an aggregate path count.

`knot_junction.py` assigns names to separate occurrences of A and B on their
carrier intervals. `central_knot()` has one total layer order, and derives the
left and right three-way groups from it. A is below both local B strands.
The groups also name the physical connections between their two B occurrences.
Those connections interpolate between their endpoint depths and supply their own
whole-bridge profiles. They do not fall back to original depth inside the knot.
Coverage validation rejects omitted neighbouring crossings and self-crossings
collapsed into one occurrence. True crossings are layered; joined endpoints are
contacts, so they do not require impossible separation at the shared point.
`junction.with_order(...)` edits one order and updates both groups together;
contradictory local orders and overlapping carrier identities are rejected.

The same junction object supplies constant depth bands, the swept bridge
profiles, clipping priorities and named SVG groups. B/B crossings are included
even when they lie outside the earlier center-only radius. Depth approaches
blend back into the original reaches, preserving the actual coach footprints.
Unregistered canal ink follows physical depth against the upper profiles.
Pen-width-aware underpass clearance prevents lower stroke caps from merging
with upper outlines.

Each assembly keeps its original local depth for self-occlusion. Junction depth
bands control occlusion between assemblies, so changing their order cannot make
a bridge's own arches punch through its deck. `tools/braid_junction_review.py`
checks the exported painted ink, including the two loop connections, and writes
the central before/after sheet (`uv run --with pillow python tools/braid_junction_review.py`).

`junction_report.json` checks the declared order; `whole_bridge_report.json`
checks complete component clearance. `rendered_junction_check.json` checks
the emitted SVG paths separately for every named strand. The three-way study
is `output/braid_center/consistent-three-way/`.

`center_canal_inverse_study()` preserves that junction and changes the canal's
left-loop crossing: above B's connecting loop on the left, below B's return on
the right. Stop 13 selects the left overpass independently of stop 10's right
crossing. Render with `uv run python sketch_braid_center.py --canal-inverse-left
--output output/braid_center/canal-inverse-left`.

Make a new design without changing the original:

```python
from dataclasses import replace
from pathlib import Path
from stalingrad.braid_design import ORIGINAL_DESIGN, build_design, write_design_settings
from stalingrad.canal_export import export_canal

design = replace(
    ORIGINAL_DESIGN,
    crossings=ORIGINAL_DESIGN.crossings.with_modes({2: "under"}),
)
scene = build_design(Path.cwd(), design)
output = Path("output/my_variant")
export_canal(scene, output, ink=design.ink)
write_design_settings(design, output)
```

A requested crossing change must have a feasible depth corridor; the solver
rejects impossible rules instead of changing another rule silently. Changing a
crossing mode, window, anchor or clearance invalidates the depth, ribbon and scene
caches. Changing ink settings reuses geometry and invalidates only rendered output.
Cached plans validate the complete crossing configuration, including phase windows.

The rejected experimental drawings remain in `output/braid_symmetry/` and
`output/braid_symmetry_clean/` for comparison. Their opt-in CLI is
`sketch_braid_symmetry.py`; it is not the default rendering command.

## Module map

| Change | Module |
| --- | --- |
| Trajectory sources, JSON schema, registry, binary adapter | `trajectories.py` |
| Curve interpolation, coordinate mapping, depth lift and transported frames | `orbit_paths.py` |
| Local frame contract and component transforms | `ribbon_geometry.py` |
| Track styles and their registry | `tracks.py` |
| Mixed-style scene assembly | `scene.py` |
| Standalone metro options, search and assembly | `metro_scene.py` |
| Metro deck, underside, arches | `metro_ribbon.py` |
| Support geometry and reusable columns | `support_geometry.py`, `columns.py` |
| Pillar search | `pillar_placement.py` |
| Coach appearance and rigid fitting | `metro_train.py`, `train_geometry.py` |
| Canal carrier and structural banks | `canal_geometry.py`, `canal_profile.py` |
| Canal details and their poses | `canal_details.py`, `canal_layout.py`, `canal_scene.py` |
| Source, metro and mixed-style audits | `orbit_checks.py` |
| Physical hidden lines, visible strokes and page fitting | `plotter.py`, `metro_rendering.py`, `projection.py` |
| SVG validation and export | `metro_export.py`, `canal_export.py` |

`orbit_metro.py` and `braid_symmetry.py` remain compatibility import surfaces for retained track work. New code should import the specific module it needs.

## Caches and verification

The decorated canal caches metro geometry, solved depth, undecorated ribbon, decorated scene and checked output separately. Routine source and parameter changes invalidate the affected stages. Preserve these boundaries and use `--refresh` only for intentional full rebuilds. `benchmark_canal.py` measures the current composition; [PERFORMANCE.md](PERFORMANCE.md) documents the boundaries.

Standalone metro pillar keys include source code, actual guides/depths, coordinate mapping, options, camera and page. Custom mixed-style studies currently build directly; they never reuse a different trajectory's NC.1 scene cache.

Keep tests for contracts: shared phase, model coordinates, frame closure, crossing clearance, rigid coach fitting, visible surfaces, cache invalidation and plotting SVG. New styles need a meaningful independent test or an inspected render; avoid asserting exact artistic path counts. `tests/test_extensions.py` covers custom sources, mixed styles, registration and export. The older scene/building/tree tests were removed with their implementations.

After a structural change, render a separate preview and compare to the approved baseline. The 2026-12-15 refactor preserves the baseline canal SVG, PNG and optimized plotting SVG byte for byte. Current delivered artwork and existing track studies remain in place.
