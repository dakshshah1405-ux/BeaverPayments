"""Render a PDF into contact sheets (12 pages per image) for quick visual review."""
import sys

import pymupdf as fitz

pdf, out = sys.argv[1], sys.argv[2]
d = fitz.open(pdf)
n, per, cols = len(d), 12, 4
for s in range(0, n, per):
    sheet = fitz.open()
    pg = sheet.new_page(width=cols * 300, height=3 * 424)
    for k, i in enumerate(range(s, min(n, s + per))):
        r = d[i].rect
        sc = min(295 / r.width, 420 / r.height)
        x, y = (k % cols) * 300, (k // cols) * 424
        box = fitz.Rect(x, y, x + r.width * sc, y + r.height * sc)
        pg.show_pdf_page(box, d, i)
        pg.draw_rect(box, color=(0.6, 0.6, 0.6), width=0.5)
        pg.insert_text((x + 4, y + 12), str(i + 1), fontsize=10, color=(1, 0, 0))
    pg.get_pixmap(dpi=110).save(f"{out}/sheet{s // per + 1}.png")
print("sheets:", (n + per - 1) // per, "->", out)
