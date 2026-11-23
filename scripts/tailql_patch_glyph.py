#!/usr/bin/env python3
"""Replace one glyph in Tail-QL firmware with a PNG (any size; it is thresholded and resized to the font cell).
Writes a NEW file; never touches the original and never flashes anything.
  tailql_patch_glyph.py IN.bin OUT.bin FONT CHAR glyph.png
  FONT in: ascii_8x16 ascii_6x12 ascii_12x24 digits_24x48 cjk_12x12 cjk_16x16 cjk_24x24
  CHAR: the character (ASCII or a CJK char already present in the table).
Note: the image has no checksum of its own (frames use a per-frame XOR BCC), see REPORT.md."""
import sys
from PIL import Image
sys.path.insert(0, __import__("os").path.dirname(__file__))
from tailql_fonts import FONTS, encode_glyph, bpr
BASE = 0xE000
fin, fout, fname, ch, png = sys.argv[1:6]
fw = bytearray(open(fin, "rb").read())
f = next(x for x in FONTS if x[0] == fname); _, addr, kind, w, h, n, first = f
gsz = h * bpr(w)
if kind == "ascii":
    i = ord(ch) - first; assert 0 <= i < n, "char not in font"; off = addr - BASE + i * gsz
else:
    code = ch.encode("gb2312")
    for i in range(n):
        rec = addr - BASE + i * (gsz + 2)
        if fw[rec:rec+2] == code: off = rec + 2; break
    else: sys.exit("CJK char not present in table (table size is fixed by the code's loop bound)")
im = Image.open(png).convert("L").resize((w, h))
px = [[1 if im.getpixel((x, y)) > 127 else 0 for x in range(w)] for y in range(h)]
fw[off:off+gsz] = encode_glyph(px, w, h)
open(fout, "wb").write(fw); print(f"patched {fname} '{ch}' at 0x{off+BASE:05X} ({gsz} bytes) -> {fout}")
