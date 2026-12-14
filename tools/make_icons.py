"""Erzeugt die PWA-Icons (reines Python, keine Abhängigkeiten)."""
import struct, zlib
from pathlib import Path

def png(size, maskable):
    bg, fg = (14, 116, 144), (255, 255, 255)
    cx = cy = size / 2
    r_drop = size * (0.22 if maskable else 0.30)
    rows = []
    for y in range(size):
        row = bytearray([0])
        for x in range(size):
            dx, dy = x - cx, y - (cy + r_drop * 0.35)
            in_circle = dx * dx + dy * dy <= r_drop * r_drop
            # Tropfenspitze: Dreieck oberhalb des Kreises
            ty = (cy + r_drop * 0.35) - y
            in_tip = 0 < ty <= r_drop * 1.5 and abs(dx) <= r_drop * (1 - ty / (r_drop * 1.5)) * 0.93
            row += bytes(fg if in_circle or in_tip else bg) + b"\xff"
        rows.append(bytes(row))
    raw = b"".join(rows)
    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))

out = Path(__file__).parent.parent / "gardenwater" / "static"
for name, size, m in (("icon-192.png", 192, False), ("icon-512.png", 512, False), ("icon-maskable-512.png", 512, True)):
    (out / name).write_bytes(png(size, m))
