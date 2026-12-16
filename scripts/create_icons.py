#!/usr/bin/env python3
"""Generate deterministic PNG and ICO app icons from SharriCore's mountain mark (stdlib only)."""
import math
import os
import struct
import zlib

SIZE = 512
BLUE = (53, 104, 188, 255)
WHITE = (255, 255, 255, 255)
PALE = (169, 212, 255, 255)


def segment_distance(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    length = dx * dx + dy * dy
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / length))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def png_rgba(size):
    pixels = bytearray(size * size * 4)
    scale = size / SIZE
    for y in range(size):
        for x in range(size):
            X, Y = (x + .5) / scale, (y + .5) / scale
            radius = 118
            inside = (X >= radius and X < SIZE-radius) or (Y >= radius and Y < SIZE-radius)
            if not inside:
                cx = radius if X < radius else SIZE-radius
                cy = radius if Y < radius else SIZE-radius
                inside = (X-cx)**2 + (Y-cy)**2 <= radius**2
            color = BLUE if inside else (0, 0, 0, 0)
            if inside and math.hypot(X-376, Y-136) < 24:
                color = (220, 236, 255, 255)
            for points, width, stroke in [
                ([(72, 368), (192, 192), (256, 280), (312, 200), (440, 368), (72, 368)], 18, WHITE),
                ([(112, 368), (192, 256), (256, 344), (312, 264), (392, 368)], 13, PALE),
            ]:
                if any(segment_distance(X, Y, *a, *b) <= width/2 for a, b in zip(points, points[1:])):
                    color = stroke
            idx = (y * size + x) * 4
            pixels[idx:idx+4] = bytes(color)
    rows = b''.join(b'\x00' + pixels[y*size*4:(y+1)*size*4] for y in range(size))
    def chunk(kind, data):
        return struct.pack('!I', len(data)) + kind + data + struct.pack('!I', zlib.crc32(kind + data) & 0xffffffff)
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('!IIBBBBB', size, size, 8, 6, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(rows, 9)) + chunk(b'IEND', b'')


def main():
    os.makedirs('resources/icons', exist_ok=True)
    png = png_rgba(SIZE)
    open('resources/icons/icon.png', 'wb').write(png)
    # Vista ICO supports embedded PNG payload; dimensions 0 means 256px.
    header = struct.pack('<HHH', 0, 1, 1)
    entry = struct.pack('<BBBBHHII', 0, 0, 0, 0, 1, 32, len(png), 22)
    open('resources/icons/icon.ico', 'wb').write(header + entry + png)

if __name__ == '__main__':
    main()
