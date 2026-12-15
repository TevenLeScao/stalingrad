# Stalingrad canal braid

The current drawing is [canal_braid_a4.svg](output/canal_braid/twist_placements/04-outer-and-central/canal_braid_a4.svg).
This is the original composition from before the symmetry and cleanup experiments.
It is A4 landscape, with black unfilled paths and a 0.3 mm pen. Its PNG previews
the exact SVG. Numbered, detail and twist sheets accompany the drawing.

## Generate and edit

```sh
uv run python sketch_canal_itinerary.py --quick
uv run python sketch_canal_itinerary.py
uv run python sketch_canal_itinerary.py --output output/my_variant
uv run python sketch_canal_itinerary.py --classic
uv run python benchmark_canal.py
uv run python -m unittest discover -s tests -q
```

`--quick` keeps the final geometry and audits, writes only the main drawing and
a smaller preview under `draft/`, and omits the derived sheets. A normal run
publishes the complete drawing and its reports. `--refresh` intentionally rebuilds
all geometry caches. Runtime `iteration_report.json` records timings and cache
hits and stays out of Git. See [PERFORMANCE.md](PERFORMANCE.md) for measurements.

`stalingrad/canal_placements.py` defines the accepted configuration:
`OUTER_AND_CENTRAL_PROFILE`, `CURRENT_DETAILS` and `CURRENT_OUTPUT`. The main CLI,
combined-placement generator and benchmark share these settings. `placement.json`
records the complete profile and details with the published drawing. The main
CLI composes these settings in `braid_design.ORIGINAL_DESIGN`; `design.json` also
records its explicit canal crossing, metro crossing and ink rules.

`canal_rules.ORIGINAL_CROSSINGS` contains the twelve crossing modes, phase windows,
middle-layer anchors and iron clearance. `render_rules.ORIGINAL_INK` retains the
original pen cleanup. Metro symmetry, banking changes and local crossing-ink
removal are opt-in settings; they do not affect the default composition. See
[DEVELOPING.md](DEVELOPING.md#original-braid-and-editable-rules) for editable examples.

## Composition

The canal follows the outer orbital centreline. The two metro ribbons and their
trains retain their geometry and crossing order. Two outer half-turns span 0.257
of the circuit; two central half-turns span 0.514 and are centred at fractions
0.171 and 0.671. All four contributions wind by -180 degrees. Overlapping regions
blend into continuous roll; total winding restores the closed material frame.

The carrier keeps its full material width away from the locks, with the existing
curvature limit on tight outer bends. The turns produce natural edge-on
foreshortening. Old corridor-end pinches are removed. Each lock's original frame
and width are protected for 12 units around its centre; recovery over the next
64 units avoids a brief reversal where bank recovery opposed the twist.

The locks remain at fractions 0.067 and 0.567. Each has a narrow chamber, raised
stone walls, two mitred gate pairs and an arched iron footbridge. Their short
facets follow the carrier depth. The approach adjustments preserve their geometry.
Lock walls and arches rise in camera depth, with their longitudinal lean following
the curved centreline. This keeps both wall tops equally inset from the water
edges instead of shifting them towards one quay with the banked surface normal.
`CURRENT_DETAILS.level_lock_phases` levels only the upper lock's gate and wall
elevations and mirrors its footbridge diagonals. The approved lower lock retains
its existing geometry and appearance.

The boat is moored behind the upper-left rim at fraction 0.918, with its bow
pointing right. Scale 2.3 and an oblique frame expose the cabin windows, chimney
and part of the hull underside. Actual canal surfaces hide its lower hull. Only
one boat and two mooring ropes are built; this pose omits the mast and wake marks.
Bathing pontoons retain swimmers, ladders and life rings.

Water texture and quays have mirrored faces. The current drawing omits the
optional paired-basin annex, fountain and retired standalone gates. Basin components
remain available for the earlier studies and future composition work.

Crossings are numbered clockwise from the upper-left loop: 1 over, 2 over,
3–5 between branches, 6 under, 7 under, 8 over, 9–11 between branches, and 12 over.
Crossing 12 passes over both metro branches, reversing crossing 6's order.
Positions use arc-length fractions rather than the original orbit parameter.
The numbered drawing is `clockwise_itinerary_check.svg`; `crossing_pairs_a4.svg`
enlarges 2/8 on the first row and 4/10 on the second row, with equal magnification
within each pair. Normal renders regenerate both SVGs and their PNG previews.
Support crossbars retain their bearing geometry and draw their pen outlines only
on the underside, avoiding stray full-width lines across the running rails.

The [symmetry review](output/canal_braid/twist_placements/04-outer-and-central/symmetry_review.md)
records the remaining inconsistencies: 2 and 8 are both over; the central pair
4 and 10 repeats four canal/metro orders; six opposite metro crossing pairs also
repeat their order. The preserved metro geometry prevents a canal-only change
from reversing both branches of the central middle-layer pair. The digitized
centreline's residual central-symmetry error is about 0.10 mm on the A4 sheet.

## Implementation and caches

[DEVELOPING.md](DEVELOPING.md) maps the modules. `canal_profile.py` controls width,
banking and winding; `canal_depth.py` solves the periodic crossing itinerary;
`canal_layout.py` separates landmark layout from the exterior boat pose;
`canal_details.py` constructs water features. `canal_scene.py` decorates an
immutable ribbon, and `canal_itinerary.py` prepares, assembles and audits a plan.
`canal_export.py`, `canal_detail_sheet.py` and `canal_itinerary_check.py` publish
validated SVGs and derived sheets.

Outside-boat pose and size changes reuse the metro, solved depth and base ribbon.
All detail parameters and boat pose source still invalidate the decorated scene.
In-water boat clearance, lock positions, carrier geometry and relevant source
changes invalidate the depth stage. Cached geometry is copied before decoration;
malformed caches are misses, and failed writes leave no partial entry.

## Verification and retained studies

Tests cover closure, lock widths, actual winding, monotonic twist entries,
mirrored faces, immutable ribbon reuse, cache dependencies and corrupt data.
Geometry audits check actual opaque surfaces and sparse iron members; export
independently checks expected visible banks against the resulting paths.
Adversarial crossings fail even when their centrelines appear correctly ordered.

The SVG accepts only groups and black unfilled paths: no masks, opacity, raster
images or font objects. Internal surfaces serve visibility only. Files in
`references/canal_braid/` and `references/three_body/` are reference data.

`--classic` preserves the earlier two-turn drawing in
`output/canal_braid/outer_weave/fixed_itinerary/`. `sketch_canal_placements.py`
generates three alternatives and a shared-scale A4 comparison; `--sheet-only`
reuses their existing exports. Its `--outer-plus-central` option renders the same
current composition as the main CLI.
