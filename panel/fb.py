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


def _row_text(canvas, y, cols):
    """Runs of (text, style, bold) for one canvas row."""
    runs = []
    row = canvas.cells[y]
    x = 0
    while x < min(cols, canvas.width):
        ch, style = row[x]
        end = x + 1
        while end < min(cols, canvas.width) and row[end][1] == style:
            end += 1
        text = "".join(c[0] for c in row[x:end]).rstrip()
        if text:
            runs.append((text, style, bool(style.bold)))
        x = end
    return runs


def to_image(canvas, geometry: Geometry, font_path: str, cols: int, rows: int,
             circular: bool | None = None, margin: int = 22) -> Image.Image:
    """Render a canvas into an image sized to the panel.

    On a round panel (width equals height) the block is centred vertically,
    every row is centred on the circle's axis, and the font is sized so that
    the widest row still fits the narrowest chord it has to cross. Nothing is
    trimmed mid-word and nothing is drawn into a corner the glass lacks.
    """
    circular = (geometry.width == geometry.height) if circular is None else circular
    img = Image.new("RGB", (geometry.width, geometry.height), (8, 10, 13))
    draw = ImageDraw.Draw(img)
    cx, cy = geometry.width / 2, geometry.height / 2
    radius = min(geometry.width, geometry.height) / 2 - margin

    used = [y for y in range(min(rows, canvas.height))
            if any(c[0].strip() for c in canvas.cells[y][:cols])]
    if not used:
        return img

    rows_text = {y: _row_text(canvas, y, cols) for y in used}

    # Font size: the largest that keeps the longest row inside its chord and
    # the whole block inside the circle. Line height follows the font, so the
    # lines stay tight instead of being stretched over the panel.
    best = None
    usable_h = 2 * radius * 0.92
    for size in range(34, 8, -1):
        row_px = size * 1.38
        if len(used) * row_px > usable_h:
            continue
        top = cy - (len(used) * row_px) / 2
        f = _load(font_path, size, False)
        ok = True
        for i, y in enumerate(used):
            y_px = top + (i + 0.5) * row_px
            dy = abs(y_px - cy)
            half = ((radius ** 2 - dy ** 2) ** 0.5) if circular and dy < radius else geometry.width / 2
            width = sum(f.getlength(t) for t, _, _ in rows_text[y])
            if width > 2 * half:
                ok = False
                break
        if ok:
            best = size
            break
    size = best or 9
    row_px = size * 1.38
    top = cy - (len(used) * row_px) / 2
    f_plain, f_bold = _load(font_path, size, False), _load(font_path, size, True)

    # One horizontal offset for the whole block, so columns and borders stay
    # aligned with each other on a round screen.
    widest = max(sum((f_bold if b else f_plain).getlength(t) for t, _, b in rows_text[y])
                 for y in used)
    block_x = cx - widest / 2

    for i, y in enumerate(used):
        runs = rows_text[y]
        y_px = top + i * row_px
        x0 = block_x
        for text, style, bold in runs:
            font = f_bold if bold else f_plain
            fill = PALETTE.get(style.fg or 252, (216, 222, 232))
            if style.bg is not None and style.reverse:
                draw.rectangle((x0, y_px, x0 + font.getlength(text), y_px + row_px),
                               fill=PALETTE.get(style.bg, (40, 46, 58)))
                fill = (240, 244, 250)
            draw.text((x0, y_px + row_px * 0.08), text, font=font, fill=fill)
            x0 += font.getlength(text)
    return img


def _load(font_path: str, size: int, bold: bool):
    path = font_path.replace(".ttf", "-Bold.ttf") if bold else font_path
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        try:
            return ImageFont.truetype(font_path, size)
        except OSError:
            return ImageFont.load_default()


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
