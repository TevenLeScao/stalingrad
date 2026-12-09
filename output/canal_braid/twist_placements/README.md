# Long half-turn placement studies

[The A4 comparison sheet](twist_placements_a4.svg) shows the classic two-turn drawing and three alternatives at one shared scale. Its thinner display stroke keeps the reduced drawings legible; individual A4 drawings retain the 0.3 mm pen. All alternatives have two matching 180-degree turns, each covering the same 0.257 fraction of the circuit. The current combined drawing is in [04-outer-and-central/](04-outer-and-central/canal_braid_a4.svg).

| Panel | Placement | Full-size preview |
| --- | --- | --- |
| 0 | Current long outer reaches | [Current](../outer_weave/fixed_itinerary/canal_braid_a4.png) |
| 1 | Earlier, near the knot exits | [Knot exits](01-knot-exits/canal_braid_a4.png) |
| 2 | Around the outside bends | [Outer bends](02-outer-bends/canal_braid_a4.png) |
| 3 | On the incoming and returning diagonals | [Approaches and returns](03-approaches-returns/canal_braid_a4.png) |

Each folder also contains its plotter SVG, placement parameters and actual geometry, crossing and visible-bank reports. The earlier alternatives retain the basin annex on the inner bank when a moved turn reverses the material frame. The current combined drawing omits that annex.

```sh
uv run python sketch_canal_placements.py
uv run python sketch_canal_placements.py --sheet-only
```

The second command rebuilds the comparison from existing validated exports. Comparisons undo each source's page fit before applying a common fit, so differences in placement are not confused with changes of scale.

## Outer bends plus small central bends

[Combined study SVG](04-outer-and-central/canal_braid_a4.svg) · [Preview](04-outer-and-central/canal_braid_a4.png) · [Four-turn detail sheet](04-outer-and-central/canal_twists_a4.png)

This keeps the outer-bend study and expands the central turns to exactly the same length. The outer half-turns cover 0.257 of the circuit; the central pair now covers 0.514, twice its preceding length, with its centres moved inward to 0.171 and 0.671. Overlapping regions blend into continuous rolling motion. Artistic depth spacing opens room between metro layers while keeping every metro point unchanged on the plotting page. Both canal faces retain the same details.

```sh
uv run python sketch_canal_placements.py --outer-plus-central
```

The latest combined study reverses all four canal turns. Its boat rests behind the upper-left outer rim at station fraction 0.918, with its bow pointing right and its cabin rising beyond the quay. Scale 2.3 makes it about 44% larger than the preceding boat. The pose is lowered so the actual canal surfaces hide part of the hull while the cabin windows and chimney remain visible. The mast and wake marks are omitted. The leftover basin-and-park annex is removed; both locks and the bathing area remain. The canal keeps its full material width through the former corridor ends; gradual transitions remain local to the unchanged locks.
