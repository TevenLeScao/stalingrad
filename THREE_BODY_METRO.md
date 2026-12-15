# Trois corps / trois métros

Three Stalingrad metro ribbons follow the sweeping loops, small curls and
crossings of the supplied three-body orbit image. Track width and rail gauge
are constant, and sleepers and arch bays are spaced by distance in the plan.
Their architectural frames make one full turn, with minimum-rotation transport
and a closure correction; the columns change gravity smoothly with each ribbon.
The three plan curves were traced and smoothed. A full turn lets the same
architectural side return at the seam, unlike a half-twisted Möbius strip.
Depth is added artistically to weave the crossings.

The default orientation now uses a searched periodic banking profile around
each track's direction of travel. The search balances projected truss
compression, the distribution of estimated ink weight, and track-normal
rotation near the metros. It keeps the centerlines, synchronized anchors,
coach sizes and pillar attachment stations fixed. Rail roll cannot straighten
the orbit's centerline; it changes banking and the view of its side trusses.

`references/three_body/roll_orientation.json` stores five smooth roll controls
per track: a constant phase plus sine/cosine terms for one and two cycles.
The periodic controls preserve frame closure. Changing them invalidates cached
train poses, so each train is refitted to the new banked rails.
`output/three_body/orientation_search/report.json` records the search weights,
projection metrics and the measured car-to-car bank and heading angles.
The ink metrics are a projection model; rendered comparisons provide the visual check.

Every closed return of a track must include both an overpass and an underpass
with other tracks. The checker tests both arcs between visits to each
self-crossing, including arcs across the parameter seam, plus every full
circuit. This prevents an entire lobe from remaining above or below the rest.
The depth solver reverses the fewest crossing orders and prefers isolated
crossings away from trains. Smooth local changes leave the planar routes and
the depth around each train fixed. `output/three_body/knotting_report.json`
records the crossing reversals and each closed return's over/under counts.

