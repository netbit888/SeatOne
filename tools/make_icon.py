# -*- coding: utf-8 -*-
"""生成 SeatOne 多尺寸 .ico（纯标准库，PNG-in-ICO）。"""
import math
import os
import struct
import zlib

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def chunk(tag, data):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def make_png(size):
    rows = bytearray()
    for y in range(size):
        rows.append(0)
        for x in range(size):
            u, v = (x + 0.5) / size, (y + 0.5) / size
            r, g, b, a = 13, 17, 23, 255
            dx = max(abs(u - 0.5) - 0.38, 0.0)
            dy = max(abs(v - 0.5) - 0.38, 0.0)
            if math.hypot(dx, dy) > 0.12:
                r, g, b, a = 0, 0, 0, 0
            else:
                if abs(v - 0.5) < 0.006 and 0.16 <= u <= 0.84:
                    r, g, b = 42, 52, 65
                # upward stepped curve (blue) and baseline (amber)
                t = u
                step = 0.66 - 0.30 * (1 - t) if t > 0.22 else 0.66
                thick = 0.045 if size <= 32 else 0.035
                if 0.18 <= t <= 0.82 and abs(v - step) < thick:
                    r, g, b = 88, 166, 255
                elif 0.18 <= t <= 0.82 and abs(v - (0.74 - 0.10 * t)) < thick * 0.7:
                    r, g, b = 210, 153, 34
            rows.extend((r, g, b, a))
    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(rows), 9)) + chunk(b"IEND", b"")


def build_ico(sizes, out):
    images = [(s, make_png(s)) for s in sizes]
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries = bytearray()
    for s, data in images:
        entries.extend(struct.pack("<BBBBHHII", s if s < 256 else 0, s if s < 256 else 0,
                                   0, 0, 1, 32, len(data), offset))
        offset += len(data)
    with open(out, "wb") as f:
        f.write(header + bytes(entries) + b"".join(d for _, d in images))


if __name__ == "__main__":
    out = os.path.join(BASE, "assets", "seatone.ico")
    build_ico([16, 32, 48, 64, 128, 256], out)
    print("icon:", out, os.path.getsize(out), "bytes")
