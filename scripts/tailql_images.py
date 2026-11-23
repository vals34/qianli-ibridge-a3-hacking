#!/usr/bin/env python3
"""Extract RGB565 images drawn by FUN_00016568 (x, y, w, h, ptr) from Tail-QL firmware.
Pixels: row-major, 2 bytes/pixel, BIG-endian RGB565 (byte sent to LCD first = high byte), no header, no compression.
Usage: tailql_images.py FW.bin OUTDIR"""
import sys, os
from PIL import Image
BASE = 0xE000
IMAGES = [  # (addr, w, h, caller)
    (0x24160, 70, 230, "FUN_00019140"), (0x2BF28, 63, 233, "FUN_0001c528"), (0x33EF0, 160, 30, "FUN_00019058"),
    (0x331D6, 12, 14, "FUN_000193bc"), (0x33326, 19, 19, "FUN_00019b04"), (0x335F8, 18, 18, "FUN_00019b04"),
    (0x33880, 17, 20, "FUN_00019b04"), (0x33B28, 22, 22, "FUN_00019b04"),
]
def rgb565(hi, lo):
    v = hi << 8 | lo; return ((v >> 11 & 31) * 255 // 31, (v >> 5 & 63) * 255 // 63, (v & 31) * 255 // 31)
fw = open(sys.argv[1], "rb").read(); out = sys.argv[2]; os.makedirs(out, exist_ok=True)
for a, w, h, c in IMAGES:
    o = a - BASE; im = Image.new("RGB", (w, h))
    im.putdata([rgb565(fw[o+2*i], fw[o+2*i+1]) for i in range(w*h)])
    im.resize((w*3, h*3), Image.NEAREST).save(f"{out}/img_{a:05X}_{w}x{h}.png")
    print(f"{a:05X} {w}x{h} -> ends {a+2*w*h:05X}")
