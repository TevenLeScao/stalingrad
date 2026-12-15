# Stalingrad / braid symmetry studies

Three variants per rule. All have exactly eight A-over-B and eight A-under-B intersections.

- **Point 01 / Axis 01:** minimize changes to the original A/B order.
- **Point 02 / Axis 02:** favor alternating crossings along A.
- **Point 03 / Axis 03:** a different crossing rhythm.

Point symmetry reverses A/B order between opposite crossings. A 180° rotation about the normal axis through the center preserves that order. Paired metro self-crossings follow the corresponding rule; the fixed central self-crossing keeps its original order because it has no distinct opposite partner. These are crossing-order studies; the traced plan retains its original small positional symmetry error, and the locks and trains are not duplicated to enforce decorative symmetry.

B's lower center section uses the banking of its upper opposite section, blended smoothly into the original reaches. Its plan centerline stays in place. The canal's central depth is solved again around the new metro layers; its approved lock and boat settings are retained. Extra clearance around ironwork prevents the adjusted canal from clipping an arch.

Each folder contains a black, unfilled plotting SVG, a 2200-pixel PNG, an A/B and self-crossing report, and the canal geometry, surface separation, iron-member separation and visible-bank audits. These audits do not assert that every metro iron member forms a physically collision-free structure: the source is an artistic three-body braid with tightly overlapping projected track geometry.

Open `index.html` for the full drawings or `comparison.png` for the central crossing comparison. `b_section_before_after.png` shows the banking change in Point 02.

Regenerate from the Stalingrad project:

```sh
uv run python sketch_braid_symmetry.py
```

The accepted output in `output/canal_braid/twist_placements/04-outer-and-central/` is retained for comparison.
