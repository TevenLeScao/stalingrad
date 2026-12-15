# Front A, without crossing margins

Same geometry and orders as `front-a/`, with upper-profile padding disabled.
Lower ink stops at the exact deck-and-arch profile. Rounded stroke caps may touch
the upper outline; the foreground interior remains opaque.

`InkRules.crossing_pen_clearance=False` disables the automatic pen-width padding,
and `crossing_gap=0` requests exact edges. Other presets retain their defaults.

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
