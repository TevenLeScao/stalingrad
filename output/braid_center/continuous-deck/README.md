# Continuous bridge details

The artist's first crop showed a hole where structural lines were interrupted,
not merely stray fragments. The earlier suppression approach was rejected and
has been removed.

Tracing the exact missing SVG segments identified opaque transverse fascia at
every deck cell and self-clipping across junction approach boundaries. The deck
now has continuous longitudinal fascia without internal end caps. The fixed
junction depth bands remain unchanged; their blend approaches keep the same
assembly identity for visibility. Explicit two-sided open lattice and girder
outlines retain their continuity within an assembly. Other strands still obey
the existing whole-bridge crossing masks, and ordinary back-face geometry still
uses physical local visibility.

The running rails remain edges of the deck triangulation, and underside
bracing follows the same slab triangles. No incomplete-diagonal deletion or
rear-facing ornament suppression is applied.

`first-hole.png` compares the artist's first close-up with the corrected render.

Regenerate with:

```sh
uv run python sketch_braid_center.py --output output/braid_center/continuous-deck
```
