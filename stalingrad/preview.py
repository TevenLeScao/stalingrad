"""Optional white-paper previews of the exact exported SVG."""

import shutil
import subprocess
from pathlib import Path


def render_preview(svg: Path, width: int = 2000) -> Path | None:
    executable = shutil.which("rsvg-convert")
    if not executable:
        print("PNG preview skipped: rsvg-convert is not installed. SVGs are ready.")
        return None
    png = svg.with_suffix(".png")
    subprocess.run(
        [executable, "-b", "white", "-w", str(width), "-o", str(png), str(svg)], check=True
    )
    return png
