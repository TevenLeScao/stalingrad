# Canal crossing, left loop

The canal passes above B's connecting loop at the left crossing and stays below
B's return at the right crossing. The opposite loop retains its inverse order.
Track geometry and the three-way metro junction use the preceding study's rules.

`center_canal_inverse_study()` selects the left overpass through stop 13
(phase 0.682–0.710), independently of the right crossing at stop 10.

```sh
uv run python sketch_braid_center.py --canal-inverse-left --output output/braid_center/canal-inverse-left
uv run --with pillow python tools/braid_junction_review.py --output output/braid_center/canal-inverse-left --before consistent-three-way
```

`comparison.png` shows before/after; `canal_loops.png` compares the two loops.
The geometry, surface separation, iron-member, bank visibility, whole-bridge
and exported metro ink audits pass.
