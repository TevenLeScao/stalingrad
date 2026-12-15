# Front A, without crossing margins

Same geometry and orders as `front-a/`, with upper-profile padding disabled.
Lower ink stops at the exact deck-and-arch profile. Rounded stroke caps may touch
the upper outline; the foreground interior remains opaque.

The revised profile comes from the actual slab faces and both arch curtains in
`bridge_outline.py`; it preserves each arch valley instead of filling a convex
envelope across the bridge. Both two-sided arch rows are retained, with physical
deck occlusion deciding which parts are visible. `rendered_front_check.json`
verifies 11 visible side-arch paths for each row of the lifted topside A section.
The previously rejected envelope render remains in `front-a-first-no-margins/`.

`InkRules.crossing_pen_clearance=False` disables the automatic pen-width padding,
and `crossing_gap=0` requests exact edges. Other presets retain their defaults.
`crossing_outline="assembly"` and `paired_arches=True` select the actual outline
and both structural arch sides for this variant.

```sh
uv run python sketch_braid_front.py --no-margins
uv run --with pillow python tools/braid_front_review.py --no-margins
```

The existing saved scene is reused for this ink-only edit.
`whole_bridge_report.json` records `stroke_aware_gap=0`.
`rendered_front_check.json` checks that no lower painted ink enters the upper
interior beyond its outline stroke, with 0.001 world-unit tolerance for SVG
coordinate rounding. The two central underside crossings, clear topside span,
and canal above both topside endpoints remain verified.

`comparison.png` shows the previous margins and the exact-edge rendering.
