"""Draws static/app.ico: the dashboard's orange diamond on its dark background. Only needed to change the icon."""
import struct
import zlib
from pathlib import Path


def png(n: int) -> bytes:
    rows, c, r, ss = [], (n - 1) / 2, n * 0.34, 4
    for y in range(n):
        row = bytearray([0])
        for x in range(n):
            tile = dia = 0
            for sy in range(ss):
                for sx in range(ss):
                    px, py = x + (sx + .5) / ss - .5, y + (sy + .5) / ss - .5
                    q, k = n * 0.2, n / 2
                    dx, dy = max(abs(px - c) - (k - q), 0), max(abs(py - c) - (k - q), 0)
                    tile += dx * dx + dy * dy <= q * q
                    dia += abs(px - c) + abs(py - c) <= r
            t, d = tile / ss ** 2, dia / ss ** 2
            row += bytes(round(a * (1 - d) + b * d) for a, b in zip((20, 20, 23), (249, 115, 22))) + bytes([round(255 * t)])
        rows.append(bytes(row))

    def chunk(k: bytes, d: bytes) -> bytes:
        return struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) + chunk(b"IEND", b""))


sizes = [16, 24, 32, 48, 64, 128, 256]
pics = [png(n) for n in sizes]
head, at = struct.pack("<HHH", 0, 1, len(sizes)), 6 + 16 * len(sizes)
for n, p in zip(sizes, pics):
    head += struct.pack("<BBBBHHII", n % 256, n % 256, 0, 0, 1, 32, len(p), at)
    at += len(p)
(Path(__file__).resolve().parent.parent / "static" / "app.ico").write_bytes(head + b"".join(pics))
