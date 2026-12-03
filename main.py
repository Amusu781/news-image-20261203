#!/usr/bin/env python3
"""Sum up 3 December 2026's world news in one image.

Pure-stdlib poster renderer (Python 3.13, no third-party packages): draws a
1024x1024 newspaper front page for Thursday 3 December 2026 and writes it to
/output/entry.png. Everything on the page is drawn from the facts in
research-20261203.md: 40 stories, 11 regions, 3 illustrated leads, 10
illustrated medium blocks, 27 one-liners, a UTC timeline, a day-in-numbers
strip, a numbered world map and a DATE CHECK footer.
"""

import math
import os
import struct
import zlib

W, H = 1024, 1024

# ---------------------------------------------------------------- palette
INK = (18, 18, 22)          # near-black text
PAPER = (250, 246, 238)     # newsprint cream
PAPER2 = (242, 236, 224)    # slightly darker cream
NAVY = (16, 32, 64)
NAVY2 = (28, 52, 96)
RED = (178, 34, 34)
RED2 = (205, 60, 50)
GOLD = (201, 162, 39)
GREEN = (34, 120, 66)
AMBER = (176, 118, 8)
BLUE = (28, 84, 160)
GREY = (110, 110, 108)
LGREY = (214, 210, 200)
WHITE = (255, 255, 255)
SKY = (168, 205, 232)
SKY2 = (120, 170, 215)
SEA = (46, 110, 168)
SEA2 = (30, 84, 140)
SAND = (222, 200, 150)
GRASS = (96, 150, 80)
GRASS2 = (70, 120, 60)
MOUNT = (96, 96, 112)
SNOW = (240, 244, 248)
ORANGE = (232, 120, 40)
YELLOW = (244, 200, 60)
DUSK = (232, 150, 90)
DARK = (40, 40, 48)

# ---------------------------------------------------------------- framebuffer
buf = bytearray(W * H * 3)


def _clip(x, y):
    return 0 <= x < W and 0 <= y < H


def px(x, y, c):
    if _clip(x, y):
        i = (y * W + x) * 3
        buf[i] = c[0]
        buf[i + 1] = c[1]
        buf[i + 2] = c[2]


def rect(x, y, w, h, c):
    """Filled rectangle, clipped to the canvas. Fast bulk fill per row."""
    x0 = max(0, x)
    y0 = max(0, y)
    x1 = min(W, x + w)
    y1 = min(H, y + h)
    if x1 <= x0 or y1 <= y0:
        return
    row = bytes(c) * (x1 - x0)
    for yy in range(y0, y1):
        i = (yy * W + x0) * 3
        buf[i:i + len(row)] = row


def hline(x, y, w, c, t=1):
    rect(x, y, w, t, c)


def vline(x, y, h, c, t=1):
    rect(x, y, t, h, c)


def box(x, y, w, h, c, t=1):
    hline(x, y, w, c, t)
    hline(x, y + h - t, w, c, t)
    vline(x, y, h, c, t)
    vline(x + w - t, y, h, c, t)


def line(x0, y0, x1, y1, c, t=1):
    """Bresenham line, with a square brush of thickness t."""
    dx = abs(x1 - x0)
    dy = -abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx + dy
    half = t // 2
    while True:
        rect(x0 - half, y0 - half, t, t, c)
        if x0 == x1 and y0 == y1:
            break
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x0 += sx
        if e2 <= dx:
            err += dx
            y0 += sy


def circle(cx, cy, r, c):
    """Filled circle."""
    for dy in range(-r, r + 1):
        dx = int((r * r - dy * dy) ** 0.5)
        rect(cx - dx, cy + dy, 2 * dx + 1, 1, c)


def ellipse(cx, cy, rx, ry, c):
    for dy in range(-ry, ry + 1):
        dx = int(rx * (1 - (dy * dy) / float(ry * ry)) ** 0.5) if ry else 0
        rect(cx - dx, cy + dy, 2 * dx + 1, 1, c)


def poly(points, c):
    """Filled polygon, scanline fill."""
    if len(points) < 3:
        return
    ys = [p[1] for p in points]
    for y in range(max(0, min(ys)), min(H, max(ys) + 1)):
        xs = []
        n = len(points)
        for i in range(n):
            x0, y0 = points[i]
            x1, y1 = points[(i + 1) % n]
            if (y0 <= y < y1) or (y1 <= y < y0):
                xs.append(x0 + (y - y0) * (x1 - x0) / float(y1 - y0))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            rect(int(xs[i]), y, int(xs[i + 1]) - int(xs[i]) + 1, 1, c)


def tri(x0, y0, x1, y1, x2, y2, c):
    poly([(x0, y0), (x1, y1), (x2, y2)], c)


