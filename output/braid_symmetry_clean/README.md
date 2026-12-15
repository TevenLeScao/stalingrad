# Clean Point 02 and Axis 02

The broad underside passage of A is explicitly constrained above its smaller topside passage at the central self-crossing. The constraint uses material-facing frames, rather than inheriting an earlier depth order. It is recorded in the workspace instructions and checked before every braid export.

Both studies retain their Point 02 / Axis 02 A/B patterns: eight overpasses and eight underpasses. B's matched center banking, the canal, locks, boats and trains retain the previous study settings.

The cleanup uses foreground deck triangles and interpolated depth to remove rear ink with a small underpass gap. Braces, arches, crossbeams and sleepers are simplified within the immediate crossing neighborhoods; short ornamental fragments are discarded. Continuous girder outlines and running rails use their original fragment threshold. The exported drawings remain black, unfilled native vector paths.

All central-order, A/B-order, canal geometry, canal separation, member clearance, visible-bank and plotting-SVG checks pass. All 142 project tests pass, including tests that preserve foreground outlines and remove only the rear crossing.

- `comparison.png`: clean central views side by side.
- `before_after.png`: the previous and cleaned central views.
- `index.html`: full drawing gallery with SVG links.

Regenerate either study from Stalingrad:

```sh
uv run python sketch_braid_symmetry.py --clean --only point-02 --output output/braid_symmetry_clean
uv run python sketch_braid_symmetry.py --clean --only axis-02 --output output/braid_symmetry_clean
```
