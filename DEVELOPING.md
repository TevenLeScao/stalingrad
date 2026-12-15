# Developing front-A

The only drawing path is:

`settings.BASELINE` → `front_a.build_scene` → `export.export_scene` → `output/front_a*`

`python -m stalingrad` runs it. Use `--output .cache/my-edit` to inspect a change separately.

## Where to edit

| Change | Module |
| --- | --- |
| Baseline shape, boat/locks, layers and extra pillars | `settings.py` |
| Front-A segmentation, junction lifts and supports | `front_a.py`, `carrier.py` |
| Orbit curves, stationing and transported frames | `orbit_paths.py`, `ribbon_geometry.py` |
| Shared time and binary orbit data | `three_body_phase.py` |
| Metro deck, paired arches and trains | `metro_ribbon.py`, `metro_train.py`, `train_geometry.py` |
| Metro seed, pillar search and refinement | `metro_scene.py`, `pillar_placement.py`, `central_refinement.py` |
| Canal ribbon, width, twists and poses | `canal_geometry.py`, `canal_profile.py`, `canal_layout.py` |
| Canal locks, bathing pools and boat | `canal_details.py`, `canal_scene.py` |
| Canal crossings, depth and assembly | `canal_rules.py`, `canal_depth.py`, `canal_itinerary.py` |
| Named strands and full bridge visibility | `knot_junction.py`, `bridge_layers.py`, `bridge_outline.py` |
| Hidden lines, pen strokes and page fitting | `plotter.py`, `metro_rendering.py`, `projection.py` |
| SVG validation, export and path ordering | `svg.py`, `export.py`, `plot_order.py` |
| Disposable caches | `cache.py`, `layout_cache.py`, `output_cache.py` |

## Edit a design

```python
from dataclasses import replace
from stalingrad.settings import BASELINE
from stalingrad.front_a import build_scene
from stalingrad.export import export_scene

design = replace(BASELINE, extra_supports=BASELINE.extra_supports + ((0, 250.0),))
scene = build_scene(design=design)
export_scene(scene, ".cache/my-edit", ink=design.ink)
```

`settings.py` keeps a single explicit `FrontADesign`. The fifteen front-A crossing stops live in `canal_rules.py`; the ten named strands and their total layer order live in `settings.JUNCTION`. There is no chain of old presets to follow.

## Geometry contracts

The metro seed uses NC.1 guides, a shared timed snapshot, approved roll controls and pillar/refinement settings. Depth spacing preserves its projected outlines. Front-A banks B by six degrees, splits A at named carrier boundaries, assigns passage depth bands and solves the canal against the complete assembly. Extra pillars attach after lifting and retain exact stations.

The two B strands remain distinct through their self-crossing and loop connections. Connections interpolate endpoint bands. True crossings require layer clearance; shared endpoints are contacts. Local physical depth controls a bridge's own arches, while named bands control visibility between assemblies.

The baseline uses whole-bridge occlusion, exact assembly outlines, both arch rows and zero added margin. Floors and fascia stay in the model. Plotting SVGs contain black unfilled paths; visibility is baked into the coordinates.

Use `RibbonFrame` origin, tangent, across and normal to extend track geometry. `OrbitRailway` supplies closed curves and plan/spatial station conversion independently of metro or canal appearance. A new trajectory can provide that carrier contract through `orbit_paths.load_orbits`; it also needs matching shared-phase data and front-A crossing rules. Add a source adapter when needed rather than restoring old galleries or command families.

## Inputs and verification

Only the orbit guides, binary time data, snapshot, roll controls, central refinement and relevant viaduct reference remain under `references/three_body/`. The [NC.1 source](https://www.threebodyorbits.com/orbit/hristov2024nc_nc1_1_1_1) supplies planar/time data; depth is artistic.

`.cache/front_a/` holds content-addressed metro seeds, audited scenes, layouts and export bundles. An empty cache uses the same builder. Frozen local pickle snapshots are never required. `--refresh` rebuilds tracked inputs; ordinary repeats reuse audited results. Temporary renders belong in `.cache/`.

Inspect the PNG after geometry changes and run relevant tests. Finish structural work with the full suite, Ruff and a cold render. Keep tests for frame closure, exact stationing, shared phase, physical clearance, named layers, coach fitting, cache invalidation and plotting contracts.
