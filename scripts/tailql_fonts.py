#!/usr/bin/env python3
"""Extract / decode / re-encode the bitmap fonts of QIANLI iBridge A3 "Tail-QL" firmware.

Format (confirmed by the draw routines at 0x1610c..0x166dc, see REPORT.md):
  * 1 bpp, row-major ("逐行式"), MSB = leftmost pixel, 1 = foreground ("阴码/顺向").
  * Each row is padded to whole bytes: bytes_per_row = ceil(w/8)
    (6x12 -> 1 B/row, 12x24 -> 2 B/row of which the low 4 bits of byte 2 are unused).
  * ASCII fonts: glyph = table + (ch - first) * h * bpr, no width table (monospace).
  * CJK fonts: array of records {u8 gb2312[2]; u8 bitmap[h*bpr]} searched linearly.
  * No compression. The drawer sets an LCD window (0x2A/0x2B/0x2C, ST7789-like)
    and streams one RGB565 pixel per bit (fg/bg).
Usage: tailql_fonts.py FW.bin OUTDIR [--base 0xE000]
"""
import sys, json, argparse
from PIL import Image, ImageDraw

# name, address, kind, w, h, count, first_char (ascii) / None (cjk)
FONTS = [
    ("ascii_8x16",  0x2048A, "ascii", 8, 16, 96, 0x20),   # FUN_00016244 (size 16)
    ("ascii_6x12",  0x20A8A, "ascii", 6, 12, 95, 0x20),   # FUN_000161bc (size 12)
    ("ascii_12x24", 0x20EFE, "ascii", 12, 24, 95, 0x20),  # FUN_0001610c (size 24)
    ("cjk_12x12",   0x220CE, "cjk", 12, 12, 9, None),     # FUN_000162c8
    ("cjk_16x16",   0x221B8, "cjk", 16, 16, 70, None),    # FUN_000163d4
    ("cjk_24x24",   0x22B04, "cjk", 24, 24, 54, None),    # FUN_00016490
    ("digits_24x48",0x23AA0, "ascii", 24, 48, 12, 0x2E),  # FUN_00016654 (size 48), '.' '/' 0-9
]

def bpr(w): return (w + 7) // 8

def decode_glyph(buf, w, h):
    b = bpr(w)
    return [[(buf[r*b + x//8] >> (7 - x % 8)) & 1 for x in range(w)] for r in range(h)]

def encode_glyph(px, w, h):
    """Inverse of decode_glyph: list of rows of 0/1 -> bytes (for patching)."""
    b = bpr(w); out = bytearray(h*b)
    for r in range(h):
        for x in range(w):
            if px[r][x]: out[r*b + x//8] |= 0x80 >> (x % 8)
    return bytes(out)

def iter_font(fw, base, f):
    name, addr, kind, w, h, n, first = f
    o = addr - base; gsz = h*bpr(w)
    for i in range(n):
        if kind == "ascii":
            yield chr(first + i), decode_glyph(fw[o+i*gsz:o+(i+1)*gsz], w, h), addr + i*gsz
        else:
            rec = o + i*(gsz+2)
            code = fw[rec:rec+2]
            try: ch = code.decode("gb2312")
            except Exception: ch = "?"
            yield ch, decode_glyph(fw[rec+2:rec+2+gsz], w, h), addr + i*(gsz+2)

def sheet(glyphs, w, h, path, scale=4, cols=16):
    cw, ch_ = max(w*scale + 6, 48), h*scale + 22
    rows = (len(glyphs) + cols - 1)//cols
    img = Image.new("RGB", (cols*cw + 4, rows*ch_ + 4), (40, 40, 40)); d = ImageDraw.Draw(img)
    for i, (c, px, addr) in enumerate(glyphs):
        x0, y0 = 4 + (i % cols)*cw, 4 + (i//cols)*ch_
        d.rectangle([x0-1, y0-1, x0+w*scale, y0+h*scale], fill=(0, 0, 60))
        for y in range(h):
            for x in range(w):
                if px[y][x]: d.rectangle([x0+x*scale, y0+y*scale, x0+(x+1)*scale-1, y0+(y+1)*scale-1], fill=(255, 255, 255))
        lab = (c if c.isascii() and c.isprintable() else "") + f" {addr:05X}"
        d.text((x0, y0 + h*scale + 3), lab, fill=(255, 200, 0))
    img.save(path)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("fw"); ap.add_argument("out")
    ap.add_argument("--base", type=lambda s: int(s, 0), default=0xE000); a = ap.parse_args()
    import os; os.makedirs(a.out, exist_ok=True)
    fw = open(a.fw, "rb").read(); meta = {}
    for f in FONTS:
        g = list(iter_font(fw, a.base, f)); name, addr, kind, w, h, n, first = f
        sheet(g, w, h, f"{a.out}/{name}.png", scale=4 if h <= 24 else 2)
        meta[name] = dict(addr=hex(addr), kind=kind, w=w, h=h, count=n, bytes_per_row=bpr(w),
                          chars="".join(c for c, _, _ in g))
        # round-trip check
        assert all(encode_glyph(px, w, h) == fw[ad-a.base+(2 if kind=="cjk" else 0):][:h*bpr(w)] for _, px, ad in g)
    json.dump(meta, open(f"{a.out}/fonts.json", "w"), ensure_ascii=False, indent=1)
    print("ok:", ", ".join(meta))

if __name__ == "__main__": main()
