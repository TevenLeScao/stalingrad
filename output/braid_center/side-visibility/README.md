# Consistent truss-side visibility

The isolated right-hand arch row in the second excerpt is removed by the same
rules used throughout the drawing:

1. Every arch, end post, internal post, and diagonal brace carries its outward
   side normal at its own exact carrier station. Opposite rows have opposite
   normals; rolling spans do not reuse a single bay-midpoint normal.
2. Rear-facing side detail is hidden. Camera-facing detail is eligible for
   drawing; edge-on detail can remain as a silhouette. A turning segment is
   clipped at the interpolated facing transition.
3. Eligible arches and braces still respect their own physical deck and slab.
   Two-sided line geometry never bypasses local occlusion.
4. Visibility between different bridge occurrences continues to use the fixed
   junction orders and whole-bridge masks. Continuous deck cells have no
   internal transverse end caps.
5. Render caches include the per-vertex side-facing metadata.

Both rows remain in the 3D model. Visibility applies to all rows and cameras,
without deleting a particular bay or selecting a region of the page.

Regression checks cover camera reversal, turning segments, silhouettes,
physical deck occlusion, and exact side normals on every arch, post and brace
in the test scene. The complete test suite and Ruff checks are run before
final delivery.

Regenerate with:

```sh
uv run python sketch_braid_center.py --output output/braid_center/side-visibility
```
