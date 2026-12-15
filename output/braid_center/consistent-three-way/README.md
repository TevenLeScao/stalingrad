# Consistent three-way knot

The two close B occurrences are separate named strands. One junction-wide layer order controls their geometry, clipping, and SVG groups; neighbouring intersections cannot choose contradictory orders.

In the marked left three-way group, **B-return-left is above B-main-lower, which is above A-wide**. In the right group, **B-main-upper is above B-return-right, which is above A-wide**. The smaller A occurrence remains below A-wide. All local orders derive from one total order in `knot_junction.py`.

Each named occurrence has a stable depth band throughout the knot, with smooth original-depth approaches. B retains its six-degree bank adjustment. The actual coach footprints and the original drawing are preserved. The complete bridge profiles—including truss openings—occlude lower strands, and pen-width-aware clearance keeps stroke caps from becoming false connections.

SVG groups include the strand names. `junction_report.json` verifies the shared order; `whole_bridge_report.json` checks full component clearance; `rendered_junction_check.json` checks each strand's emitted paths against every higher profile. The original pairwise versions remain available in their earlier folders.

```sh
uv run python sketch_braid_center.py --output output/braid_center/consistent-three-way
```

The junction is configured through `central_knot()` and `KnotJunction.with_order(...)`. Changing one order updates all local three-way groups together. Contradictory orders and overlapping carrier identities are rejected.

## Junction connections

The short loop between each group’s two B strands is an explicit connection.
Its depth interpolates smoothly between the endpoint bands instead of reverting
to the unrelated original depth. Its complete bridge profile covers A throughout
the loop. Joined endpoints are contacts, not additional crossings; all actual
B/B crossings remain separately ordered. The model rejects missing neighbouring
crossings, collapsed self-crossing identities, and connections containing an
unmodelled metro crossing.

`rendered_junction_check.json` includes all six strand identities and both
connections, with painted stroke widths included in the overlap check.

Internal deck/arch visibility uses each assembly's original local depth;
the junction bands govern visibility between assemblies. This preserves each
bridge's own details when changing its place in the knot.
Regenerate the ink audit and comparison with:

```sh
uv run --with pillow python tools/braid_junction_review.py
```
