# Stalingrad

**Front-A is the single baseline:** exact assembly outlines, both arch rows and five extra pillar pairs. It is an A4 landscape drawing for a 0.3 mm pen.

![Front-A baseline](output/front_a.png)

Run from this directory with Python 3.11+ and `uv`:

```sh
uv sync
uv run python -m stalingrad
uv run python -m stalingrad --quick
uv run python -m stalingrad --refresh
```

`front_a` is an optional alias: `uv run python -m stalingrad front_a`. The default command writes to `output/`. A quick run keeps the same geometry and puts a smaller preview in `.cache/front_a/preview/`. `--output` chooses another directory. `--no-preview` skips PNG generation. PNG previews use `rsvg-convert` (`brew install librsvg` on macOS).

| File | Purpose |
| --- | --- |
| `output/front_a.svg` | Named drawing layers |
| `output/front_a_plot.svg` | Joined, ordered paths for the pen plotter |
| `output/front_a.png` | Preview of the drawing SVG |
| `output/design.json` | Actual baseline settings |
| `output/report.json` | Geometry, crossing, visibility and plotting checks |

The drawing rebuilds from tracked orbit data. Caches are optional and disposable. Historical generators, alternate compositions, galleries and duplicate drawings have been removed; Git history retains them.

[DEVELOPING.md](DEVELOPING.md) maps the build path and shows how to edit the baseline. [AGENTS.md](AGENTS.md) gives future agents the working rules.

```sh
uv run python -m unittest discover -s tests -q
uv run ruff check .
uv run ruff format --check .
```