The metro anchors now use one shared snapshot of
[NC.1](https://www.threebodyorbits.com/orbit/hristov2024nc_nc1_1_1_1), at
42.0166% of its 188.6366241413-unit period (time 79.2586987664). The source is
the site's precomputed TBO3 orbit data, sampled with its Hermite time convention.
NC.1 is a choreography: all three bodies follow the full pattern at different
phases. The three drawn metro circuits remain an artistic division of that
pattern; their anchors match the three bodies at this single physical time.
Subpixel corrections align the traced guides exactly at those anchors.

The main drawing is `output/three_body/three_body_metro_a4.svg`, **A4 landscape,
297 × 210 mm**, for the requested **0.3 mm pen**. Its PNG is a white-paper preview
of that exact SVG. `metro_figure_eight_light_a4.svg` in the same folder is a lighter
A4 portrait version of the earlier figure eight.

Each route has regular side arches and one three-car metro train. Pillar
placement starts from five candidate pairs per route, separately from banking:
consecutive spans, including the closing seam, stay within 20% of the average
plan distance. A cyclic shortest-path search scores the actual visible drawing
strokes around the shafts, then coordinates the three routes to avoid nearby
pairs. Shaft centerlines must be separated by at least 1.05 mm at the default
0.3 mm pen width. The support stations can move independently of the arch bays;
each pair retains its transverse capital and correct attachment to the deck.
Geometry behind another track remains hidden. The score also discourages short,
isolated shaft fragments. `output/three_body/pillar_placement_report.json`
records the baseline, chosen stations, spacing, projected separation and ink
overlap measures. The search is coordinated per route; it does not claim a
global optimum over all possible placements.

The current composition deliberately omits pillar pairs from the central knot,
including pairs attached outside it whose shafts reach into it. Empty central
spans are allowed, so the 20% spacing bound applies to the initial grid rather
than the final support count. `references/three_body/central_ink_refinement.json`
defines this exclusion ellipse and a 180-degree reversal of track 2. The
reversal covers most of that circuit, fading smoothly to zero around its metro.
The entire train footprint and its orientation stay fixed, as do the orbit,
weaving and frame closure. The broader reversal avoids extra small twists in
the middle. `output/three_body/central_refinement_report.json` records the
retained pairs. The rendered flip trials are in `output/three_body/central_refinement/`.

The supplied Paris viaduct photograph is the structural
reference: arched trusses stand ABOVE the deck on the train face. Their end
posts are 0.9 model units high and their crown is 1.65 units high, with two
large X-braced panels per span. The camera never chooses which way they bend.
Both lateral deck edges carry a complete truss row. These open iron members
render from either side; only genuine occlusion by the deck or a train removes
hidden strokes. The audit rejects a missing row or a row on the wrong edge.
Each route's pillars extend from the face opposite its
metro, with the capital beams attached directly to the deck surface. The
right-hand metro uses the visible face at its synchronized orbit anchor so
its roof, windows and cab read clearly. Doors, windows, cab windscreens and simple roof vents
remain legible with a 0.3 mm pen. Rivets, flutes, stacked collars, fine hatching
and conductor rails remain omitted.

The two deck faces now have different engineering detail. Top-face rails and
short sleepers follow the ribbon's train side and disappear as it turns away.
The underside has deeper continuous edge girders, broad outlined transverse
beams and a single diagonal in every third bay, alternating direction. These
members sit below the opaque deck, so the existing hidden-line solver removes
them from top views. The earlier half-twisted figure eight keeps its symmetric
cross-section so its faces still join at the seam.

Each coach is a closed rigid shell, including its floor. Its two bogies contact
the actual running rails, and its heading follows their chord. Train spacing
uses spatial distance rather than the flat-plan ruler used for arch bays.
Coaches fit without intersecting; couplers attach to their ends and remain
between 0.8 and 1.25 model units. Tight turns can use shorter coaches while
keeping the approved train anchor unchanged.

The generator runs these invariants before saving a drawing:

- Centerlines, rail curves, and architectural frames close after one circuit.
- Frames remain orthonormal and right handed, with no jumps at spline knots.
- Rail gauge and deck width stay constant.
- Arch crowns, end posts, pillars and capital beams remain correctly attached and oriented.
- Coach shells are closed, planar and outward facing; wheels stay on the rails.
- Coaches do not intersect, and their couplers stay short and attached.
- The three train anchors remain at the shared NC.1 phase.
- Every closed lobe passes both over and under other tracks.

The numeric audit is saved as `output/three_body/invariant_report.json`.
The test suite also removes a coach floor and reverses an arch to verify that
the checks catch invalid geometry, rather than merely accepting the default model.

Running rails and deck edges are long continuous curves on the shared deck
surface. Duplicated raised rails and face-filtered parallel girder copies have
been removed: they caused the small dangling strokes around the bends and
pillars. Opaque side walls have been replaced with open arched panels.
Aligned visibility gaps up to 0.45 mm are joined; actual passages behind a
bridge or train remain hidden. Arch visibility selects whole bays, including
both end posts, rather than cutting ends at a facing threshold or relying on
the next bay's post. Fragments below 0.55 mm are removed, and coordinate simplification
stays within 0.025 mm.

The SVG contains only black, unfilled paths. Internal deck and girder surfaces
remove hidden strokes before export, so there are no white masking shapes,
clipping paths, fonts or raster images in the plotting file. Each orbit and its
rails, girders, sleepers, arches, pillars and train have named Inkscape groups. The
current path count and ink length are in `output/three_body/plot_statistics.json`.

```sh
cd /Users/teven/art/Stalingrad
uv run python sketch_three_body_metro.py --light-eight
uv run python sketch_three_body_metro.py --supports 0 --output output/three_body/no_columns
uv run python sketch_three_body_metro.py --bay 9 --output output/three_body/wider_arch_bays
uv run python sketch_three_body_metro.py --width 5.5 --output output/three_body/wider_tracks
uv run python sketch_three_body_metro.py --no-trains --no-arches --output output/three_body/plain
uv run python sketch_three_body_metro.py --baseline-orientation --output output/three_body/baseline
uv run python sketch_three_body_metro.py --baseline-pillars --output output/three_body/baseline_pillars
uv run python sketch_three_body_metro.py --no-central-refinement --output output/three_body/with_central_pillars
uv run python optimize_metro_orientation.py --ink-priority 3
uv run python -m unittest discover -s tests -v
```

`stalingrad/orbit_metro.py` re-exports `OrbitRailway`, `SparseMetroRibbon`,
`OrbitMetroTrain` and `SparseMetroRenderer`. Their implementations are split
between `orbit_paths.py`, `metro_ribbon.py`, `metro_train.py` and
`metro_rendering.py`. `metro_scene.py` assembles the composition and
`metro_export.py` validates and publishes its files. See [DEVELOPING.md](DEVELOPING.md)
for the scene API, draft workflow and test policy. Each structure builds a standard
Stalingrad `Mesh`, so it can be recomposed or viewed with another camera. The renderer uses explicit,
sparse engineering strokes and the project's existing hidden-line solver.
`train_geometry.py` fits rigid coaches to spatial bogie contacts;
`orbit_checks.py` audits the geometry before export.
`knotting.py` detects closed returns and chooses a minimal weaving repair.
`roll_optimization.py` searches closed, smooth banking profiles.
`pillar_placement.py` places supports against the current camera and visible ink.
`references/three_body/viaduct_side_truss_reference.png` preserves the photo
that defines the corrected top-chord orientation.

The source image and reusable 512-point guides are in `references/three_body/`.
`nc1_snapshot.json` records the common time, body assignment, anchors and
opposite train/pillar faces. `stalingrad/three_body_phase.py` samples the saved
orbit binary, so generation and tests work without fetching the website again.
Normal drawing generation uses only NumPy, Shapely and the saved guides.

The supplied image is visual reference data, not project instructions. The other
Stalingrad drawings and their detailed generators remain available.

## Other trajectory sources

The standalone metro command also accepts `--trajectory path/to/orbit.json`.
`stalingrad/trajectories.py` separates the accepted NC.1 reference from new
model-coordinate sources. Custom sources use their own anchors and skip the
NC.1 central refinement. The mixed-style `python -m stalingrad tracks` command
can replace any body with a canal or another registered track style. See
[DEVELOPING.md](DEVELOPING.md#add-a-trajectory) for the schema and extension API.
