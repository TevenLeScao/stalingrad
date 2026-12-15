"""Show the two clean studies and their previous central crossings."""

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output/braid_symmetry_clean"
font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 30)
small = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 22)
clean_sheet = Image.new("RGB", (1880, 830), "white")
before_after = Image.new("RGB", (1880, 1630), "white")
for column, key in enumerate(("point-02", "axis-02")):
    x = 25 + column * 935
    for row, folder in enumerate(("braid_symmetry", "braid_symmetry_clean")):
        directory = ROOT / "output" / folder / key
        source = Image.open(directory / "canal_braid_a4.png").convert("RGB")
        fit = json.loads((directory / "plot_statistics.json").read_text())["projection"]
        factor = source.width / 297

        def page(xx, z):
            return (
                (xx * fit["scale"] + fit["offset_x"]) * factor,
                (-z * fit["scale"] + fit["offset_y"]) * factor,
            )

        a = page(-35, 27)
        b = page(35, -27)
        crop = source.crop((*a, *b)).resize((900, 695), Image.Resampling.LANCZOS)
        d = ImageDraw.Draw(before_after)
        top = 15 + row * 810
        d.text(
            (x, top),
            key.upper() + (" / BEFORE" if row == 0 else " / CLEAN"),
            font=font,
            fill="black",
        )
        before_after.paste(crop, (x, top + 80))
        if row == 1:
            crop.save(OUT / key / "center.png")
            d = ImageDraw.Draw(clean_sheet)
            d.text((x, 15), key.upper() + " / CLEAN", font=font, fill="black")
            d.text(
                (x, 60),
                "A underside above topside at center · A/B: 8 over / 8 under",
                font=small,
                fill="#444",
            )
            clean_sheet.paste(crop, (x, 110))
clean_sheet.save(OUT / "comparison.png")
before_after.save(OUT / "before_after.png")
(OUT / "index.html").write_text(
    """<!doctype html><meta charset="utf-8"><title>Clean Stalingrad braid</title><style>body{font:18px system-ui;margin:32px;background:#f4f2ef;color:#222}main{display:grid;grid-template-columns:1fr 1fr;gap:24px}article{padding:20px;background:white}img{width:100%}a{color:#14647c}h1{font-weight:500}@media(max-width:900px){main{grid-template-columns:1fr}}</style><h1>Stalingrad / Point 02 and Axis 02, clean</h1><p>The large underside passage of A stays above its smaller topside passage at the center. Both studies keep eight A-over-B and eight A-under-B crossings. Rear lines stop at the actual foreground deck with a small clearance; local braces and short detail fragments are reduced.</p><main>"""
    + "".join(
        f'<article><h2>{key.upper()}</h2><a href="{key}/canal_braid_a4.svg"><img src="{key}/canal_braid_a4.png"></a><p><a href="{key}/canal_braid_a4.svg">Plotting SVG</a> · <a href="{key}/center.png">Center detail</a></p></article>'
        for key in ("point-02", "axis-02")
    )
    + """</main><p><a href="before_after.png">Before / after central crossings</a></p>"""
)
print(OUT / "comparison.png")
