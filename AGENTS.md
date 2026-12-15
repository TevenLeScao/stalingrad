# Stalingrad agent guide

## Start here

- Work from the project root containing `pyproject.toml` and `stalingrad/`. Read `README.md` and the relevant part of `DEVELOPING.md`.
- The project now contains canal/metro tracks and shared geometry/export tools. Do not restore retired city, building or tree experiments.
- Preserve existing uncommitted work. `stalingrad.svg/png` are the latest delivered drawing and are separate from generated baseline/study outputs.
- For a quick approved baseline: `uv run python -m stalingrad canal --quick`. Full sheets: `uv run python -m stalingrad canal`.
- Standalone metros: `uv run python -m stalingrad metro --draft`.
- New combinations: `uv run python -m stalingrad tracks --trajectory nc1 --tracks metro canal ribbon --no-trains --draft`.
- Use `--output output/experiments/<name>` for new work. `examples/three_loops.json` exercises the generic source API; it is a synthetic geometry example.

## Extension boundaries

- New trajectories belong in `stalingrad/trajectories.py` or a source module using its `TrajectorySource`/`SampledTrajectory` API. The CLI accepts registered names and sampled JSON paths. `python -m tools.import_trajectory` adapts TBO3 binaries.
- New track types belong in `stalingrad/tracks.py` or a style module using `build(path, number) -> list[Mesh]`. Register a factory with `register_track_type`; `scene.build_track_scene` assembles one style per body.
- Use `RibbonFrame` material axes and exact station parameters. Keep trajectory sampling, track construction and SVG export independent.
- NC.1 reference coordinates and independent timed anchors are retained by `Nc1Trajectory`. Custom sources use model (x, z) coordinates and their own shared snapshot; do not load NC.1 refinement profiles for them.
- Registrations are process-local. Add permanent factories to the registry or import their registration module before use.
- Keep metadata/settings with exported studies so a future agent can reproduce them.

## Approved drawing constraints

- `braid_design.ORIGINAL_DESIGN` is the default decorated canal. Keep locks, boat pose, metro geometry and over/under order unless the user asks to change them.
- `canal_placements.py` defines the approved profile/details/output. `canal_rules.py` defines crossings; `render_rules.py` defines plotting settings.
- Metro symmetry, matched banking and crossing-ink cleanup are opt-in studies. Keep rejected experiments from becoming defaults.
- The larger underside passage of track A remains above its smaller topside passage at the center. Check material-facing frames and the complete deck/arch shell.
- Record exact carrier stations on metro vertices. Do not recover lifting stations by nearest projected points.
- Physical floors/fascia are visibility geometry. Export black, unfilled paths; do not export filled faces or repair physical crossings with decorative masks.
- For whole-bridge occlusion, use the explicit ink policy and retain upper details. Validate complete assembly depth, including lattice openings.
- Three-way knots use `knot_junction.py`: named carrier occurrences, a total layer order and fixed depth bands. Keep the two B strands distinct, including their B/B crossing and loop connections. Interpolate connection depth between endpoint bands. Treat contacts separately from true crossings.

## Verification and caches

- Reuse metro/depth/ribbon/output caches. `--refresh` is for an intentional rebuild, not routine edits. Custom mixed-style studies build directly.
- Inspect the resulting PNG after geometry changes. Preserve a separate baseline for structural refactors.
- Run relevant tests while editing. Before finishing repository cleanup, run `uv run python -m unittest discover -s tests -q`, `uv run ruff check .` and `uv run ruff format --check .`.
- `tests/test_extensions.py` covers source/style independence. Add tests for real contracts, not artistic coefficients or implementation mirrors.
- Reference photographs and retained track drawings stay available. Old city/rotonde/tree outputs and unused generators were explicitly removed in the 2026-12-15 cleanup.
- Source, tests, references and final artifacts are retained; runtime caches and experiment previews are ignored. Do not commit unless requested.
- The GitHub repository is `TevenLeScao/stalingrad`, with this project at its root. If working inside a larger local art repository, stage and publish only the Stalingrad subtree; do not push unrelated art projects.
