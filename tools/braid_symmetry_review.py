"""Assemble a readable comparison of the six native plotting studies."""

import html
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output/braid_symmetry"
variants = json.loads((OUT / "variants.json").read_text())
font_path = "/System/Library/Fonts/Supplemental/Arial.ttf"
font = ImageFont.truetype(font_path, 26)
small = ImageFont.truetype(font_path, 21)
sheet = Image.new("RGB", (1860, 1190), "white")
draw = ImageDraw.Draw(sheet)
draw.text((25, 15), "STALINGRAD / SIX BALANCED A–B WEAVES", font=font, fill="black")
draw.text(
    (25, 55),
    "Top: point symmetry, opposite orders. Bottom: normal-axis symmetry, same orders. A: 8 over / 8 under.",
    font=small,
    fill="#555",
)
labels = ["Fewest changes", "Most alternating", "Different rhythm"]
cards = []
for i, row in enumerate(variants):
    directory = OUT / row["key"]
    source = Image.open(directory / "canal_braid_a4.png").convert("RGB")
    stats = json.loads((directory / "plot_statistics.json").read_text())
    fit = stats["projection"]
    factor = source.width / 297

    def page(x, z):
        return (
            (x * fit["scale"] + fit["offset_x"]) * factor,
            (-z * fit["scale"] + fit["offset_y"]) * factor,
        )

    x0, y0 = page(-35, 27)
    x1, y1 = page(35, -27)
    crop = source.crop((int(x0), int(y0), int(x1), int(y1)))
    crop.thumbnail((590, 460), Image.Resampling.LANCZOS)
    x = 25 + i % 3 * 615
    y = 110 + i // 3 * 530
    draw.text((x, y), row["key"].upper() + " / " + labels[i % 3], font=font, fill="black")
    draw.text(
        (x, y + 36),
        f"{row['changes_from_original']} A/B order changes; 8 over / 8 under",
        font=small,
        fill="#555",
    )
    sheet.paste(crop, (x + (590 - crop.width) // 2, y + 75))
    cards.append(
        f'<article><h2>{html.escape(row["key"].upper())} · {labels[i % 3]}</h2><p>{row["changes_from_original"]} changed intersections · A over B 8/16</p><a href="{row["key"]}/canal_braid_a4.svg"><img src="{row["key"]}/canal_braid_a4.png"></a><a href="{row["key"]}/canal_braid_a4.svg">Open plotting SVG</a> · <a href="{row["key"]}/braid_symmetry_report.json">Crossing audit</a></article>'
    )
sheet.save(OUT / "comparison.png")
# Before/after uses the complete drawing in the second alternating study.
base = ROOT / "output/canal_braid/twist_placements/04-outer-and-central"
images = []
for directory in (base, OUT / "point-02"):
    source = Image.open(directory / "canal_braid_a4.png").convert("RGB")
    fit = json.loads((directory / "plot_statistics.json").read_text())["projection"]
    factor = source.width / 297

    def page(x, z):
        return (
            (x * fit["scale"] + fit["offset_x"]) * factor,
            (-z * fit["scale"] + fit["offset_y"]) * factor,
        )

    x0, y0 = page(-20, 8)
    x1, y1 = page(24, -19)
    crop = source.crop((int(x0), int(y0), int(x1), int(y1)))
    crop = crop.resize((780, 480), Image.Resampling.LANCZOS)
    images.append(crop)
before_after = Image.new("RGB", (1640, 590), "white")
d = ImageDraw.Draw(before_after)
for i, (crop, label) in enumerate(zip(images, ("CURRENT B SECTION", "MATCHED B BANK / POINT 02"))):
    d.text((25 + i * 820, 20), label, font=font, fill="black")
    before_after.paste(crop, (25 + i * 820, 65))
before_after.save(OUT / "b_section_before_after.png")
(OUT / "index.html").write_text(
    """<!doctype html><html><meta charset="utf-8"><title>Stalingrad braid symmetry studies</title><style>body{font:17px system-ui;background:#f2f0ec;margin:36px;color:#222}h1{font-weight:500}header{max-width:1000px}section{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:24px}article{background:white;padding:18px}h2{font-size:19px}img{width:100%}a{color:#165f7c}p{line-height:1.5}@media(max-width:1000px){section{grid-template-columns:1fr}}</style><header><h1>Stalingrad / six balanced A–B weaves</h1><p>Point: paired opposite intersections reverse A/B depth order. Normal axis perpendicular to the page: paired intersections keep A/B depth order. Every study gives A eight overpasses and eight underpasses.</p><p>B’s lower center bank matches its upper counterpart. The canal’s central depth follows the changed metro layers; the approved locks, boat, outer metro supports and trains remain in place. These rules concern A/B intersections, with paired metro self-crossings following the same rule and the fixed central self-crossing retained. The traced centerline positions retain their small original symmetry residual.</p><p>Click an image to open its native black-path plotting SVG.</p></header><h2>Point symmetry</h2><section>"""
    + "".join(cards[:3])
    + """</section><h2>Normal-axis symmetry</h2><section>"""
    + "".join(cards[3:])
    + """</section></html>"""
)
print(OUT / "comparison.png")
