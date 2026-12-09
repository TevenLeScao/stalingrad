# Iterating on Stalingrad

The current composition is the canal braid in
`output/canal_braid/twist_placements/04-outer-and-central/`. Its profile and
decorations live together in `stalingrad/canal_placements.py`. The standalone
metro, Rotonde, city and Möbius studies remain available through their scripts.

## Daily commands

```sh
uv run python sketch_canal_itinerary.py --quick
uv run python sketch_canal_itinerary.py
uv run python sketch_three_body_metro.py
uv run python sketch_three_body_metro.py --draft
uv run python sketch_rotondes.py
uv run python -m unittest discover -s tests -q
uv run ruff check .
uv run ruff format --check .
```

The canal's `--quick` run keeps the final geometry and audits, omits derived
sheets and writes a smaller PNG into the current drawing's `draft/` directory.
The standalone metro's `--draft` uses coarser visibility surfaces in
`output/three_body/draft/`. `--output` chooses a separate directory for a variant.

Pillar layouts are cached in `.cache/placements/`. Geometry, options, camera,
page dimensions, source code and the dependency lock contribute to the key.
`--no-layout-cache` forces a new search. `render_report.json` records whether
the layout was reused and the time spent in each stage.

## Where to change things

| Change | Source |
| --- | --- |
| Current canal profile, boat settings and accepted output | `stalingrad/canal_placements.py` |
| Canal width, twist winding and gradual lock approaches | `stalingrad/canal_profile.py` |
| Lock, pool and boat details | `stalingrad/canal_details.py` |
| Boat display frame and landmark layout | `stalingrad/canal_layout.py` |
| Canal depth, scene and render caches | `stalingrad/canal_iteration.py`, `stalingrad/canal_output_cache.py` |
| Track width, bay spacing, pillar count, visibility resolution and enabled components | `MetroOptions` in `stalingrad/metro_scene.py` |
| Plan curves, depth, frame transport and periodic banking | `stalingrad/orbit_paths.py` |
| Shared local frames and component transforms | `stalingrad/ribbon_geometry.py` |
| Deck, underside and paired arch construction | `stalingrad/metro_ribbon.py` |
| Pillar dimensions and axes | `stalingrad/support_geometry.py` |
| Pillar spacing and ink overlap objective | `stalingrad/pillar_placement.py` |
| Central pillar exclusion and track flip | `references/three_body/central_ink_refinement.json` |
| Base banking coefficients and approved coach lengths | `references/three_body/roll_orientation.json` |
| Coach appearance and rigid rail fitting | `stalingrad/metro_train.py`, `stalingrad/train_geometry.py` |
| Physical page fitting | `stalingrad/projection.py` |
| Exact Rotonde geometry and analytical outlines | `stalingrad/rotonde_geometry.py` |
| Rotonde camera views, corner placement and track occlusion | `stalingrad/rotonde_views.py`, `stalingrad/rotonde_composition.py`, `stalingrad/composition_occlusion.py` |
| Hidden lines and sparse path cleanup | `stalingrad/plotter.py`, `stalingrad/metro_rendering.py` |

`orbit_metro.py` remains a compatibility import surface. New implementation
code should import the specific module it needs.

The Rotonde composition is documented in [ROTONDES.md](ROTONDES.md). It has one
canonical output in `output/rotondes/`; dated trial generators and layout backups
have been removed. Model projections and track masks are independently cached,
so moving or resizing a building does not rebuild them.

The selected canal braid separates shape, depth, layout, decoration and export.
Its metro, solved depth and undecorated ribbon have independent caches.
See [CANAL_BRAID.md](CANAL_BRAID.md) for its tested contracts and commands.
Outside-boat pose and size changes reuse the depth and ribbon; decoration source
and all detail parameters still invalidate the scene. In-water boat clearance,
lock positions and carrier geometry invalidate the depth solve as needed.

## Reuse the scene from Python

```python
from pathlib import Path
from stalingrad.metro_scene import MetroOptions, build_scene
from stalingrad.metro_export import export_scene
from stalingrad.layout_cache import PlacementCache

scene = build_scene(
    MetroOptions(width=5.5, bay=8),
    cache=PlacementCache(Path(".cache/placements")),
)
export_scene(scene, Path("output/wider_tracks"))
```

Scene construction has no required output directory. It returns the railways,
track and train meshes, geometry audit, placement reports and timings. Export
checks the plotting SVG before publishing the SVG, optional preview and reports.
An unsuccessful export keeps the previous drawing available.

## Verification policy

Keep tests for decisions and contracts: curve stationing, weaving, rigid coach
fitting, visible-face rendering, cache invalidation and plotter output. One
composed-scene audit covers closure, gauge, train contact, paired arches and
support attachment. Adversarial cases verify that the audit rejects missing
rows, reversed arches, open floors and collisions.

Avoid asserting exact default path counts, historical search scores or artistic
coefficients. Those change during iteration. Large exports belong in a visual
verification run rather than several unit tests. After a structural refactor,
regenerate the final SVG and compare its PNG to the previous drawing.
