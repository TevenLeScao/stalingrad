# Fixed clockwise itinerary

The canal now makes two symmetric, gradual 180-degree turns along the full outer reaches, about 3.7 times longer than before, at station fractions 0.242–0.499 and 0.742–0.999. Both faces have matching water texture, quays and structures. The material width remains constant within the turns; their projection naturally narrows as the ribbon stands edge-on. `canal_twists_a4.svg/png` shows the two enlarged twists. Existing crossing orders are retained.

The numbered check maps the twelve supplied stops, starting at the upper-left loop and travelling clockwise. Paired under/over instructions mean the canal occupies the middle layer of the other two branches, including two branches of the same metro.

1. Over
2. Over
3. Under / over, three-way
4. Middle of the knot
5. Over / under, three-way
6. Under
7. Under
8. Over
9. Under / over, three-way
10. Middle of the knot
11. Under / over, three-way
12. Under / over, three-way

The two central diagonal corridors, at station fractions 0.082–0.286 and 0.582–0.787, match the narrower visible width of the banked outer loop. Material width compensates for bank angle through the approaches, so the canal has the same visible width before and after each lock. Earlier individual crossing collars and tilt changes are removed. The outer returns retain curvature-safe widths and banking up to 34 degrees. The original outer-loop centreline and overall view are retained. The linked buoy strip is removed.

Two narrow lock chambers sit inside the broad canal on the diagonal approaches, at station fractions 0.067 and 0.567. Each has raised stone walls, two mitred gate pairs, winding gear and an arched iron footbridge inspired by the reference photo. The walls follow the carrier in short facets so they cannot slice through its changing depth. The old lock, its gates and footbridge, the floating fountain and the buoy strip are removed.

Water details use a local oblique height axis (`Chart.height_lean`) to reveal their depth from the plotting view. The barge has sloping hull sides, cabin walls, side and front glazing, an overhanging roof, a cockpit and deck rails. Swimmers have raised heads and elbows, and pool ladders and walks share the same local depth treatment. The detail sheet enlarges the two locks, the boat and the bathing area.

The depth solve includes actual sparse bridge members alongside the opaque metro surfaces, without counting a separated girder as an additional metro layer. Its periodic C2 spline is constrained over both the spline support and the larger export facets. Surface and sparse-member intersections are checked directly. All plot files remain A4 black, unfilled paths with a 0.3 mm pen.

`sketch_canal_itinerary.py` regenerates the drawing, detail sheet, numbered check and validation reports together. `--quick` creates the main drawing and a smaller preview in `draft/`. Metro geometry, solved depth and the undecorated ribbon have independent caches; assembled crossings and exported bank coverage are checked on every run. `iteration_report.json` records timings and cache reuse. Superseded trial exports and scene dumps have been removed.
