"""Render the original v1 fixtures and a local manifest of the exact PDF bytes."""

import argparse
import json
from hashlib import sha256
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parents[1]


def render(record: dict, path: Path) -> None:
    pdf = Canvas(str(path), pagesize=(612, 792), invariant=1, pageCompression=0)
    pdf.setTitle(record["title"])
    pdf.setAuthor("Synthetic fixture")
    pdf.setFillColorRGB(0.1, 0.25, 0.5)
    pdf.setFont("Helvetica-Bold", 22)
    pdf.drawString(48, 710, record["title"])
    pdf.setFont("Helvetica", 12)
    pdf.drawString(48, 668, record["text"])
    pdf.showPage()

    for i, row in enumerate(record["table"]):
        pdf.setFont("Helvetica-Bold" if i == 0 else "Helvetica", 14)
        for j, cell in enumerate(row):
            x, y = 48 + 210 * j, 690 - 40 * i
            pdf.rect(x, y, 210, 40)
            pdf.drawString(x + 10, y + 13, cell)
    pdf.showPage()

    # A raster-only page with no hidden text layer.
    image = Image.new("RGB", (600, 400), "white")
    draw = ImageDraw.Draw(image)
    for i, height in enumerate(record["bars"]):
        x = 70 + i * 180
        draw.rectangle((x, 360 - 80 * height, x + 100, 360), fill="#2753cf")
    draw.line((30, 360, 570, 360), fill="#14213b", width=4)
    pdf.drawImage(ImageReader(image), 66, 320, width=480, height=320)
    pdf.showPage()
    pdf.save()


def visual_fixture(path: Path) -> None:
    """Separate unscored raster text and diagram checks outside frozen v1."""
    pdf = Canvas(str(path), pagesize=(600, 400), invariant=1)
    for diagram in (False, True):
        image = Image.new("RGB", (900, 600), "white")
        draw = ImageDraw.Draw(image)
        font = ImageFont.load_default(size=38)
        if diagram:
            for x, label in [(30, "Sensor"), (340, "Buffer"), (650, "Archive")]:
                draw.rectangle((x, 230, x + 210, 350), outline="navy", width=4)
                draw.text((x + 20, 260), label, fill="black", font=font)
            for x in (240, 550):
                draw.line((x, 290, x + 90, 290), fill="black", width=5)
                draw.polygon([(x + 98, 290), (x + 78, 280), (x + 78, 300)], fill="black")
        else:
            draw.text((54, 160), "Delta recorder", fill="navy", font=font)
            draw.text((54, 250), "The archive code is RIVER.", fill="black", font=font)
        pdf.drawImage(ImageReader(image), 0, 0, 600, 400)
        pdf.showPage()
    pdf.save()


def build(output: Path) -> None:
    records = json.loads((ROOT / "benchmark/v1/corpus.json").read_text(encoding="utf-8"))
    output.mkdir(parents=True, exist_ok=True)
    manifest = []
    for record in records:
        path = output / f"{record['key']}.pdf"
        render(record, path)
        manifest.append(
            {
                "key": record["key"],
                "file": path.name,
                "sha256": sha256(path.read_bytes()).hexdigest(),
                "split": record["split"],
                "language": record["language"],
            }
        )
    (output / "manifest.json").write_text(
        json.dumps({"corpus": "v1", "documents": manifest}, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "data/synthetic-v1")
    args = parser.parse_args()
    build(args.output)
    visual_fixture(args.output / "delta-smoke.pdf")
