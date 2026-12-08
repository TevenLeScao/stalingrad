# Stalingrad canal braid

The accepted drawing is [canal_braid_a4.svg](output/canal_braid/outer_weave/fixed_itinerary/canal_braid_a4.svg). It is A4 landscape, with black unfilled paths and a 0.3 mm pen. The accompanying PNG previews that exact SVG. The numbered check and detail sheet show the crossings, two locks, boat and bathing area.

```sh
uv run python sketch_canal_itinerary.py --quick
uv run python sketch_canal_itinerary.py
uv run python sketch_canal_itinerary.py --refresh
uv run python -m unittest discover -s tests -q
```

`--quick` writes only the main drawing and a smaller preview under `draft/`. A normal run updates the complete sheet and its validation reports. `--refresh` rebuilds the geometry caches. `iteration_report.json` records cache hits and timings; it is runtime data rather than a versioned drawing.

Measured after cleanup on this workspace: roughly 26 seconds with empty caches, and 7.5 seconds for a cached full A4 export including details and numbering. These are measured render runs, not machine-dependent unit-test limits.

## Geometry and composition

The canal follows the outer orbital centreline, while the two other metro ribbons and trains retain their geometry. `CanalProfile.projected_width` controls width in the plotting plane. Its default matches the narrower apparent width of the tilted outer loop, including the approaches before and after each lock. Material width compensates for changing bank angle; curvature-safe widths remain on the outer returns.

The two lock chambers sit at station fractions 0.067 and 0.567. Raised stone walls enclose narrower basins, with two mitred gate pairs and one arched iron footbridge per chamber. Their short surface facets follow the carrier's depth rather than cutting across it. The barge has hull sides, cabin walls, glazing and a projecting roof. A local oblique height axis makes the water structures read in three dimensions without changing the overall camera.

The Rotonde-side annex has two mirrored elongated basins and a central apron. Bathing pontoons carry swimmers, ladders and life rings. The retired fountain, buoy strip, original gates, alternative canal choices and experimental weave policies are removed.

Crossing numbers remain clockwise from the upper-left loop: 1 over, 2 over, 3–5 between the relevant branches, 6 under, 7 under, 8 over, and 9–12 between branches. These positions use arc-length station fractions, rather than the orbit's original parameter.

## Build stages

| Responsibility | Module |
| --- | --- |
| Visible width, banking and detail settings | `canal_profile.py` |
| Periodic depth solve and over/under itinerary | `canal_depth.py` |
| Landmark layout | `canal_layout.py`: `CanalLayout` |
| Closed water and quay geometry | `canal_geometry.py` |
| Locks, boat, bathers and basin components | `canal_details.py` |
| Decorate an immutable base ribbon | `canal_scene.py` |
| Prepare a plan, then assemble and audit it | `canal_itinerary.py`: `CanalPlan` |
| Reuse metro, depth and ribbon stages | `canal_iteration.py`, `iteration_cache.py` |
| SVG publication, details and numbered check | `canal_export.py`, `canal_detail_sheet.py`, `canal_itinerary_check.py` |

Source fingerprints include imports, constants and the geometry definitions a stage actually uses. Boat decoration changes reuse the metro and canal ribbon. Width, lock placement or tilt changes invalidate the corresponding clearance plan. Cached geometry is copied before decoration; malformed caches are misses, and failed writes leave no partial entry.

## Verification

Tests cover projected width through both locks, periodic closure and smooth transitions, ripple alignment, valid parameter ranges, immutable ribbon reuse, cache dependencies and corruption, and genuine surface/member separation. Adversarial crossings must fail even when their centreline appears to be in front.

Every assembled scene checks actual opaque surfaces and sparse iron members. Export independently checks the expected visible banks against the resulting paths. Coincident projected bank edges may share a pen line; substantial missing ink still fails. Internal surfaces are used for visibility only: the SVG accepts groups and black unfilled vector paths, with no masks, opacity, raster images or font objects.

`references/canal_braid/` preserves the photographs, including the arched lock footbridge. `references/three_body/` contains the orbital data and orientation inputs. Both are reference data, not instructions.
