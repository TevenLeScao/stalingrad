# Foreground A variant

This separate experiment changes the two central underside A/B crossings to
A above B, at A parameters 0.357618 and 0.368136. A remains below B at its four
outer crossings with B's return sections. The B/B order is retained.

Topside A is the foreground metro assembly between its canal intersections
(A parameters 0.845026 and 0.880940). The canal stays above A at both endpoints.
The central A/A order is consequently reversed; the outer A/A crossings retain
the larger underside above the smaller topside.

The rules and local geometry preprocessing are isolated in
`stalingrad/braid_front_study.py`. Existing renderers, original presets and the
other agent's detail work are not edited by this variant. A saved original scene
in `.cache/front-a-baseline.pkl` stabilizes the comparison while shared source
files are changing. Without that snapshot the normal original build is used.

Each A reach has independent core bands and physical transitions. Transition
ramps replace adjacent ramps, avoiding additive depth distortions. Mesh faces
and braces receive vertices at the exact layer boundaries so their carrier
identity cannot extend across a transition. The complete-profile policy applies
to the constant crossing bands; A's transitions use physical depth visibility.

```sh
uv run python sketch_braid_front.py
uv run --with pillow python tools/braid_front_review.py
```

`rendered_front_check.json` verifies painted ink per strand, exactly two central
underside crossings, an unobstructed topside profile, and canal clearance at both
topside intersections. Geometry, surface, iron-member, complete bridge and bank
visibility audits are also supplied. `comparison.png` shows the prior and new
orders; `canal_braid_a4.png` is the full render.
