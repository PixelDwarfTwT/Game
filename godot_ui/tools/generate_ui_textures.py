"""Generate original, low-resolution UI textures for the Godot preview."""

from __future__ import annotations

import random
import struct
import zlib
from pathlib import Path


OUTPUT = Path(__file__).resolve().parents[1] / "assets" / "ui"


def write_png(path: Path, pixels: list[list[tuple[int, int, int, int]]]) -> None:
    height = len(pixels)
    width = len(pixels[0])
    scanlines = b"".join(
        b"\x00" + bytes(channel for pixel in row for channel in pixel)
        for row in pixels
    )

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(scanlines, 9))
        + chunk(b"IEND", b"")
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)


def stone_frame() -> list[list[tuple[int, int, int, int]]]:
    size = 32
    image = []
    for y in range(size):
        row = []
        for x in range(size):
            if x <= 1 or y <= 1:
                color = (197, 207, 224, 255)
            elif x >= size - 2 or y >= size - 2:
                color = (27, 30, 47, 255)
            elif x <= 3 or y <= 3:
                color = (129, 143, 170, 255)
            elif x >= size - 4 or y >= size - 4:
                color = (49, 55, 77, 255)
            elif x <= 7 or y <= 7:
                color = (76, 88, 116, 255)
            elif x >= size - 8 or y >= size - 8:
                color = (38, 43, 64, 255)
            else:
                color = (34, 38, 58, 255)
            row.append(color)
        image.append(row)

    # Small square corner studs keep the bevel legible after nine-slice scaling.
    for x, y, color in [
        (5, 5, (208, 215, 227, 255)),
        (26, 5, (104, 119, 147, 255)),
        (5, 26, (104, 119, 147, 255)),
        (26, 26, (37, 42, 62, 255)),
    ]:
        for dy in range(2):
            for dx in range(2):
                image[y + dy][x + dx] = color
    return image


def wood_button() -> list[list[tuple[int, int, int, int]]]:
    size = 24
    image = []
    for y in range(size):
        row = []
        for x in range(size):
            if x == 0 or y == 0:
                color = (246, 205, 135, 255)
            elif x == size - 1 or y == size - 1:
                color = (89, 53, 47, 255)
            elif x <= 2 or y <= 2:
                color = (177, 119, 69, 255)
            elif x >= size - 3 or y >= size - 3:
                color = (119, 73, 53, 255)
            else:
                color = (246, 239, 218, 255)
                if y in (7, 16) and 4 <= x < size - 4:
                    color = (220, 210, 188, 255)
                if (x, y) in ((5, 12), (9, 13), (17, 10), (14, 18)):
                    color = (230, 222, 201, 255)
            row.append(color)
        image.append(row)
    return image


def dungeon_tile() -> list[list[tuple[int, int, int, int]]]:
    size = 21
    image = [[(255, 255, 255, 255) for _ in range(size)] for _ in range(size)]
    rng = random.Random(271828)
    # Tiny low-contrast stone chips read as pixel texture without hiding map marks.
    for _ in range(38):
        x = rng.randrange(3, size - 3)
        y = rng.randrange(3, size - 3)
        shade = rng.choice((205, 221, 232, 244))
        image[y][x] = (shade, shade, shade, 255)
        if rng.random() < 0.22 and x + 1 < size - 2:
            image[y][x + 1] = (shade, shade, shade, 255)
    for offset in range(size):
        image[0][offset] = (255, 255, 255, 255)
        image[offset][0] = (255, 255, 255, 255)
        image[-1][offset] = (194, 194, 194, 255)
        image[offset][-1] = (194, 194, 194, 255)
    return image


def main() -> None:
    write_png(OUTPUT / "stone_frame.png", stone_frame())
    write_png(OUTPUT / "wood_button.png", wood_button())
    write_png(OUTPUT / "dungeon_tile.png", dungeon_tile())
    print(f"Generated original UI textures in {OUTPUT}")


if __name__ == "__main__":
    main()
