# Broad A above B: whole-bridge passage layers

The central junction uses the hierarchy **broad underside A above B above smaller A**. This supersedes the earlier central A-under-B variant. B keeps its six-degree lower-center banking adjustment.

“Above” applies to a complete bridge assembly. The renderer sweeps the deck, underside girders and arched-truss profile, treats lattice openings as opaque to lower passages, and clips every lower component that overlaps it. It leaves upper-assembly details intact. The crossing profiles come from the actual carrier frames and dimensions; there are no circular cleanup zones or ornamental thinning. Small silhouette clearance keeps lower stroke caps from touching upper edges. Hidden gaps are never reconnected by path cleanup.

Depth is checked against the entire upper assembly, not only its centerline or deck surface. The complete geometry audit covers the five crossings of the central junction. The physical occlusion policy remains in effect elsewhere and for the original design. `InkRules.crossing_radius=None` requests whole-bridge layers at all metro crossings, subject to their full-depth checks.

The SVG remains native black, unfilled plotting paths. No raster masks or SVG clipping objects are exported.

```sh
uv run python sketch_braid_center.py --above-b
```

The actual settings are recorded in `design.json`. `comparison.png` compares the previous A-below-B drawing with this correction. `center.png` is the central detail; `canal_braid_a4.png` is the full-page render.
