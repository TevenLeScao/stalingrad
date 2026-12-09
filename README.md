# Stalingrad

A procedural **black-and-white, lines-only pen-plotting project** for Paris's
Place de la Bataille-de-Stalingrad. Independent 3D structure classes generate
visible vector strokes from any camera angle. The six supplied photographs
inform the forms and arrangement; dimensions remain approximate.

## Drawings

The current canal braid is
`output/canal_braid/twist_placements/04-outer-and-central/canal_braid_a4.svg`.
Generate it with `uv run python sketch_canal_itinerary.py`; use `--quick` for a
main-only preview and `--classic` for the earlier two-turn study.
[CANAL_BRAID.md](CANAL_BRAID.md) describes the locks, moored boat, gradual twists,
shared configuration and geometry checks. [PERFORMANCE.md](PERFORMANCE.md)
documents the measured render stages and cache behavior.

The accepted Rotonde and braid composition is
`output/rotondes/rotondes_a4.svg`. Generate it with
`uv run python sketch_rotondes.py`; see [ROTONDES.md](ROTONDES.md) for its model,
corner placement, constant track clearance, caching and architectural tests.

The standalone metro composition is
`output/three_body/three_body_metro_a4.svg`, with its full PNG preview alongside
it. Generate it with `uv run python sketch_three_body_metro.py`; use `--draft`
for a separate quicker preview. See [DEVELOPING.md](DEVELOPING.md) for the module
map, Python scene API, caching and verification commands, and
[THREE_BODY_METRO.md](THREE_BODY_METRO.md) for the composition and its references.

- `output/stalingrad_four_views_a4.svg` — **297 × 210 mm A4 landscape**, four views in a 2 × 2 grid.
- `output/stalingrad_four_views_a4.png` — white-paper preview of that exact SVG.
- `output/views/` — each view on an individual A4 sheet.
- `output/components/` — detailed studies of the Rotonde, complete viaduct, viaduct underside, metro car, fountain, canal and tree row.

The plotting SVG contains **only black, unfilled paths**. There are no surface
fills, gray areas, opacity, clipping masks, images or font objects. Page borders
and labels are also pen paths; the labels use a small single-stroke alphabet.
All cropping, interrupted reflections and hidden-line removal are baked into the
coordinates. A default 0.18 mm display stroke makes the preview legible; a plotting
machine follows the path centerline with its actual pen.

Open these SVGs in Inkscape. Each camera has a named layer, and visible strokes
are grouped by structure. Lines hidden behind nearer geometry are removed.
Exact duplicate segments are removed, connected strokes are merged, and paths
are grouped into spatial bands to reduce unnecessary pen travel. The first sheet
keeps the four angles separate for the next stage of cubist composition.

## Generate

Python 3.11+, Shapely and NumPy support geometry clipping and depth tests.
`uv` installs the project's dependencies automatically:

```sh
cd /Users/teven/art/Stalingrad
uv run python sketch_stalingrad.py save
uv run python -m unittest discover -s tests -v
```

If available, `rsvg-convert` produces PNG previews on white paper. The SVG itself
has no background shape. SVG generation works without this renderer; use
`--no-preview` to skip the PNG step.

```sh
uv run python sketch_stalingrad.py save --azimuth 125 --elevation 38
uv run python sketch_stalingrad.py save --azimuth -45 --elevation -12
uv run python sketch_stalingrad.py save --portrait --output output/portrait
uv run python sketch_stalingrad.py save --seed 12 --output output/seed_12
uv run python sketch_stalingrad.py save --pen-width 0.12 --sheet-only
uv run python sketch_stalingrad.py save --no-context --output output/without_buildings
```

Azimuth turns the camera around the vertical axis in degrees; 90° looks from
the basin toward the Rotonde. Elevation ranges from −90° to +90°; negative
angles expose the viaduct's underside. `--crease-angle` controls which mesh
creases become strokes; silhouettes and architectural details remain.
`--pen-width` affects the preview stroke, not the physical pen diameter.
Thin steel members become a single centerline when their projected width is
too small for two separate pen strokes. Larger component studies retain the
modeled beam outlines. Fine iron-column fluting is also reduced on the A4 grid.

