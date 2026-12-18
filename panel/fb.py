"""Paint a rendered canvas onto a Linux framebuffer.

A DSI panel on a Raspberry Pi is just /dev/fb0 once the kernel has it: a block
of memory with a known geometry and pixel format. This module turns the
renderer's cell grid into pixels and writes them, and can also save a PNG so
the same frame can be inspected on a desktop.
"""
from __future__ import annotations

import fcntl
import os
import struct
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FBIOGET_VSCREENINFO = 0x4600
FBIOGET_FSCREENINFO = 0x4602

PALETTE = {
    232: (18, 21, 26), 236: (32, 37, 45), 238: (46, 52, 62), 240: (68, 76, 88),
    244: (138, 146, 162), 245: (158, 166, 182), 250: (196, 202, 212),
    252: (216, 222, 232), 255: (240, 244, 250),
    42: (110, 210, 140), 45: (86, 200, 220), 203: (240, 110, 120), 214: (240, 180, 90),
}


@dataclass
class Geometry:
    width: int
    height: int
    bpp: int = 16
    stride: int = 0

    @property
    def bytes_per_pixel(self) -> int:
        return self.bpp // 8


def read_geometry(device: str = "/dev/fb0") -> Geometry:
    """Ask the kernel for the panel geometry, falling back to 800x480."""
    try:
        with open(device, "rb") as fh:
            buf = bytearray(160)
            fcntl.ioctl(fh, FBIOGET_VSCREENINFO, buf, True)
            xres, yres, _, _, bits = struct.unpack_from("IIIII", buf, 0)
            fbuf = bytearray(160)
            fcntl.ioctl(fh, FBIOGET_FSCREENINFO, fbuf, True)
            line_length = struct.unpack_from("I", fbuf, 24)[0]
            return Geometry(int(xres), int(yres), int(bits), int(line_length))
    except Exception:
        return Geometry(800, 480, 16, 1600)


def cell_metrics(geometry: Geometry, cols: int, rows: int) -> tuple[int, int]:
    return max(1, geometry.width // cols), max(1, geometry.height // rows)


def _fit_font(font_path: str, cw: int, ch: int, cols: int):
    """Largest font size whose advance fits the cell width and the panel."""
    for size in range(max(8, ch), 7, -1):
        try:
            f = ImageFont.truetype(font_path, size)
            fb = ImageFont.truetype(font_path.replace(".ttf", "-Bold.ttf"), size)
        except OSError:
            return ImageFont.load_default(), ImageFont.load_default()
        if f.getlength("M") <= cw * 1.02 and f.getlength("M") * cols <= 10_000:
            return f, fb
    return ImageFont.load_default(), ImageFont.load_default()


def to_image(canvas, geometry: Geometry, font_path: str, cols: int, rows: int) -> Image.Image:
    """Render a canvas into an image sized to the panel."""
    img = Image.new("RGB", (geometry.width, geometry.height), (10, 12, 16))
    draw = ImageDraw.Draw(img)
    cw, ch = cell_metrics(geometry, cols, rows)
    font, font_bold = _fit_font(font_path, cw, ch, cols)

    for y in range(min(rows, canvas.height)):
        row = canvas.cells[y]
        x = 0
        while x < min(cols, canvas.width):
            ch_cell, style = row[x]
            end = x + 1
            while end < min(cols, canvas.width) and row[end][1] == style:
                end += 1
            text = "".join(c[0] for c in row[x:end]).rstrip()
            if text:
                fill = PALETTE.get(style.fg or 252, (216, 222, 232))
                if style.bg is not None and style.reverse:
                    draw.rectangle((x * cw, y * ch, end * cw, (y + 1) * ch), fill=PALETTE.get(style.bg, (40, 46, 58)))
                    fill = (240, 244, 250)
                draw.text((x * cw, y * ch), text, font=font_bold if style.bold else font, fill=fill)
            x = end
    return img


def to_rgb565(img: Image.Image) -> bytes:
    """Pack an RGB image into the 16-bit layout a Pi framebuffer expects."""
    out = bytearray()
    for r, g, b in img.convert("RGB").getdata():
        v = ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)
        out += struct.pack("<H", v)
    return bytes(out)


def paint(img: Image.Image, geometry: Geometry, device: str = "/dev/fb0") -> None:
    """Write one frame to the panel."""
    data = to_rgb565(img)
    stride = geometry.stride or geometry.width * 2
    row_bytes = geometry.width * 2
    with open(device, "wb") as fb:
        if stride == row_bytes:
            fb.write(data)
        else:  # padded stride: write row by row
            for y in range(geometry.height):
                fb.write(data[y * row_bytes:(y + 1) * row_bytes])
                fb.write(b"\x00" * (stride - row_bytes))


def save_preview(img: Image.Image, path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)
    return path
