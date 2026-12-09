# Canal rendering performance

Measured on this workspace on 2026-12-09, using the current four-turn profile,
the enlarged moored boat, both locks and a 2200-pixel preview. Timings measure
the code pipeline; machine load affects them.

| Run | Time |
| --- | ---: |
| First full export after the source/cache-key cleanup | 19.92 s |
| Verified full export, reusing metro/depth/ribbon but rebuilding the scene and SVG | 11.46 s |
| Exact repeat with validated scene and export bundles | 0.77 s |
| Outside-boat size edit: rebuild and geometry checks only, no SVG export | 4.59 s |
| First main-only quick export from cached geometry | 6.01 s |
| Full test suite: 134 tests | 33.76 s |

The verified export spends about 4.94 s preparing and checking the scene,
3.51 s on SVG visibility and path cleanup, 1.52 s independently checking visible
banks, and the remaining time on reports, previews, derived sheets and publication.
An exact repeat reuses the validated scene and checksum-verified export bundle.
A new geometric edit still needs its affected build and visibility stages.

## Cache boundaries

- Metro geometry depends on the metro model, options and reference inputs.
- Depth and the undecorated canal depend on carrier geometry, lock placement,
  clearance settings and in-water boat dimensions and location.
- An outside boat's pose helper is separate from the landmark layout definitions.
  Its size, station and pose edits reuse the metro, solved depth and base ribbon.
  All detail parameters and pose source still invalidate the decorated scene.
- Scene caches contain successfully audited assemblies. Geometry is copied before
  decoration; corrupt cache entries are misses.
- Export keys include actual primitive coordinates, normals, facing data, camera,
  page, pen and implementation. Output bundles verify checksums before reuse.

Frame calculations are memoized, and changing depth clears the memo. Transient
frame memos are omitted from saved caches. Path cleanup resolves compatible
endpoints once and builds complete non-cyclic chains. Crops use a spatial index.
These changes keep the original drawing geometry rather than reducing its detail.

The accepted SVG and PNG are byte-for-byte identical before and after this final
cleanup. The measured outside-boat edit hits the metro, depth and ribbon caches
and rebuilds the decorated scene, so its new geometry is still checked.

## Daily workflow

```sh
uv run python sketch_canal_itinerary.py --quick
uv run python sketch_canal_itinerary.py
uv run python benchmark_canal.py
```

Make one focused change, inspect a main preview, then export the full sheets once
the design settles. Run scoped tests during edits and the full suite for a final
structural cleanup. `--refresh` intentionally rebuilds geometry; routine edits
invalidate their own cache stages automatically.

The current profile and details live together in `canal_placements.py`. The main
CLI and benchmark use those same settings. The benchmark writes per-stage data
under `.cache/canal-benchmark/final/`; drawing runs write `iteration_report.json`.
Both are runtime data and stay out of Git.