# ---------------------------------------------------------------- 5x7 font
# Each glyph: 7 rows of 5 bits, written as strings. Uppercase only.
FONT = {
    'A': ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    'B': ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    'C': ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    'D': ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    'E': ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    'F': ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    'G': ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    'H': ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    'I': ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    'J': ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    'K': ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    'L': ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    'M': ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    'N': ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    'O': ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    'P': ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    'Q': ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    'R': ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    'S': ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    'T': ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    'U': ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    'V': ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    'W': ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    'X': ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    'Y': ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    'Z': ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    '0': ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    '1': ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    '2': ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    '3': ("11110", "00001", "00001", "01110", "00001", "00001", "11110"),
    '4': ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    '5': ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    '6': ("00110", "01000", "10000", "11110", "10001", "10001", "01110"),
    '7': ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    '8': ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    '9': ("01110", "10001", "10001", "01111", "00001", "00010", "01100"),
    ' ': ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
    '.': ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    ',': ("00000", "00000", "00000", "00000", "01100", "00100", "01000"),
    ':': ("00000", "01100", "01100", "00000", "01100", "01100", "00000"),
    ';': ("00000", "01100", "01100", "00000", "01100", "00100", "01000"),
    '-': ("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
    '/': ("00001", "00010", "00010", "00100", "01000", "01000", "10000"),
    '(': ("00010", "00100", "01000", "01000", "01000", "00100", "00010"),
    ')': ("01000", "00100", "00010", "00010", "00010", "00100", "01000"),
    '%': ("11001", "11010", "00010", "00100", "01000", "01011", "10011"),
    '+': ("00000", "00100", "00100", "11111", "00100", "00100", "00000"),
    '&': ("01100", "10010", "10100", "01000", "10101", "10010", "01101"),
    '$': ("00100", "01111", "10100", "01110", "00101", "11110", "00100"),
    '!': ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    '?': ("01110", "10001", "00001", "00110", "00100", "00000", "00100"),
    '"': ("01010", "01010", "00000", "00000", "00000", "00000", "00000"),
    "'": ("00100", "00100", "01000", "00000", "00000", "00000", "00000"),
    '=': ("00000", "00000", "11111", "00000", "11111", "00000", "00000"),
    '>': ("10000", "01000", "00100", "00010", "00100", "01000", "10000"),
    '<': ("00010", "00100", "01000", "10000", "01000", "00100", "00010"),
    '*': ("00000", "10101", "01110", "10101", "00000", "00000", "00000"),
    '#': ("01010", "01010", "11111", "01010", "11111", "01010", "01010"),
    '_': ("00000", "00000", "00000", "00000", "00000", "00000", "11111"),
}
BLANK = ("00000", "00000", "00000", "00000", "00000", "00000", "00000")


def text_w(s, sc):
    """Pixel width of string s at scale sc (6 px per char cell)."""
    return len(s) * 6 * sc


def draw_text(x, y, s, sc, c):
    """Draw uppercase string s at (x, y), scale sc. Returns width drawn."""
    s = s.upper()
    cx = x
    for ch in s:
        g = FONT.get(ch, BLANK)
        for r in range(7):
            row = g[r]
            for col in range(5):
                if row[col] == '1':
                    rect(cx + col * sc, y + r * sc, sc, sc, c)
        cx += 6 * sc
    return cx - x


def text_centre(cx, y, s, sc, c):
    draw_text(cx - text_w(s, sc) // 2, y, s, sc, c)


def wrap(s, max_chars):
    """Greedy word wrap, returns list of lines each <= max_chars."""
    words = s.upper().split(' ')
    lines = []
    cur = ''
    for w in words:
        if cur and len(cur) + 1 + len(w) > max_chars:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + ' ' + w) if cur else w
    if cur:
        lines.append(cur)
    return lines


def draw_para(x, y, s, sc, c, max_chars, lh=None, max_lines=None):
    """Draw a wrapped paragraph. Returns y just below the last line."""
    lines = wrap(s, max_chars)
    if max_lines:
        lines = lines[:max_lines]
    if lh is None:
        lh = 7 * sc + 2
    for ln in lines:
        draw_text(x, y, ln, sc, c)
        y += lh
    return y


# ---------------------------------------------------------------- PNG output
def write_png(path):
    """Encode the framebuffer as a PNG (filter 0 rows, zlib level 9)."""
    raw = bytearray()
    rowlen = W * 3
    for y in range(H):
        raw.append(0)
        raw += buf[y * rowlen:(y + 1) * rowlen]
    comp = zlib.compress(bytes(raw), 9)

    def chunk(typ, data):
        c = struct.pack('>I', len(data)) + typ + data
        return c + struct.pack('>I', zlib.crc32(typ + data) & 0xffffffff)

    png = b'\x89PNG\r\n\x1a\n'
    png += chunk(b'IHDR', struct.pack('>IIBBBBB', W, H, 8, 2, 0, 0, 0))
    png += chunk(b'IDAT', comp)
    png += chunk(b'IEND', b'')
    with open(path, 'wb') as f:
        f.write(png)
    return len(png)

# ---------------------------------------------------------------- scenes
# Each scene draws a small illustrated story inside (x, y, w, h).
# No generic icons: figures, buildings, sea, sky, smoke, tents, flags.


def figure(x, y, s, skin, shirt, legs):
    """A simple standing person, s = height in px."""
    hw = max(2, s // 6)
    circle(x, y + hw, hw, skin)                       # head
    rect(x - hw, y + 2 * hw, 2 * hw, s // 2, shirt)   # torso
    rect(x - hw, y + 2 * hw + s // 2, hw - 1, s // 3, legs)  # legs
    rect(x + 1, y + 2 * hw + s // 2, hw - 1, s // 3, legs)


def burst(cx, cy, r, c1, c2):
    """Explosion starburst: alternating spikes + core."""
    for i in range(12):
        ang = i * 3.14159 / 6
        x1 = cx + int(r * 0.4 * math.cos(ang))
        y1 = cy + int(r * 0.4 * math.sin(ang))
        x2 = cx + int(r * math.cos(ang))
        y2 = cy + int(r * math.sin(ang))
        line(x1, y1, x2, y2, c1, 3)
    circle(cx, cy, int(r * 0.55), c2)
    circle(cx, cy, int(r * 0.3), YELLOW)


def smoke(x, y, n, c):
    for i in range(n):
        circle(x + i * 9, y - i * 7, 8 + i * 2, c)


def scene_tanker(x, y, w, h):
    """Lead 1: oil tanker hit by a mine in the Strait of Hormuz."""
    rect(x, y, w, h * 2 // 3, DUSK)
    circle(x + w - 26, y + 16, 12, (244, 190, 110))           # low sun
    rect(x, y + h * 2 // 3, w, h // 3, SEA)                   # sea
    rect(x, y + h * 2 // 3 + 8, w, 3, SEA2)
    # tanker hull + bridge (shorter hull so the blast reads)
    rect(x + 18, y + h // 2 + 10, w - 110, 22, (60, 60, 66))
    rect(x + 18, y + h // 2 + 10, w - 110, 4, (200, 200, 200))
    rect(x + w - 128, y + h // 2 - 12, 34, 22, (200, 200, 200))
    rect(x + w - 122, y + h // 2 - 24, 22, 12, (200, 200, 200))
    line(x + 26, y + h // 2 + 10, x + 44, y + h // 2 - 4, (60, 60, 66), 3)
    # mine: spiked ball at the bow
    circle(x + 14, y + h // 2 + 22, 7, DARK)
    for a in range(8):
        ang = a * 3.14159 / 4
        line(x + 14, y + h // 2 + 22,
             x + 14 + int(11 * math.cos(ang)), y + h // 2 + 22 + int(11 * math.sin(ang)),
             DARK, 2)
    burst(x + 30, y + h // 2 - 6, 26, ORANGE, RED2)
    smoke(x + 46, y + h // 2 - 26, 3, (90, 90, 96))
    # waves
    for i in range(6):
        line(x + i * 52, y + h - 12, x + i * 52 + 26, y + h - 12, WHITE, 2)


def scene_kyiv(x, y, w, h):
    """Lead 2: Kyiv skyline under a Russian strike; embassy damaged."""
    rect(x, y, w, h, (200, 196, 188))
    # skyline
    base = y + h - 14
    rect(x + 8, base - 52, 34, 52, (120, 118, 116))
    rect(x + 46, base - 70, 30, 70, (96, 96, 100))
    rect(x + 80, base - 44, 40, 44, (130, 128, 124))
    rect(x + 124, base - 62, 34, 62, (105, 105, 108))
    rect(x + 162, base - 48, 38, 48, (124, 122, 120))
    rect(x + 204, base - 66, 32, 66, (100, 100, 104))
    rect(x + 240, base - 40, 36, 40, (130, 128, 124))
    rect(x + 280, base - 56, 32, 56, (110, 110, 112))
    # windows
    for bx in (12, 50, 84, 128, 166, 208, 244, 284):
        for wy in range(base - 46, base - 6, 10):
            rect(x + bx, wy, 5, 6, YELLOW)
    # damaged building: broken top + smoke
    tri(x + 80, base - 44, x + 100, base - 62, x + 120, base - 44, (70, 70, 74))
    smoke(x + 100, base - 62, 4, (70, 70, 74))
    burst(x + 100, base - 44, 20, ORANGE, RED2)
    # flag on the embassy (German black-red-gold)
    line(x + 130, base - 62, x + 130, base - 84, DARK, 2)
    rect(x + 130, base - 84, 22, 6, DARK)
    rect(x + 130, base - 78, 22, 6, RED)
    rect(x + 130, base - 72, 22, 6, GOLD)
    rect(x, base, w, 14, (70, 78, 70))  # ground


def scene_nepal(x, y, w, h):
    """Lead 3: Himalayan flood — mountains, swollen river, rooftops."""
    rect(x, y, w, h * 3 // 5, SKY)
    circle(x + w - 30, y + 14, 11, (250, 240, 180))
    # mountains
    tri(x - 10, y + h * 3 // 5, x + 70, y + 8, x + 150, y + h * 3 // 5, MOUNT)
    tri(x + 55, y + 8, x + 70, y + 22, x + 85, y + 8, SNOW)
    tri(x + 110, y + h * 3 // 5, x + 200, y + 22, x + 290, y + h * 3 // 5, (120, 118, 128))
    tri(x + 185, y + 22, x + 200, y + 34, x + 215, y + 22, SNOW)
    tri(x + 230, y + h * 3 // 5, x + 300, y + 30, x + 340, y + h * 3 // 5, MOUNT)
    # flood water
    rect(x, y + h * 3 // 5, w, h * 2 // 5, SEA2)
    rect(x, y + h * 3 // 5, w, 4, WHITE)
    # rooftops poking out of the water
    tri(x + 30, y + h - 26, x + 55, y + h - 52, x + 80, y + h - 26, RED)
    tri(x + 130, y + h - 22, x + 155, y + h - 46, x + 180, y + h - 22, (150, 90, 40))
    tri(x + 230, y + h - 26, x + 258, y + h - 50, x + 286, y + h - 26, RED)
    # drifting debris + current lines
    for i in range(5):
        line(x + 20 + i * 60, y + h - 12, x + 44 + i * 60, y + h - 12, WHITE, 2)


def scene_knesset(x, y, w, h):
    """4: Israel — parliament building, handshake, flags."""
    rect(x, y, w, h, SKY)
    rect(x, y + h - 16, w, 16, GRASS)
    # Knesset-style building, sized to the scene
    bt = y + h // 4
    bb = y + h - 16
    rect(x + w // 2 - 62, bt, 124, bb - bt, (226, 220, 205))
    tri(x + w // 2 - 62, bt, x + w // 2, bt - 14, x + w // 2 + 62, bt, (200, 192, 172))
    for i in range(5):
        rect(x + w // 2 - 52 + i * 24, bt + 12, 8, bb - bt - 12, (180, 172, 150))
    # two figures shaking hands
    figure(x + w // 2 - 34, y + h - 46, 30, (210, 170, 130), NAVY2, DARK)
    figure(x + w // 2 + 16, y + h - 46, 30, (190, 150, 115), RED, DARK)
    line(x + w // 2 - 16, y + h - 34, x + w // 2 + 2, y + h - 34, (210, 170, 130), 3)
    # flags
    line(x + 14, y + 10, x + 14, y + 44, DARK, 2)
    rect(x + 14, y + 10, 26, 16, WHITE)
    line(x + 14, y + 16, x + 40, y + 20, BLUE, 2)
    line(x + 14, y + 20, x + 40, y + 16, BLUE, 2)


def scene_boat(x, y, w, h):
    """5: Mauritania — overcrowded wooden boat on a heavy sea."""
    rect(x, y, w, h * 2 // 5, SKY)
    rect(x, y + h * 2 // 5, w, h * 3 // 5, SEA)
    for i in range(4):
        line(x + i * 50, y + h * 2 // 5 + 10 + i * 12, x + 30 + i * 50,
             y + h * 2 // 5 + 10 + i * 12, WHITE, 2)
    # tilted wooden boat
    poly([(x + 30, y + h // 2 + 6), (x + w - 40, y + h // 2 - 14),
          (x + w - 28, y + h // 2 + 6), (x + 44, y + h // 2 + 22)], (150, 100, 50))
    # people aboard
    for i in range(7):
        px_x = x + 44 + i * 18
        px_y = y + h // 2 - 12 - (i % 2) * 4
        circle(px_x, px_y, 4, (210, 170, 130))
        rect(px_x - 4, px_y + 4, 8, 8, (200 - i * 10, 60 + i * 8, 60))
    # person in the water + lifebuoy
    circle(x + w - 52, y + h - 22, 5, (210, 170, 130))
    circle(x + w - 66, y + h - 14, 8, WHITE)
    circle(x + w - 66, y + h - 14, 4, RED)


def scene_chip(x, y, w, h):
    """6: Nvidia — Senate hearing: capitol dome + AI chip."""
    rect(x, y, w, h, (232, 228, 216))
    # capitol dome, sized to the scene
    db = y + h - 6
    rect(x + 14, db - 20, 60, 20, (210, 205, 195))
    ellipse(x + 44, db - 26, 26, 12, (190, 184, 170))
    rect(x + 42, db - 40, 4, 6, (190, 184, 170))
    for i in range(4):
        rect(x + 20 + i * 14, db - 14, 6, 10, NAVY2)
    # chip
    cx, cy = x + w - 62, y + h // 2 + 4
    rect(cx - 34, cy - 26, 68, 52, DARK)
    rect(cx - 24, cy - 16, 48, 32, GREEN)
    for i in range(5):
        line(cx - 34, cy - 20 + i * 10, cx - 42, cy - 20 + i * 10, GOLD, 2)
        line(cx + 34, cy - 20 + i * 10, cx + 42, cy - 20 + i * 10, GOLD, 2)
    draw_text(cx - 12, cy - 6, "AI", 1, WHITE)


def scene_riyadh(x, y, w, h):
    """7: Riyadh — office tower, missile trail, debris burst."""
    rect(x, y, w, h, (30, 40, 70))
    circle(x + 24, y + 16, 8, (240, 240, 220))
    # tower, sized to the scene
    tt = y + 8
    tb = y + h - 10
    rect(x + w // 2 - 22, tt, 44, tb - tt, (150, 160, 175))
    for wy in range(tt + 8, tb - 4, 10):
        rect(x + w // 2 - 16, wy, 32, 4, (240, 220, 120))
    # missile trail arcing in
    line(x + 12, y + 12, x + w // 2 - 6, tt + 12, ORANGE, 2)
    line(x + 12, y + 12, x + w // 2 - 20, tt + 6, YELLOW, 2)
    burst(x + w // 2 - 4, tt + 16, 18, ORANGE, RED2)
    # debris dots
    for dx, dy in ((8, -14), (16, -6), (-10, 4), (14, 10), (-4, 16)):
        rect(x + w // 2 + dx, tt + 24 + dy, 3, 3, YELLOW)
    rect(x, y + h - 10, w, 10, (20, 26, 44))


def scene_embassy(x, y, w, h):
    """8: Berlin — embassy building flying the German flag."""
    rect(x, y, w, h, SKY)
    rect(x, y + h - 14, w, 14, GRASS)
    bt = y + h // 4
    bb = y + h - 14
    rect(x + 24, bt, w - 48, bb - bt, (225, 218, 200))
    tri(x + 24, bt, x + w // 2, bt - 12, x + w - 24, bt, (190, 180, 160))
    for i in range(4):
        rect(x + 34 + i * 40, bt + 12, 20, max(4, bb - bt - 26), NAVY2)
    rect(x + w // 2 - 12, bb - 20, 24, 20, DARK)
    # German flag on a pole
    line(x + w - 22, y + 6, x + w - 22, y + 40, DARK, 2)
    rect(x + w - 22, y + 6, 20, 7, DARK)
    rect(x + w - 22, y + 13, 20, 7, RED)
    rect(x + w - 22, y + 20, 20, 7, GOLD)


def scene_flags(x, y, w, h):
    """9: Denmark–France — two flags, one handshake."""
    rect(x, y, w, h, SKY)
    rect(x, y + h - 16, w, 16, GRASS)
    # Danish flag (red, white cross)
    rect(x + 16, y + 14, 62, 40, RED)
    rect(x + 36, y + 14, 10, 40, WHITE)
    rect(x + 16, y + 30, 62, 10, WHITE)
    # French flag (blue-white-red)
    rect(x + w - 78, y + 14, 62, 40, WHITE)
    rect(x + w - 78, y + 14, 21, 40, BLUE)
    rect(x + w - 37, y + 14, 21, 40, RED)
    # handshake figures
    figure(x + w // 2 - 30, y + h - 44, 30, (210, 170, 130), NAVY2, DARK)
    figure(x + w // 2 + 14, y + h - 44, 30, (200, 160, 120), (60, 90, 140), DARK)
    line(x + w // 2 - 12, y + h - 32, x + w // 2 + 2, y + h - 32, (210, 170, 130), 3)


def scene_nobel(x, y, w, h):
    """10: Norway — Nobel medal, ribbon and gavel."""
    rect(x, y, w, h, (238, 232, 220))
    # medal
    circle(x + w // 2, y + h // 2 + 2, 30, GOLD)
    circle(x + w // 2, y + h // 2 + 2, 24, (232, 196, 80))
    circle(x + w // 2, y + h // 2 + 2, 18, (240, 210, 110))
    draw_text(x + w // 2 - 9, y + h // 2 - 4, "N", 2, (140, 100, 20))
    # ribbon
    tri(x + w // 2 - 14, y + h // 2 - 28, x + w // 2, y + h // 2 - 12,
        x + w // 2 + 14, y + h // 2 - 28, RED)
    # gavel
    rect(x + 16, y + h - 26, 44, 8, (120, 80, 40))
    rect(x + 22, y + h - 36, 10, 10, (120, 80, 40))
    rect(x + w - 60, y + 14, 8, 30, (120, 80, 40))
    rect(x + w - 68, y + 10, 24, 10, (120, 80, 40))


def scene_tents(x, y, w, h):
    """11: Gaza — rows of tents in driving rain."""
    rect(x, y, w, h, (170, 180, 195))
    # rain
    for i in range(14):
        rx = x + 8 + (i * 37) % (w - 16)
        ry = y + 6 + (i * 23) % (h // 2)
        line(rx, ry, rx - 4, ry + 10, (220, 228, 240), 1)
    # tents, sized to the scene (one row when the scene is short)
    for row in range(2 if h >= 60 else 1):
        for i in range(4):
            tx = x + 12 + i * 46
            ty = y + h // 2 - 8 + row * (h // 2 - 2)
            tri(tx, ty + 20, tx + 18, ty, tx + 36, ty + 20, (235, 228, 210))
            rect(tx + 14, ty + 11, 8, 9, DARK)
    # puddles
    ellipse(x + 40, y + h - 10, 34, 5, SEA2)
    ellipse(x + w - 46, y + h - 12, 28, 4, SEA2)


def scene_gemini(x, y, w, h):
    """12: Google Gemini 4 — four-point star over a phone."""
    rect(x, y, w, h, (24, 28, 60))
    # stars
    for sx, sy, sr in ((x + 30, y + 16, 5), (x + w - 26, y + 22, 4),
                       (x + w - 44, y + 12, 3), (x + 18, y + 40, 3)):
        circle(sx, sy, sr, WHITE)
    # big four-point star
    cx, cy = x + w // 2, y + h // 2 - 6
    poly([(cx, cy - 26), (cx + 7, cy - 7), (cx + 26, cy), (cx + 7, cy + 7),
          (cx, cy + 26), (cx - 7, cy + 7), (cx - 26, cy), (cx - 7, cy - 7)],
         (140, 170, 255))
    poly([(cx, cy - 16), (cx + 4, cy - 4), (cx + 16, cy), (cx + 4, cy + 4),
          (cx, cy + 16), (cx - 4, cy + 4), (cx - 16, cy), (cx - 4, cy - 4)],
         WHITE)
    # phone
    rect(x + w - 52, y + h - 30, 34, 26, (220, 224, 230))
    rect(x + w - 48, y + h - 26, 26, 18, BLUE)


def scene_caf(x, y, w, h):
    """13: CAF Awards, Lagos — stadium, ball and trophy."""
    rect(x, y, w, h, SKY)
    rect(x, y + h - 22, w, 22, GRASS2)
    # stadium arc
    ellipse(x + w // 2, y + h - 22, w // 2 - 6, 26, (200, 200, 200))
    rect(x + 10, y + h - 40, w - 20, 20, (210, 210, 210))
    for i in range(8):
        rect(x + 18 + i * 21, y + h - 36, 10, 12, (200 - i * 8, 60, 60))
    # football
    circle(x + w // 2 - 34, y + h - 34, 12, WHITE)
    circle(x + w // 2 - 34, y + h - 34, 4, DARK)
    for dx, dy in ((-9, -6), (9, -6), (-9, 6), (9, 6)):
        rect(x + w // 2 - 34 + dx, y + h - 34 + dy, 3, 3, DARK)
    # trophy
    tx, ty = x + w // 2 + 34, y + h - 40
    rect(tx - 4, ty, 8, 22, GOLD)
    ellipse(tx, ty - 2, 12, 8, GOLD)
    rect(tx - 10, ty + 22, 20, 4, GOLD)
    # floodlight
    line(x + 12, y + 8, x + 12, y + 34, DARK, 2)
    circle(x + 12, y + 8, 5, YELLOW)


SCENES = [scene_tanker, scene_kyiv, scene_nepal, scene_knesset, scene_boat,
          scene_chip, scene_riyadh, scene_embassy, scene_flags, scene_nobel,
          scene_tents, scene_gemini, scene_caf]

# ---------------------------------------------------------------- story data
# (num, region, badge, source, headline, body)
# Badge: CONFIRMED / REPORTED / CLAIM / OFFICIAL
BADGE_COL = {'CONFIRMED': GREEN, 'REPORTED': AMBER, 'CLAIM': RED2,
             'OFFICIAL': BLUE}

LEADS = [
    (1, 'MIDDLE EAST', 'CONFIRMED', 'REUTERS',
     'TANKER HITS MINE IN HORMUZ',
     'IRGC: AN OIL TANKER EXPLODED AND CAUGHT FIRE AFTER HITTING A SEA MINE '
     'TRYING TO LEAVE THE STRAIT BY THE SOUTHERN ROUTE.'),
    (2, 'EUROPE', 'CONFIRMED', 'BBC / AP',
     '25 KILLED AS RUSSIA HITS KYIV',
     'STRIKES ACROSS UKRAINE KILL 25. A KYIV MALL HIT KILLS 4 AND DAMAGES '
     "GERMANY'S EMBASSY; A KHARKIV BUS STATION HIT KILLS 6."),
    (3, 'SOUTH ASIA', 'CONFIRMED', 'AP',
     'NEPAL FLOOD TOLL NOW 5,366',
     'NEPAL DECLARES 3,915 PEOPLE MISSING SINCE THE AUGUST FLOODS LEGALLY '
     'DEAD, CLEARING THE WAY FOR DEATH CERTIFICATES.'),
]

MEDIUM = [
    (4, 'MIDDLE EAST', 'REPORTED', 'JUST SECURITY',
     'EISENKOT BACK ON TRACK',
     'ALLIED MPS DEFY LEADER, OPEN TALKS WITH ARAB FACTIONS.'),
    (5, 'AFRICA', 'REPORTED', 'DPA',
     'BOAT TOLL RISES TO 224',
     '224 OF 395 ABOARD FEARED DEAD; 171 SURVIVED.'),
    (6, 'N. AMERICA', 'CONFIRMED', 'REUTERS',
     'HUANG GRILLED IN SENATE',
     'NVIDIA CHIEF FACES SENATE ON CHIPS REACHING CHINA.'),
    (7, 'MIDDLE EAST', 'CONFIRMED', 'AL JAZEERA',
     'MISSILE DEBRIS HITS RIYADH',
     'HOUTHI DEBRIS STRIKES A TOWER; 4 PEOPLE HURT.'),
    (8, 'EUROPE', 'CONFIRMED', 'REUTERS',
     'BERLIN SUMMONS RUSSIA',
     'GERMANY PROTESTS THE KYIV EMBASSY ATTACK.'),
    (9, 'EUROPE', 'CONFIRMED', 'JUST SECURITY',
     'DENMARK-FRANCE PACT',
     'NUCLEAR DETERRENCE DECLARATION SIGNED IN PARIS.'),
    (10, 'EUROPE', 'CONFIRMED', 'DECCAN CHRON.',
     'NOBEL CHAIR OUSTED',
     'LABOUR REMOVES PEACE PRIZE HEAD FRYDNES.'),
    (11, 'MIDDLE EAST', 'CONFIRMED', 'GAZA MEDIA OFF.',
     'STORMS FLOOD 20,000 TENTS',
     'WINTER RAIN FLOODS GAZA SHELTERS; FAMILIES EXPOSED.'),
    (12, 'TECH', 'CLAIM', 'GOOGLE',
     'GEMINI 4 LIVE',
     'GOOGLE: REAL-TIME AI, "3X FASTER".'),
    (13, 'SPORT', 'CONFIRMED', 'NIGERIA INFO',
     'FIFA: $25M PER AFRICAN FA',
     'AFRICA FUNDING UP FROM $1M; HAKIMI WINS IN LAGOS.'),
]

ALSO = [
    (14, 'EUROPE', 'CLAIM', 'MOSCOW', 'RUSSIA SAYS IT SHOT DOWN 918 UKRAINIAN DRONES OVERNIGHT'),
    (15, 'EUROPE', 'CLAIM', 'KYIV', 'UKRAINE SAYS IT HIT THE TANECO REFINERY IN TATARSTAN'),
    (16, 'EUROPE', 'OFFICIAL', 'EU', 'EU AGREES TOUGHER VISA CURBS FOR RUSSIAN NATIONALS'),
    (17, 'EUROPE', 'OFFICIAL', 'UK/FRANCE', 'LONDON AND PARIS REJECT ALLEGED MACRON-BURNHAM CALL AS FAKE'),
    (18, 'N. AMERICA', 'OFFICIAL', 'US TREASURY', 'UBL UAE BRANCHES CUT OFF DOLLAR ACCESS OVER IRAN SANCTIONS'),
    (19, 'N. AMERICA', 'REPORTED', 'AP', 'ARMY: "EVERY EFFORT" MADE BEFORE PORT SHUAIBA ATTACK KILLED 6'),
    (20, 'E. ASIA', 'REPORTED', 'CNBC', 'NVIDIA CHIPS TRAINED IRAN-LINKED SATELLITE AI AIMED AT US BASES'),
    (21, 'MIDDLE EAST', 'REPORTED', 'AWANI', 'TRUMP APPROVES US MILITARY AID TO SYRIA'),
    (22, 'MIDDLE EAST', 'REPORTED', 'OPEN CHRON.', 'GAZA STABILISATION FORCE COULD DEPLOY WITHIN 60 DAYS'),
    (23, 'N. AMERICA', 'REPORTED', 'BBC', 'US SUPREME COURT DIVIDED OVER STATE ASSAULT-WEAPONS BANS'),
    (24, 'N. AMERICA', 'REPORTED', 'BBC', 'CANADA TAKES EXPORT-PERMIT SYSTEM OFFLINE AFTER AI CYBERATTACK'),
    (25, 'EUROPE', 'REPORTED', 'BBC', 'UK PROBES SUSPECTED AI CYBERATTACK ON PENSIONS DEPARTMENT'),
    (26, 'N. AMERICA', 'OFFICIAL', 'CISA', 'US AGENCIES ORDERED TO PATCH EXPLOITED FILE-SERVER FLAW'),
    (27, 'TECH', 'REPORTED', 'OPEN CHRON.', 'TECH GIANTS ISSUE EXTRAORDINARY JOINT ENCRYPTION WARNING'),
    (28, 'TECH', 'OFFICIAL', 'EU', 'EU: META MAY HAVE FAILED TO CURB FRAUDULENT ADS'),
    (29, 'CLIMATE', 'OFFICIAL', 'WMO', 'STRONGEST EL NINO ON RECORD TO PERSIST INTO 2027'),
    (30, 'CLIMATE', 'REPORTED', 'DECCAN CHRON.', 'WORLD CROSSED 2C OF WARMING IN NOVEMBER'),
    (31, 'AFRICA', 'OFFICIAL', 'UN', 'UN: 19 MILLION SUDANESE FACE HUNGER; FAMINE SIGNS "FLASHING RED"'),
    (32, 'AFRICA', 'REPORTED', 'RIO TIMES', 'NIGERIA: REPRISAL KILLINGS IN BORGU LEAVE 52+ DEAD IN TWO DAYS'),
    (33, 'AFRICA', 'REPORTED', 'RIO TIMES', 'DR CONGO: EBOLA CASES REACH 12,254; FIRST VACCINES IN ITURI'),
    (34, 'AFRICA', 'REPORTED', 'RIO TIMES', 'SUDAN: FEWER THAN 70,000 PEOPLE REMAIN IN EL FASHER'),
    (35, 'AFRICA', 'OFFICIAL', 'RIO TIMES', 'BOTSWANA HOLDS ITS INTEREST RATE AT 5.5%'),
    (36, 'MARKETS', 'OFFICIAL', 'FED', 'BEIGE BOOK: 8 OF 12 FED DISTRICTS GROWING AHEAD OF 9 DEC'),
    (37, 'MARKETS', 'REPORTED', 'CNBC', 'GOLD JUMPS 2% AS BITCOIN SLIDES ON ENCRYPTION PANIC'),
    (38, 'MARKETS', 'REPORTED', 'BBC', 'SALESFORCE OUTLOOK DISAPPOINTS DESPITE AGENTFORCE GROWTH'),
    (39, 'E. ASIA', 'REPORTED', 'RIO TIMES', 'INDONESIA: DANANTARA TO CUT STATE FIRMS FROM 1,000 TO 70'),
    (40, 'LATIN AMERICA', 'OFFICIAL', 'RIO TIMES', 'COLOMBIA OCTOBER EXPORTS UP 19.1% TO $5.12BN ON FUEL'),
]

NUMBERS = [
    ('5,366', 'NEPAL FLOOD TOLL'),
    ('224', 'FEARED DEAD OFF MAURITANIA'),
    ('25', 'KILLED IN UKRAINE STRIKES'),
    ('918', 'DRONES RUSSIA SAYS DOWNED'),
    ('20,000+', 'GAZA TENTS FLOODED'),
    ('19M', 'SUDANESE FACING HUNGER'),
]

TIMELINE = [
    ('05:08', 'FIFA $25M AFRICA'),
    ('MORNING', 'KYIV 25 KILLED'),
    ('09:25', 'IOM: 100+ DEAD'),
    ('15:00', 'HUANG IN SENATE'),
    ('AFTERNOON', 'NEPAL 3,915 DEAD'),
    ('EVENING', 'EISENKOT TALKS'),
]

# (lon, lat, num, label dx, label dy) for the map pins
PINS = [
    (56, 26, 1, 20, -26), (30, 50, 2, 28, -20), (84, 28, 3, 12, 10),
    (35, 31, 4, 30, 26), (-16, 20, 5, -30, -8), (-77, 39, 6, -14, -18),
    (47, 25, 7, 34, -2), (13, 52, 8, -52, -6), (2, 49, 9, -48, 22),
    (10, 60, 10, -30, -24), (34, 31, 11, -26, 26), (-122, 37, 12, -16, 10),
    (3, 6, 13, -6, 20),
]

# ---------------------------------------------------------------- cards


def badge(x, y, kind):
    """Small coloured badge chip with the confidence word."""
    w = text_w(kind, 1) + 8
    rect(x, y, w, 12, BADGE_COL[kind])
    draw_text(x + 4, y + 2, kind, 1, WHITE)
    return w


def num_disc(x, y, n):
    """Numbered disc used for story numbers and map pins."""
    circle(x, y, 9, RED)
    s = str(n)
    draw_text(x - text_w(s, 1) // 2, y - 4, s, 1, WHITE)


def lead_card(x, y, w, h, story):
    num, region, kind, src, head, body = story
    box(x, y, w, h, INK, 2)
    rect(x + 2, y + 2, w - 4, h - 4, WHITE)
    # scene
    sh = 92
    SCENES[num - 1](x + 4, y + 4, w - 8, sh)
    box(x + 4, y + 4, w - 8, sh, INK, 1)
    ty = y + sh + 10
    # number + region
    num_disc(x + 14, ty + 8, num)
    draw_text(x + 28, ty + 2, region, 1, RED)
    bw = badge(x + w - 4 - (text_w(kind, 1) + 8), ty + 2, kind)
    ty += 18
    draw_para(x + 8, ty, head, 2, INK, (w - 16) // 12, max_lines=2)
    ty += 32
    draw_para(x + 8, ty, body, 1, INK, (w - 16) // 6, max_lines=3)
    draw_text(x + 8, y + h - 12, 'SRC: ' + src, 1, GREY)


def medium_card(x, y, w, h, story):
    num, region, kind, src, head, body = story
    box(x, y, w, h, INK, 1)
    rect(x + 1, y + 1, w - 2, h - 2, WHITE)
    sh = 34
    SCENES[num - 1](x + 2, y + 2, w - 4, sh)
    ty = y + sh + 6
    num_disc(x + 12, ty + 6, num)
    draw_text(x + 24, ty + 1, region, 1, RED)
    badge(x + w - 4 - (text_w(kind, 1) + 8), ty + 1, kind)
    ty += 14
    draw_para(x + 6, ty, head, 1, INK, (w - 12) // 6, max_lines=1)
    ty += 10
    draw_para(x + 6, ty, body, 1, GREY, (w - 12) // 6, max_lines=2)
    draw_text(x + 6, y + h - 11, 'SRC: ' + src, 1, GREY)


# ---------------------------------------------------------------- world map
def map_xy(lon, lat, mx, my, mw, mh):
    """Equirectangular projection into the map band."""
    x = mx + int((lon + 170) / 360.0 * mw)
    y = my + int((75 - lat) / 130.0 * mh)
    return x, y


def draw_map(mx, my, mw, mh):
    rect(mx, my, mw, mh, (178, 210, 232))  # ocean
    land = (198, 214, 170)
    # North America
    poly([map_xy(lon, lat, mx, my, mw, mh) for lon, lat in
          [(-168, 66), (-140, 70), (-120, 72), (-95, 80), (-80, 73), (-75, 62),
           (-55, 47), (-70, 42), (-80, 32), (-90, 21), (-97, 16), (-105, 20),
           (-115, 28), (-125, 40), (-150, 60), (-168, 66)]], land)
    # South America
    poly([map_xy(lon, lat, mx, my, mw, mh) for lon, lat in
          [(-80, 10), (-60, 10), (-35, -5), (-40, -20), (-55, -35), (-70, -55),
           (-75, -40), (-80, -20), (-80, 10)]], land)
    # Africa
    poly([map_xy(lon, lat, mx, my, mw, mh) for lon, lat in
          [(-17, 15), (-10, 30), (10, 37), (30, 31), (35, 28), (43, 12),
           (51, 11), (40, -5), (35, -20), (20, -35), (12, -18), (9, 4),
           (-8, 5), (-17, 15)]], land)
    # Europe
    poly([map_xy(lon, lat, mx, my, mw, mh) for lon, lat in
          [(-10, 36), (-9, 43), (0, 48), (-5, 50), (5, 58), (10, 57),
           (18, 56), (21, 55), (28, 60), (30, 70), (40, 68), (45, 60),
           (40, 50), (30, 46), (28, 41), (23, 40), (19, 42), (12, 44),
           (3, 43), (-2, 37), (-10, 36)]], land)
    # Asia
    poly([map_xy(lon, lat, mx, my, mw, mh) for lon, lat in
          [(40, 68), (60, 70), (80, 73), (110, 76), (140, 72), (160, 70),
           (178, 66), (170, 60), (160, 55), (142, 50), (135, 43), (127, 40),
           (120, 30), (110, 20), (105, 8), (100, 8), (95, 15), (90, 22),
           (80, 8), (77, 8), (72, 20), (66, 25), (60, 25), (57, 26),
           (52, 28), (48, 30), (43, 12), (40, 20), (40, 68)]], land)
    # Australia
    poly([map_xy(lon, lat, mx, my, mw, mh) for lon, lat in
          [(114, -22), (124, -12), (142, -11), (150, -22), (153, -27),
           (146, -39), (140, -38), (130, -32), (115, -35), (114, -22)]], land)
    # pins with leader lines
    for lon, lat, n, dx, dy in PINS:
        px_, py_ = map_xy(lon, lat, mx, my, mw, mh)
        lx, ly = px_ + dx, py_ + dy
        line(px_, py_, lx, ly, RED, 1)
        circle(px_, py_, 3, RED)
        num_disc(lx, ly, n)

# ---------------------------------------------------------------- page layout


def build_page():
    rect(0, 0, W, H, PAPER)
    # top rule
    rect(0, 0, W, 6, NAVY)
    rect(0, 6, W, 2, RED)

    # ---- masthead ----
    text_centre(W // 2, 10, 'THURSDAY 3 DECEMBER 2026', 5, NAVY)
    hline(16, 50, W - 32, INK, 2)
    text_centre(W // 2, 56,
                'TANKER HITS MINE IN HORMUZ - 25 KILLED AS RUSSIA HITS KYIV - NEPAL TOLL 5,366',
                2, INK)
    text_centre(W // 2, 76,
                "40 STORIES - 11 REGIONS - HOW TO READ: BIG SCENES ARE THE DAY'S 3 BIGGEST "
                'STORIES; NUMBERED PINS ON THE MAP MATCH THE STORY NUMBERS',
                1, GREY)

    # ---- day in numbers ----
    y = 88
    draw_text(16, y, 'THE DAY IN NUMBERS', 2, RED)
    y += 16
    bw = (W - 32 - 5 * 8) // 6
    for i, (num, lab) in enumerate(NUMBERS):
        x = 16 + i * (bw + 8)
        rect(x, y, bw, 40, NAVY)
        text_centre(x + bw // 2, y + 4, num, 3, WHITE)
        text_centre(x + bw // 2, y + 26, lab, 1, (200, 210, 230))

    # ---- UTC timeline ----
    y += 46
    draw_text(16, y, 'THROUGH THE DAY (UTC)', 2, RED)
    y += 16
    rect(16, y, W - 32, 20, PAPER2)
    box(16, y, W - 32, 20, INK, 1)
    tx = 24
    for t, ev in TIMELINE:
        draw_text(tx, y + 6, t, 1, RED)
        tx += text_w(t, 1) + 6
        draw_text(tx, y + 6, ev, 1, INK)
        tx += text_w(ev, 1) + 14
        if t != TIMELINE[-1][0]:
            vline(tx - 8, y + 4, 12, LGREY, 1)

    # ---- 3 large leads ----
    y += 26
    draw_text(16, y, "THE DAY'S 3 BIGGEST STORIES", 2, RED)
    y += 16
    cw = (W - 32 - 2 * 10) // 3
    ch = 196
    for i, st in enumerate(LEADS):
        lead_card(16 + i * (cw + 10), y, cw, ch, st)

    # ---- 10 medium blocks ----
    y += ch + 6
    draw_text(16, y, 'AROUND THE WORLD', 2, RED)
    y += 16
    mw_ = (W - 32 - 4 * 8) // 5
    mh_ = 106
    for i, st in enumerate(MEDIUM):
        r, c = divmod(i, 5)
        medium_card(16 + c * (mw_ + 8), y + r * (mh_ + 8), mw_, mh_, st)

    # ---- also on ----
    y += 2 * mh_ + 8 + 6
    draw_text(16, y, 'ALSO ON 3 DECEMBER', 2, RED)
    y += 16
    colw = (W - 32 - 24) // 2
    rows = (len(ALSO) + 1) // 2
    for i, (n, region, kind, src, head) in enumerate(ALSO):
        c, r = divmod(i, rows)
        x = 16 + c * (colw + 24)
        yy = y + r * 10
        draw_text(x, yy, '%02d' % n, 1, RED)
        draw_text(x + 20, yy, head, 1, INK)
        # region tag right-aligned in the column
        draw_text(x + colw - text_w(region, 1), yy, region, 1, GREY)

    # ---- world map ----
    y += rows * 10 + 6
    draw_text(16, y, 'WHERE IT HAPPENED', 2, RED)
    y += 16
    map_h = 80
    draw_map(16, y, W - 32, map_h)
    box(16, y, W - 32, map_h, INK, 1)

    # ---- date check footer ----
    y += map_h + 6
    hline(16, y, W - 32, INK, 2)
    y += 6
    draw_text(16, y, 'DATE CHECK - LEFT OUT ON PURPOSE:', 1, RED)
    y += 12
    draw_para(16, y,
              'EPSTEIN FILES ACT II: SENATE PASSED 2 DEC, HOUSE 419-4 ON 1 DEC - TRUMP YET '
              'TO SIGN. CHINA SPACE-WEAPON TEST: PENTAGON SAID 2 DEC. FIFA CYBERATTACK: '
              'CONFIRMED 25 NOV. VENEZUELA MARCHING-BAND RECORD: SET SUNDAY 29 NOV. '
              'MAURITANIA BOAT SANK 1 DEC - ONLY THE TOLL UPDATE (224) IS 3 DEC NEWS.',
              1, INK, (W - 32) // 6, max_lines=3)
    y += 30
    draw_text(16, y, 'NOT YET: GAMBIA VOTES WITH MARBLES SAT 5 DEC - FED RATE DECISION 9 DEC - '
                     'GAZA FORCE DEPLOYS WITHIN 60 DAYS', 1, GREY)
    y += 12
    draw_text(16, y, 'HOW SURE: CONFIRMED = OFFICIAL SOURCE OR WIRE - REPORTED = NAMED OUTLET - '
                     'CLAIM = ONE SIDE SAYS SO - OFFICIAL = GOVERNMENT OR BODY STATEMENT',
              1, GREY)
    y += 12
    draw_text(16, y, 'SOURCES: REUTERS, AP, BBC, AL JAZEERA, CNBC, DPA, IOM, WMO, EU, FED, '
                     'JUST SECURITY, OPEN CHRONICLE, RIO TIMES - ALL STORIES DATED 3 DEC 2026',
              1, GREY)
    return y + 12



def main():
    outdir = os.environ.get('MAKEFUN_OUTPUT_DIR', '/output')
    os.makedirs(outdir, exist_ok=True)
    build_page()
    path = os.path.join(outdir, 'entry.png')
    size = write_png(path)
    print('wrote %s (%d bytes)' % (path, size))


if __name__ == '__main__':
    main()
