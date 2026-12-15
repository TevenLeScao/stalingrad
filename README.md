# Stalingrad

Vector art made from three closed trajectories carrying elevated metro tracks and canals. The project contains the track work, its geometry and plotting tools. The old city scene, building/tree studies and their generators and outputs have been removed.

Run commands from this directory with Python 3.11+ and `uv`. `uv sync` installs NumPy and Shapely. Install `librsvg` (`brew install librsvg`) for optional PNG previews; SVG export works without it.

```sh
uv run python -m stalingrad --help
uv run python -m stalingrad canal --quick
uv run python -m stalingrad canal
uv run python -m stalingrad metro --draft
uv run python -m stalingrad tracks --tracks metro canal ribbon --no-trains --draft
```

The original `sketch_canal_itinerary.py` and `sketch_three_body_metro.py` commands remain supported. Each command has `--help`.

## Drawings

- `stalingrad.svg` and `stalingrad.png` are the latest delivered artwork. They are preserved separately from generated study outputs.
- The approved baseline canal is [canal_braid_a4.svg](output/canal_braid/twist_placements/04-outer-and-central/canal_braid_a4.svg). `canal` renders `braid_design.ORIGINAL_DESIGN`, with the current locks, boat and original metro geometry. A quick run writes to its `draft/` subdirectory; a full run also writes audit/detail sheets and an optimized plotting SVG.
- The front-A study with extra supports is in `output/braid_center/front-a-no-margins-more-pillars/`. Regenerate with `uv run python sketch_braid_front.py --no-margins --more-pillars`.
- Standalone metro output is in `output/three_body/`. `metro --trajectory path/to/orbit.json` selects another trajectory.
- New combinations use `tracks --trajectory ... --tracks TYPE TYPE TYPE`. Types are `metro`, `canal` and `ribbon`; defaults are `metro canal metro`. Output goes to `output/experiments/tracks/`, or a directory chosen with `--output`.

## Extend the project

Trajectory sources and track styles are independent:

```python
from stalingrad.scene import build_track_scene
from stalingrad.tracks import CanalTrack, MetroTrack, PlainRibbonTrack
from stalingrad.trajectories import load_trajectory
from stalingrad.metro_export import export_scene

scene = build_track_scene(
    load_trajectory("nc1"),
    (MetroTrack(trains=False), CanalTrack(), PlainRibbonTrack()),
)
export_scene(scene, "output/experiments/mixed", name="mixed_tracks")
```

[DEVELOPING.md](DEVELOPING.md) explains how to add a trajectory from sampled JSON, a TBO3 binary or a Python source, and how to register a new track type. [AGENTS.md](AGENTS.md) gives future agents the commands, module map and drawing constraints.

```sh
uv run python -m stalingrad tracks --trajectory examples/three_loops.json --tracks metro canal ribbon --no-trains
uv run python -m unittest discover -s tests -q
uv run ruff check .
uv run ruff format --check .
```

`examples/three_loops.json` is a synthetic geometry example for the extension API. Physical orbit data is supplied separately; the drawing's depth lift is artistic.

## Reference and specialist tools

The original source photographs remain in `references/reference_*.png`. Orbit data, accepted canal references and metro references are in `references/three_body/`, `references/canal_braid/` and `references/metro_loop/`.

- [CANAL_BRAID.md](CANAL_BRAID.md): decorated canal, crossings and locks.
- [THREE_BODY_METRO.md](THREE_BODY_METRO.md): NC.1 anchors, frame transport, trains and pillars.
- [METRO_LOOP.md](METRO_LOOP.md): retained Möbius/figure-eight track study.
- [PERFORMANCE.md](PERFORMANCE.md): cache boundaries and historical timings.
- `sketch_braid_center.py`, `sketch_braid_symmetry.py`, `sketch_canal_placements.py`: explicit track studies.
- `tools/`: SVG reviews and trajectory import; `benchmark_canal.py`: current composition timings.

Exported plotting artwork consists of black, unfilled vector paths. Physical surfaces stay inside the geometry model for hidden-line removal.
