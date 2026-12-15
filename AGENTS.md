# Stalingrad

- Work from the project root containing `pyproject.toml`. Read `README.md` and `DEVELOPING.md`.
- **Front-A is the only baseline.** Run `uv run python -m stalingrad`; `--quick` writes a disposable preview and `--refresh` rebuilds tracked inputs.
- Canonical files are `output/front_a.svg` and `output/front_a_plot.svg`. Keep the output folder to these, its PNG and the design/audit JSON files.
- Edit `settings.BASELINE`, `front_a.py` or the specific geometry module. Do not restore old presets, alternate CLIs, galleries or duplicate artifact directories.
- Preserve locks, boat pose, metro geometry and the named over/under order unless the user asks to change them.
- Use material-facing frames and exact per-vertex carrier stations. Do not recover lift stations from nearest projected points.
- Keep all ten front-A strand identities and their total order. The two B strands and their B/B crossing remain distinct; loop connections interpolate endpoint bands. Shared endpoints are contacts.
- Whole-bridge visibility uses the complete deck/arch assembly, exact assembly outlines, both arch rows and zero added margin. Retain upper details and hide lower assemblies through lattice openings.
- Floors/fascia are visibility geometry. Export only black unfilled paths; do not use decorative masks to repair a physical crossing.
- Caches are disposable. Rebuild with an empty `.cache/`; never require frozen local snapshot pickles. Keep temporary work in `.cache/`.
- Inspect the PNG after geometry changes. Run `uv run python -m unittest discover -s tests -q`, `uv run ruff check .` and `uv run ruff format --check .` before finishing structural work.
- GitHub is `TevenLeScao/stalingrad`, with this project at its root. In a larger local art repository, stage/publish only the Stalingrad subtree and preserve unrelated local edits.
