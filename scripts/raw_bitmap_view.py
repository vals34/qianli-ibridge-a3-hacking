#!/usr/bin/env python3
"""Raw 1 bpp bitmap viewer for exploring a region of a Tail-QL firmware image.

Usage:
  raw_bitmap_view.py FW.bin START END BPR ROWS OUT.png [COLS] [--base 0xE000]

START and END are flash addresses. File offsets are computed as (addr - base).
The default base is 0xE000, which matches an official application-only .bin.
"""
import argparse
import sys

from PIL import Image


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("fw", help="path to a firmware image you own")
    ap.add_argument("start", type=lambda s: int(s, 0), help="start flash address")
    ap.add_argument("end", type=lambda s: int(s, 0), help="end flash address (exclusive)")
    ap.add_argument("bpr", type=int, help="bytes per row")
    ap.add_argument("rows", type=int, help="rows per glyph / cell")
    ap.add_argument("out", help="output PNG path")
    ap.add_argument("cols", nargs="?", type=int, default=32, help="glyphs per sheet row")
    ap.add_argument("--base", type=lambda s: int(s, 0), default=0xE000,
                    help="load address of file offset 0 (default: 0xE000)")
    a = ap.parse_args()
    if a.end <= a.start or a.bpr <= 0 or a.rows <= 0:
        sys.exit("invalid range or geometry")
    data = open(a.fw, "rb").read()
    start, end = a.start - a.base, a.end - a.base
    if start < 0 or end > len(data):
        sys.exit("range is outside the image for the given --base")
    cell = a.bpr * a.rows
    n = (end - start) // cell
    if n <= 0:
        sys.exit("range is smaller than one cell")
    width_px = a.bpr * 8
    gw, gh = width_px + 2, a.rows + 2
    img = Image.new("L", (a.cols * gw, ((n + a.cols - 1) // a.cols) * gh), 128)
    for g in range(n):
        o = start + g * cell
        for r in range(a.rows):
            for b in range(a.bpr):
                v = data[o + r * a.bpr + b]
                for k in range(8):
                    img.putpixel(
                        ((g % a.cols) * gw + b * 8 + k, (g // a.cols) * gh + r),
                        0 if v & (0x80 >> k) else 255,
                    )
    img.resize((img.width * 3, img.height * 3), Image.NEAREST).save(a.out)
    print(f"wrote {a.out} ({n} cells)")


if __name__ == "__main__":
    main()
