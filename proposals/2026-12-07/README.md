# Five directions for the metro braid

These are composition proposals, based on a saved snapshot of the current
`output/three_body/three_body_metro_a4.svg`. They use sparse architectural
silhouettes to show placement and composition at a 0.3 mm pen width. They are
generated with the shared plotting utilities; their composition inputs remain
frozen so the variants can be compared consistently.

1. **Islands in the loops:** the Rotonde and fountain occupy the upper-left
   return, surrounded by a few trees. A small grove balances the lower-right
   return. The braid's voids become fragments of the square.
2. **A canal strand:** one circuit becomes the basin and canal, with parallel
   bank contours, interrupted water lines and quay rectangles. A boat replaces
   that circuit's train. Quiet water strokes contrast with the iron lattice.
3. **The city at the edges:** architectural and landscape fragments occupy the
   upper-right and lower-left margins. The braid remains intact. A final version
   should crop and connect the fragments more strongly so they become a
   surrounding place rather than an ornamental border.
4. **Stone metamorphosis:** the metro changes architectural language along its
   upper return. Truss bays become rounded openings, shafts and Tuscan capitals,
   and a fronton emerges from the curve. The Rotonde's architecture becomes part
   of the viaduct itself.
5. **Rotondes in opposite corners:** a smaller courtyard cutaway at lower left
   balances the complete exterior at upper right. The braid passes in front of
   both, with transparent loop interiors and a constant printed clearance.
   The accepted drawing and reusable pipeline are documented in
   [ROTONDES.md](../../ROTONDES.md), and exported to `output/rotondes/`.

Each numbered SVG is A4 landscape, with black, unfilled paths only. PNGs are
previews of those exact files. The proposal generator operates on the saved
snapshot and writes only here:

```sh
cd /Users/teven/art/Stalingrad
uv run python proposals/2026-12-07/generate.py
```

The rail/canal crossings and new architecture are schematic placement studies;
the selected direction should next be integrated with the shared 3D scene and
its depth/occlusion conventions. `source-record.json` identifies the snapshot.

The foundation refactor and these studies now share the font, SVG path reader,
geometric line clipping and PNG preview implementation. Their metro snapshot
matches the current approved render exactly. The composition geometry remains
in this generator so the Rotonde and water studies can keep evolving without
changing the default metro scene.
