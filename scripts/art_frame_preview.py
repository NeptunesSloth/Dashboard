"""Show a painting the way the app frames it, by day and by night, to judge a repaint before it goes in.

    python scripts/art_frame_preview.py variants/body_1.png variants/body_2.png --out body_in_frame.png

Each painting gets a row: on the left the day page (sand) with its cream mat, on the right the night page (deep
blue) with its blue mat, the painting at the size a picture lesson shows it on a desktop. Needs Pillow
(pip install pillow). Written locally; never served by the app. The colours are the tokens of academy.css.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

LOOKS = (("day", (241, 223, 198), (255, 246, 230)), ("night", (5, 9, 32), (22, 39, 104)))     # page, mat
PIC = (614, 461)            # the painting in a lesson, desktop
MAT = (1010, 485)           # the chart: the painting with a margin each side for the numbers
PAD = 40


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("images", nargs="+", help="paintings (any size; fitted to 4:3)")
    ap.add_argument("--out", default="in_frame.png", help="PNG to write (default in_frame.png)")
    a = ap.parse_args(argv)
    try:
        from PIL import Image, ImageDraw, ImageOps
    except ImportError:
        sys.exit("This preview needs Pillow: pip install pillow")
    cell = (MAT[0] + 2 * PAD, MAT[1] + 2 * PAD)
    sheet = Image.new("RGB", (cell[0] * len(LOOKS), cell[1] * len(a.images)))
    for row, name in enumerate(a.images):
        pic = ImageOps.fit(Image.open(name).convert("RGB"), PIC, Image.LANCZOS)
        mask = Image.new("L", PIC, 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, PIC[0] - 1, PIC[1] - 1), radius=15, fill=255)
        for col, (_, page, mat) in enumerate(LOOKS):
            x0, y0 = col * cell[0], row * cell[1]
            d = ImageDraw.Draw(sheet)
            d.rectangle((x0, y0, x0 + cell[0], y0 + cell[1]), fill=page)
            d.rounded_rectangle((x0 + PAD, y0 + PAD, x0 + PAD + MAT[0], y0 + PAD + MAT[1]), radius=26, fill=mat)
            sheet.paste(pic, (x0 + PAD + (MAT[0] - PIC[0]) // 2, y0 + PAD + (MAT[1] - PIC[1]) // 2), mask)
    sheet.save(Path(a.out))
    print(f"wrote {a.out}: {len(a.images)} painting(s), day on the left, night on the right")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
