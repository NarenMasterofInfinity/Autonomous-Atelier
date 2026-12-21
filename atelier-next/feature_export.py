"""Prepare a studio Photo feature browser PDF for reading and trimming (requires PyMuPDF)."""

import sys
from pathlib import Path
import fitz

MM = 72 / 25.4


def export(source, destination):
    prefix = Path(destination)
    with fitz.open(source) as src:
        if (
            len(src) < 4
            or len(src) % 2
            or any(
                abs(p.rect.width / MM - 156) > 0.5
                or abs(p.rect.height / MM - 206) > 0.5
                for p in src
            )
        ):
            raise ValueError(
                "Expected cover, facing pages and back cover printed at 156 × 206 mm."
            )
        for width, height, bleed in [(150, 200, 3), (105, 140, 2.1)]:
            with fitz.open() as out:
                for i in range(len(src)):
                    page = out.new_page(
                        width=(width + 2 * bleed) * MM, height=(height + 2 * bleed) * MM
                    )
                    page.show_pdf_page(page.rect, src, i, keep_proportion=False)
                    page.set_trimbox(
                        fitz.Rect(
                            bleed * MM,
                            bleed * MM,
                            (width + bleed) * MM,
                            (height + bleed) * MM,
                        )
                    )
                    page.set_bleedbox(page.rect)
                out.save(f"{prefix}-{width}x{height}.pdf", garbage=4, deflate=True)
        with fitz.open() as out:
            for start in [0, *range(1, len(src) - 1, 2), len(src) - 1]:
                n = 1 if start in (0, len(src) - 1) else 2
                page = out.new_page(width=150 * n * MM, height=200 * MM)
                for j in range(n):
                    rect = src[start + j].rect
                    dx = 3 * rect.width / 156
                    dy = 3 * rect.height / 206
                    page.show_pdf_page(
                        fitz.Rect(j * 150 * MM, 0, (j + 1) * 150 * MM, 200 * MM),
                        src,
                        start + j,
                        clip=rect + (dx, dy, -dx, -dy),
                        keep_proportion=False,
                    )
            out.save(f"{prefix}.pdf", garbage=4, deflate=True)


if __name__ == "__main__":
    export(*sys.argv[1:])
