# Plotting the main canal drawing

Prepared for an AxiDraw A3, A4 landscape paper, and a 0.3 mm pen.

Use `canal_braid_a4_exact_plot.svg`. It preserves every segment of
`../../canal_braid/twist_placements/04-outer-and-central/canal_braid_a4.svg`.
Only stroke direction, exact endpoint joining, and stroke order have changed.
The original artwork and project source files were preserved.

The SVG is suitable for plotting: black unfilled paths, physical millimetres,
no raster images, fonts, masks, opacity, clipping, or transforms. Its page is
297 × 210 mm. All ink lies between x=8–289 mm and y=6–196 mm, including the
header and frame. The shortest source path is 0.550 mm.

| Measurement | Original file | Exact optimized copy |
| --- | ---: | ---: |
| Paths | 2,669 | 1,821 |
| Straight segments | 10,176 | 10,176 |
| Drawn distance | 17.8623 m | 17.8623 m |
| Pen-up distance, including start/return home | 40.8076 m | 2.6778 m |
| Driver preview, 25% drawing speed, strict order | 33.35 min | 21.68 min |

An orientation-independent multiset comparison verified every original segment
and its multiplicity. There are no exact duplicate segments in the source.
Raster previews were also inspected. The source's existing plot statistics
report 16.689 m for the scene; the measurement above includes the header and
frame too.

## Timing and settings

These are simulations using AxiDraw's official Python driver 3.9.6, model 2
(V3/A3 or SE/A3), high resolution, 75% pen-up speed, 75% acceleration, and
the driver's default standard pen lift settings. No plotter was operated.

| Drawing speed | Optimized full drawing |
| --- | ---: |
| 15% | 25.47 min |
| 25% | 21.68 min |
| 40% | 20.05 min |

Start at 25%; allow about 25–30 minutes for the full sheet including practical
handling. Pen calibration, ink, paper, and extra delays can change the duration.
Increasing drawing speed gives limited improvement because short strokes,
corners, acceleration, and 1,821 pen lifts consume much of the time.

Set plot optimization to **None / strictly preserve file order**
(`reordering=4`) for the optimized SVG. This also disables automatic gap joining.
The driver's default joining threshold is 0.006 inch (0.1524 mm), which can fill
intentional gaps in the drawing. With default joining enabled, the original
file previews at 26.59 minutes and the optimized file at 20.39 minutes, but the
driver adds connecting ink. Strict order is the recommendation for fidelity.

Calibrate pen-down position, then reduce the pen-up height to the smallest
reliable clearance above the sheet, approximately 1–2 mm if the setup allows.
An illustrative simulation with up/down positions 45/30 instead of 60/30
reduces the optimized time to 18.65 minutes. These servo percentages depend on
the pen mounting; calibrate clearance rather than copying them blindly.

The official API describes preview and optimization settings at
<https://axidraw.com/doc/py_api/>. The exact simulations and settings are saved
in `axidraw_simulation.json`.

## Detail and the physical pen

A 0.3 mm pen can plot every path, but closely spaced lines will merge on paper.
Examples in the current artwork have centerline separations of 0.13–0.28 mm
over several millimetres, including bridge details and boat outlines. The main
shapes, canal, trains, boat, and locks remain drawable; the densest ironwork
will appear darker. `pen_width_comparison.png` shows the same central crop at
0.18, 0.30, and 0.50 mm stroke widths. This is a geometric preview, not a model
of ink spread on a particular paper.

Changing `stroke-width` in the SVG changes the preview; the physical pen still
determines the plotted line width. For more detail with the same geometry,
use a finer physical pen, smooth low-bleed paper, or a larger sheet. A3 paper
would enlarge this A4 drawing by about 1.414× and separate the details further,
but the current file remains sized for the requested A4 paper.

For an optional future version using the 0.3 mm pen, make density changes
locally: collapse double outlines that are already unresolved by the pen,
or thin repeated bracing/ripples in the most congested regions. Preserve
silhouettes, crossing gaps, rails, canal edges, train windows, boat and lock
features. The existing 0.025 mm simplification and 0.55 mm minimum fragment
threshold are already conservative. A global short-path filter would remove
real small details: 568 current paths are under 1 mm.

Larger endpoint tolerances bring little benefit here. The 0.01 mm join trial
saves about 5 seconds and adds 0.117 mm of connecting ink in total; the 0.05 mm
trial saves about 32 seconds and adds 2.810 mm. Use the exact copy first.

## First physical test

Plot `canal_center_test_on_a4.svg` first, on A4 paper at 100% / original size.
It contains a 70 × 50 mm crop of the dense center, positioned in the middle
of the sheet without rescaling the linework. It previews at **5.41 minutes**
with the recommended settings. Inspect line separation, ink buildup at joins,
and pen clearance before the full sheet. The separate
`canal_center_test_70x50mm.svg` contains the same crop on an 80 × 60 mm page
with 5 mm margins.

## Regenerating the exact copy

From `/Users/teven/art/Stalingrad`, use the project's existing ordering module:

```python
from pathlib import Path
from stalingrad.plot_order import write_plot_order

source = Path("output/canal_braid/twist_placements/04-outer-and-central/canal_braid_a4.svg")
destination = Path("output/plotter/main-canal-a4/canal_braid_a4_exact_plot.svg")
write_plot_order(source, destination, tolerance=1e-7)
```

All SVGs were validated with the project's plot validator; the existing
plot-order tests pass. `geometry_report.json` contains measured distances and
segment-preservation results. `detail_spacing.json` contains local spacing
examples; its pair counts describe segment pairs, not a count of lost details.
