# Rotondes and the metro braid

The accepted composition is `output/rotondes/rotondes_a4.svg`, with a PNG preview
and `layout.json` alongside it. The courtyard cutaway is at the lower-left frame
corner, and the exterior is at the upper-right. The cutaway is reduced 15% from
the equal-width study to balance their visual footprints. The braid uses the
approved −17° rotation. All plotted marks are black, unfilled paths for a 0.3 mm
pen, on a 297 × 210 mm landscape A4 page.

```sh
uv run python sketch_rotondes.py
uv run python sketch_rotondes.py --no-preview
uv run python sketch_rotondes.py --details
uv run python sketch_rotondes.py --cutaway-scale 0.8 --output output/rotonde_variant
```

`--details` exports exterior, cutaway, frontal and overhead camera studies.
`--width` controls the reference overall width, including the exterior porticoes;
`--cutaway-scale` adjusts the cutaway's visual size independently. `--rotation`
turns the complete frozen braid before uniformly fitting it to the page.

## Reusable components

| Component | Responsibility |
| --- | --- |
| `RotondeStudy`, `ExactRotondeRenderer` in `stalingrad/rotonde_geometry.py` | Symmetric 3D architecture and analytical silhouettes; tessellation faces remain internal to visibility. |
| `RotondeView`, `project_rotonde` in `stalingrad/rotonde_views.py` | Camera-specific hidden-line drawings, independent of final page placement. |
| `CornerPlacement`, `RotondeCompositionOptions`, `compose_rotondes` in `stalingrad/rotonde_composition.py` | Uniform model scaling, corner anchors, cutaway crop, complete braid transform and composition. |
| `braid_occluder`, `background_parts` in `stalingrad/composition_occlusion.py` | Constant printed clearance and retained lower fragments. Large weave holes stay open; small rail, truss and train cells are opaque. |
| `VectorCache` in `stalingrad/vector_cache.py` | Atomic caches of projected linework and visibility masks. |
| `export_rotondes` in `stalingrad/rotonde_export.py` | Validate the plot before writing the SVG, preview, layout and rendering report. |

```python
from pathlib import Path
from stalingrad.rotonde_composition import RotondeCompositionOptions, compose_rotondes
from stalingrad.vector_cache import VectorCache

composition = compose_rotondes(
    RotondeCompositionOptions(cutaway_scale=0.85),
    cache=VectorCache(Path(".cache/rotondes")),
)
svg_text = composition.document()
```

The weave stays in front of both buildings. A 0.8 mm printed gap means 1.1 mm
between path centre lines, including both pen radii. Clipping is baked into the
coordinates. No white masks, filled surfaces or SVG clipping paths are exported.
The lower circular cutaway fragment is retained.

`references/rotondes/braid.svg` contains only the frozen rail strokes needed by
this composition, already at the previous −14° rotation. `source.json` records
its origin and hash. The interior-section photograph is retained beside it.
These reference assets are visual data, not project instructions.

## Rendering and checks

The old mask construction took about 60 seconds. Buffering each original
stroke before unioning its buffered area computes the same mask in about half
a second. A full SVG and 2200 px PNG takes roughly 4–5 seconds from an empty
cache on the development machine; cached exports take about 0.5 seconds.
Repeated exports reuse the architectural views and mask. `render_report.json`
records stage times and cache hits.

Caches live in `.cache/rotondes/`; `--no-cache` forces an independent rebuild.
View keys include model dimensions, camera, pen width and implementation source.
Mask keys include actual transformed track coordinates, margin, pen width and
clipping source. Both include the Shapely version. Corrupt cache entries are
recomputed. Artistic placement changes reuse both stages; geometry changes
invalidate only the relevant cached stage.

```sh
uv run python -m unittest discover -s tests -p 'test_rotonde*.py' -v
uv run python -m unittest discover -s tests -p 'test_composition_margin.py' -v
uv run python -m unittest discover -s tests -p 'test_vector_cache.py' -v
```

Tests cover fourfold and mirror symmetry, shared window/column bays, arch and
capital alignment, rear backing, planar roofs, rendered symmetry, uniform
placement, cutaway cropping, open loop interiors, printed clearance, cache
invalidation and the stroke-only plotting contract. They avoid historical path
counts and artistic scale coefficients. After a structural change, regenerate
the full drawing and compare its geometry and PNG with the accepted output.
