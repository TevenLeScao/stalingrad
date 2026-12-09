# Le métro / ruban sans fin

An independent Stalingrad study: the elevated iron viaduct becomes an upright
figure eight with a half twist, inspired by the perspective and lattice of the
supplied Escher print. The iron columns turn with the ribbon, so the drawing's
gravity changes as the eye follows it. The existing square and its component
exports are not overwritten.

`output/metro_loop/metro_figure_eight_a4.svg` is the main **A4 portrait,
210 × 297 mm** drawing. Its PNG is a white-paper preview of that SVG.
`output/metro_loop/metro_mobius_loop_a4.svg` is the oval loop variant.
`output/metro_loop/oblique/metro_figure_eight_a4.svg` looks around the same
figure eight from 73° azimuth and 12° elevation.

These are black, unfilled pen paths, with visibility and cropping calculated
before export. Rails, rivets, hatching and lettering are vectors. Open parts of
the deck are true lattice; the short bearing plates at the figure-eight crossing
hide the rear passage to make its depth readable. Named Inkscape groups separate
trusses, the open deck, crossing plates, trackwork and iron columns.

```sh
cd /Users/teven/art/Stalingrad
uv run python sketch_metro_loop.py
uv run python sketch_metro_loop.py --shape oval
uv run python sketch_metro_loop.py --azimuth 73 --elevation 12 --output output/metro_loop/oblique
uv run python sketch_metro_loop.py --no-columns --output output/metro_loop/ribbon_only
uv run python sketch_metro_loop.py --phase 0.3 --depth 11 --output output/metro_loop/rolled
uv run python -m unittest discover -s tests -v
```

The new module is `stalingrad/metro_loop.py`. `MobiusRailway` provides an
arc-length parametrized spatial centreline and local `RibbonFrame`;
`LoopBridgeSection` makes modular X-braced spans; `TwistedElevatedMetro.build()`
returns a normal Stalingrad `Mesh`, usable with any existing `Camera` and
`PlotterRenderer`. Columns reuse `architecture.Column`, including capitals,
collars, bases and flutes. Construct a new railway after changing its dimensions
so its arc-length table is rebuilt.

After one lap the ribbon's across and normal axes reverse. Symmetric trackwork
on both sides joins through that reversal; after two laps the original
orientation returns. The two passes at the waist are separated in depth, so
the crossing is spatial geometry rather than two flat SVG paths.

```python
from pathlib import Path
from stalingrad import Camera, Mesh, PlotterRenderer, Vec3, View
from stalingrad.metro_loop import MobiusRailway, TwistedElevatedMetro

railway = MobiusRailway(radius_x=21, radius_z=46, width=9.4, depth=9, phase=-0.22)
metro = TwistedElevatedMetro(railway, spans=16, supports=8)
renderer = PlotterRenderer(Mesh("ground"), [metro.build()], pen_width=0.15)
renderer.single(
    Path("output/my_loop.svg"),
    View("MON RUBAN", Camera(90, 6, Vec3(0, 0, 0))),
    width=210,
    height=297,
)
```

The source attachments are preserved in `references/metro_loop/` as
`metro_underside.png` and `mobius_print.png`. They are visual references,
not project instructions.