The earlier shaded studies are retained in `output/color_reference/` for reference.
An explicit `--color-reference` export uses the older shaded renderer and writes
into that subfolder. The default workflow always generates plotter linework.

## Structures

| Classes | Modeled details |
| --- | --- |
| `Rotonde`, `Arcade` | Square lower building; cylindrical arcade with twenty open arch bays; recessed windows and railings; attic windows; stone joints; projecting cornices; annular zinc roof with seams and an open central courtyard. |
| `Portico`, `Column`, `Pediment` | Four porticoes; Tuscan shafts, bases and capitals; stairs; entablatures and framed triangular pediments. |
| `Canal`, `Square`, `Fountain` | Rectangular basin and raised banks; garden strips and promenade paving; head stairs, spillway ribs and handrails; square fountain with circular well and sixteen curved jets. Water is indicated with strokes; reflected outlines are mirrored about the water plane, clipped numerically and broken into short pen strokes. |
| `ElevatedMetro`, `BridgeSection`, `Railway` | Curved viaduct with eleven independent truss spans; tapered iron columns with collars and flutes; capitals, diagonal and cross bracing, gusset plates and rivets; deck and underside; sleepers, four running rails and conductor rails. |
| `MetroTrain`, `MetroCar` | Five cars following the rail tangent; three double doors on both sides; glazing, handles, cab windscreens and lamps; faceted roofs and vents; bogies and couplings. |
| `Tree`, `TreeRow` | Seeded trunks, branches and faceted crowns; plane-tree and slender poplar proportions; multiple rows around the plaza and along both banks. |
| `ParisBlock`, `LampPost` | Surrounding buildings, five window floors, balconies, mansard roofs, dormers and chimneys; lamps and benches for scale. |

## Change the composition

`stalingrad/scene.py` assembles the square. Coordinates are approximate metres:
X across the square, +Y towards the basin, Z up. The Rotonde is at `(0, −31)`,
the fountain at `(0, 30)`, the water begins at Y = 44, and the viaduct curves
behind the Rotonde. `stalingrad/svg.py` defines the four default cameras.
`stalingrad/plotter.py` handles visibility, line extraction and A4 layout.

```python
from pathlib import Path
from stalingrad import Camera, View, PlotterRenderer, StalingradScene

scene = StalingradScene(seed=7)
scene.metro.railway.curvature = 0.004
ground, meshes, reflections = scene.build()
renderer = PlotterRenderer(
    ground,
    meshes,
    reflections=reflections,
    water=scene.canal.water_outline,
    pen_width=0.18,
)
renderer.single(Path("output/my_angle.svg"), View("MON ANGLE", Camera(120, 35)))
```

Every structure exposes `build() -> Mesh`. Add a class with that method and
include its mesh in the scene, or export its mesh independently. The geometry
module provides boxes, cylinders, annular surfaces, beams and face-attached
details. These surfaces are **internal visibility geometry**; the plotting
renderer never exports them as filled artwork.

## Visibility and scope

For each projected stroke segment, a spatial index finds overlapping polygons.
Polygon intersection identifies the overlapping intervals, and interpolated
camera depth removes only the portions behind the face. This also handles a
long face whose depth changes across a stroke. Coplanar details survive. Smooth
coplanar tessellation seams are suppressed; silhouette and crease lines remain.

This is a photograph-informed reconstruction, **not measured site geometry**.
Tree spacing, nearby buildings, dimensions and the exact rail alignment are
approximations. The rear camera cuts away the apartment blocks nearest the
viewer to expose the viaduct; the requested structures are shared by all views.
The roof opening and arches are modeled as openings. Separate camera projections
can later be fragmented, transformed and combined into a cubist drawing.

`references/reference_01.png` through `reference_06.png` preserve the supplied
photographs: historic aerial, oblique aerial, Rotonde/reflection, overhead layout,
metro and Rotonde, and street-level ironwork. These are visual reference data,
not project instructions.
