"""
Render a high-fidelity preview image of the Aurora Studio UI.

Uses the actual ASCII engine to produce a real ASCII rendering, then
composites it into a hand-drawn UI mockup using PIL primitives.
"""

from __future__ import annotations

import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

# Make the project modules importable
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ascii_engine import DEFAULT_CHARSET, adjust_tonemap, image_to_ascii
from renderer import AsciiRenderer
from fx import apply_glow, apply_scanlines


# ---------------------------------------------------------------------------- #
# Canvas + fonts
# ---------------------------------------------------------------------------- #
W, H = 1500, 1050
OUT = "/mnt/user-data/outputs/ascii_art_studio/preview.png"

FONT_PATHS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]
MONO_PATHS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
]


def load(paths, size, fallback_size=None):
    for p in paths:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


F_TITLE  = load(FONT_PATHS, 26)
F_H1     = load(FONT_PATHS, 18)
F_BODY   = load(FONT_PATHS, 13)
F_SMALL  = load(FONT_PATHS, 11)
F_TINY   = load(FONT_PATHS, 10)
F_MICRO  = load(FONT_PATHS, 9)
F_MONO   = load(MONO_PATHS, 12)
F_MONO_S = load(MONO_PATHS, 11)


# ---------------------------------------------------------------------------- #
# Aurora gradient backdrop
# ---------------------------------------------------------------------------- #
def aurora_background(w, h):
    bg = np.full((h, w, 3), [10, 7, 18], dtype=np.float32)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    diag = np.sqrt(w * w + h * h)

    def add_blob(cx, cy, color, strength, radius):
        d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / diag
        falloff = np.maximum(0.0, 1.0 - d / radius)
        falloff = falloff ** 1.6
        return falloff[..., None] * np.array(color, dtype=np.float32) * strength

    bg += add_blob(w * 0.05, h * 0.10, [255,  90, 180], 0.55, 0.55)
    bg += add_blob(w * 0.92, h * 0.18, [140,  90, 255], 0.60, 0.60)
    bg += add_blob(w * 0.85, h * 0.95, [ 90, 200, 255], 0.45, 0.55)
    bg += add_blob(w * 0.15, h * 0.90, [255, 150,  90], 0.30, 0.50)

    bg = np.clip(bg, 0, 255).astype(np.uint8)
    return Image.fromarray(bg)


canvas = aurora_background(W, H)
draw = ImageDraw.Draw(canvas, "RGBA")


# ---------------------------------------------------------------------------- #
# Helpers
# ---------------------------------------------------------------------------- #
def panel(x1, y1, x2, y2, fill=(13, 10, 20, 230), outline=(42, 31, 58, 255), radius=14, glow=False):
    if glow:
        glow_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow_layer)
        gd.rounded_rectangle((x1-2, y1-2, x2+2, y2+2), radius=radius+2, fill=(255, 90, 180, 30))
        glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(8))
        canvas.alpha_composite(glow_layer) if canvas.mode == "RGBA" else canvas.paste(glow_layer.convert("RGB"))
    draw.rounded_rectangle((x1, y1, x2, y2), radius=radius, fill=fill, outline=outline, width=1)


def text(x, y, msg, font=F_BODY, fill=(232, 230, 240), anchor="lt"):
    draw.text((x, y), msg, font=font, fill=fill, anchor=anchor)


def hbar(x, y, w, value, color=(255, 90, 180), bg=(42, 31, 58), height=3):
    draw.rounded_rectangle((x, y, x + w, y + height), radius=height // 2, fill=bg)
    draw.rounded_rectangle(
        (x, y, x + int(w * value), y + height),
        radius=height // 2,
        fill=color,
    )


def pill(x, y, label, fg=(168, 156, 184), bg=(255, 255, 255, 12), border=(255, 255, 255, 28), font=F_TINY):
    bbox = draw.textbbox((0, 0), label, font=font)
    pw = bbox[2] - bbox[0] + 18
    ph = bbox[3] - bbox[1] + 8
    draw.rounded_rectangle((x, y, x + pw, y + ph), radius=ph // 2, fill=bg, outline=border, width=1)
    draw.text((x + 9, y + 4), label, font=font, fill=fg)
    return x + pw + 5


# ---------------------------------------------------------------------------- #
# Header
# ---------------------------------------------------------------------------- #
HX, HY = 36, 28
# Logo gradient block
for i in range(32):
    t = i / 32
    color = (
        int(255 * (1 - t * 0.7) + 80 * t * 0.7),
        int(90 + 110 * t),
        int(180 + 75 * t),
    )
    draw.rectangle((HX + i, HY + 2, HX + i + 1, HY + 30), fill=color)
draw.rounded_rectangle((HX, HY + 2, HX + 32, HY + 32), radius=8, outline=None)

# Title (gradient effect via two colored copies offset)
text(HX + 46, HY + 5, "ASCII Studio", font=F_TITLE, fill=(255, 200, 230))
text(HX + 46, HY + 32, "Luminous text art for images & video", font=F_TINY, fill=(122, 107, 142))

# Right side pills
px = W - 36
for label, fg, bg, br in [
    ("Built with Streamlit · NumPy · OpenCV", (122, 107, 142), (255, 255, 255, 8), (255, 255, 255, 18)),
    ("Lospec palettes",  (124, 220, 255), (90, 200, 255, 28), (90, 200, 255, 60)),
    ("Aurora v1",        (255, 143, 204), (255, 90, 180, 35), (255, 90, 180, 80)),
]:
    bbox = draw.textbbox((0, 0), label, font=F_TINY)
    pw = bbox[2] - bbox[0] + 18
    ph = bbox[3] - bbox[1] + 8
    px -= pw + 5
    draw.rounded_rectangle((px, HY + 8, px + pw, HY + 8 + ph), radius=ph // 2, fill=bg, outline=br, width=1)
    draw.text((px + 9, HY + 12), label, font=F_TINY, fill=fg)


# ---------------------------------------------------------------------------- #
# Preset gallery
# ---------------------------------------------------------------------------- #
GY = 90
text(HX, GY, "ONE-CLICK PRESETS", font=F_TINY, fill=(122, 107, 142))

PRESETS = [
    ("Matrix",    "Phosphor green CRT",     (10, 22, 10),   (124, 255, 158), True),
    ("Vaporwave", "Pink + cyan dream",      (28, 0, 56),    (255, 102, 204), False),
    ("Blueprint", "White on indigo",        (10, 36, 86),   (232, 240, 255), False),
    ("Gameboy",   "4-shade green LCD",      (15, 56, 15),   (155, 188, 15),  False),
    ("Amber",     "Vintage VT100 glow",     (16, 10, 0),    (255, 176, 0),   False),
    ("Newsprint", "Editorial paper",        (244, 238, 223),(26, 26, 23),    False),
    ("True Color","Every pixel its hue",    (0, 0, 0),      None,            False),
    ("Synthwave", "Neon magenta nights",    (22, 0, 40),    (255, 60, 220),  False),
]
gx = HX
gy = GY + 18
card_w = (W - 72 - 7 * 10) // 8
for i, (name, tag, bg, fg, active) in enumerate(PRESETS):
    x1 = gx + i * (card_w + 10)
    y1, x2, y2 = gy, x1 + card_w, gy + 76
    fill = (22, 14, 34, 220)
    border = (255, 90, 180, 255) if active else (42, 31, 58, 255)
    panel(x1, y1, x2, y2, fill=fill, outline=border, radius=11, glow=active)
    # Swatch
    draw.rounded_rectangle((x1 + 10, y1 + 10, x2 - 10, y1 + 36), radius=5, fill=bg)
    if fg is None:
        # Gradient swatch
        for k in range(card_w - 20):
            t = k / max(1, card_w - 21)
            c = (
                int(255 * (1 - t) + 80 * t),
                int(90 + 110 * t),
                int(180 + 75 * t),
            )
            draw.rectangle((x1 + 10 + k, y1 + 10, x1 + 10 + k + 1, y1 + 36), fill=c)
        glyph_color = (255, 255, 255)
    else:
        glyph_color = fg
    text(x1 + card_w // 2, y1 + 23, name[:3].upper(), font=F_MONO_S, fill=glyph_color, anchor="mm")
    text(x1 + 12, y1 + 44, name, font=F_BODY, fill=(232, 230, 240) if active else (200, 195, 220))
    text(x1 + 12, y1 + 60, tag, font=F_MICRO, fill=(122, 107, 142))


# ---------------------------------------------------------------------------- #
# Sidebar
# ---------------------------------------------------------------------------- #
SX1, SY1 = HX, 195
SX2, SY2 = HX + 280, H - 110
panel(SX1, SY1, SX2, SY2, fill=(13, 10, 20, 235), outline=(42, 31, 58, 255), radius=16)

text(SX1 + 18, SY1 + 16, "● Studio settings", font=F_BODY, fill=(232, 230, 240))


def section_header(x, y, w, label, expanded=True, accent=False):
    color = (255, 143, 204) if accent else (232, 230, 240)
    draw.rounded_rectangle((x, y, x + w, y + 32), radius=8, fill=(22, 14, 34, 180), outline=(42, 31, 58, 255), width=1)
    text(x + 12, y + 9, label, font=F_BODY, fill=color)
    text(x + w - 16, y + 9, "▾" if expanded else "▸", font=F_BODY, fill=(122, 107, 142), anchor="rt")


# Basic (expanded)
sx, sy = SX1 + 18, SY1 + 50
sw = SX2 - SX1 - 36
section_header(sx, sy, sw, "Basic", expanded=True)
sy += 42
text(sx + 4, sy, "Output width (chars)", font=F_TINY, fill=(168, 156, 184))
text(sx + sw - 4, sy, "160", font=F_TINY, fill=(255, 143, 204), anchor="rt")
hbar(sx + 4, sy + 17, sw - 8, 0.55)
sy += 30
text(sx + 4, sy, "Aspect-ratio correction", font=F_TINY, fill=(168, 156, 184))
text(sx + sw - 4, sy, "0.50", font=F_TINY, fill=(232, 230, 240), anchor="rt")
hbar(sx + 4, sy + 17, sw - 8, 0.40, color=(140, 90, 255))
sy += 30
text(sx + 4, sy, "Render font size", font=F_TINY, fill=(168, 156, 184))
text(sx + sw - 4, sy, "12 px", font=F_TINY, fill=(232, 230, 240), anchor="rt")
hbar(sx + 4, sy + 17, sw - 8, 0.35, color=(140, 90, 255))

# Image tuning (expanded)
sy += 30
section_header(sx, sy, sw, "Image tuning", expanded=True, accent=True)
sy += 42
for label, val, frac, hot in [
    ("Brightness", "0.00", 0.50, False),
    ("Contrast",   "1.30", 0.65, True),
    ("Gamma",      "0.85", 0.30, False),
    ("Sharpness",  "0.30", 0.30, True),
    ("Saturation", "1.00", 0.50, False),
]:
    text(sx + 4, sy, label, font=F_TINY, fill=(168, 156, 184))
    text(sx + sw - 4, sy, val, font=F_TINY,
         fill=(255, 143, 204) if hot else (232, 230, 240), anchor="rt")
    hbar(sx + 4, sy + 17, sw - 8, frac,
         color=(255, 90, 180) if hot else (140, 90, 255))
    sy += 30

# Subject (collapsed but with toggle visible)
sy += 4
section_header(sx, sy, sw, "Subject  ·  bg removal: on", expanded=True)
sy += 42
draw.rounded_rectangle((sx + 4, sy, sx + sw - 4, sy + 28), radius=7, fill=(28, 18, 42, 220), outline=(42, 31, 58, 255))
text(sx + 14, sy + 7, "Remove background", font=F_TINY, fill=(232, 230, 240))
# Toggle on
toggle_x = sx + sw - 38
draw.rounded_rectangle((toggle_x, sy + 7, toggle_x + 28, sy + 21), radius=7, fill=(124, 255, 158))
draw.ellipse((toggle_x + 15, sy + 8, toggle_x + 27, sy + 20), fill=(255, 255, 255))
sy += 36

# Collapsed sections
for name in ["Color & palette  ·  Matrix Green", "Visual FX  ·  scanlines + glow", "Expert tuning  ·  Bayer dither"]:
    section_header(sx, sy, sw, name, expanded=False)
    sy += 40

# Author tag at bottom of sidebar
text(SX1 + 18, SY2 - 22, "Made by Kans · v1.0", font=F_TINY, fill=(122, 107, 142))


# ---------------------------------------------------------------------------- #
# Main canvas area
# ---------------------------------------------------------------------------- #
MX1 = SX2 + 16
MX2 = W - HX
MY1 = SY1
MY2 = SY2

# View tabs
tab_y = MY1
tabs = ["Image", "Video", "About"]
tx = MX1
for i, t in enumerate(tabs):
    bbox = draw.textbbox((0, 0), t, font=F_BODY)
    tw = bbox[2] - bbox[0] + 28
    if i == 0:
        text(tx + 14, tab_y + 4, t, font=F_BODY, fill=(255, 255, 255))
        draw.rectangle((tx + 4, tab_y + 30, tx + tw - 4, tab_y + 32), fill=(255, 90, 180))
    else:
        text(tx + 14, tab_y + 4, t, font=F_BODY, fill=(122, 107, 142))
    tx += tw

# View mode toggle
vm_w = 280
vm_x = MX2 - vm_w
draw.rounded_rectangle((vm_x, tab_y, MX2, tab_y + 30), radius=7, fill=(22, 14, 34, 200), outline=(42, 31, 58, 255), width=1)
modes = ["Compare", "Side-by-side", "Result"]
mw = vm_w // 3
for i, m in enumerate(modes):
    mx = vm_x + i * mw
    if i == 0:
        draw.rounded_rectangle((mx + 3, tab_y + 3, mx + mw - 3, tab_y + 27), radius=5,
                                fill=(255, 90, 180, 40), outline=(255, 90, 180, 100), width=1)
        text(mx + mw // 2, tab_y + 8, m, font=F_TINY, fill=(255, 200, 230), anchor="mt")
    else:
        text(mx + mw // 2, tab_y + 8, m, font=F_TINY, fill=(168, 156, 184), anchor="mt")

# Main panel containing the comparison slider
PY1 = tab_y + 50
PY2 = MY2 - 90
panel(MX1, PY1, MX2, PY2, fill=(8, 6, 12, 240), outline=(42, 31, 58, 255), radius=14)

# Section label
text(MX1 + 18, PY1 + 14, "RESULT", font=F_TINY, fill=(122, 107, 142))
pill_x = MX2 - 18
labels = [
    (f"24 ms", (124, 255, 158), (124, 255, 158, 30), (124, 255, 158, 60)),
    (f"160×90 chars", (124, 220, 255), (90, 200, 255, 30), (90, 200, 255, 60)),
    (f"Matrix preset", (255, 143, 204), (255, 90, 180, 30), (255, 90, 180, 80)),
]
for label, fg, bg, br in labels:
    bbox = draw.textbbox((0, 0), label, font=F_TINY)
    pw = bbox[2] - bbox[0] + 18
    ph = bbox[3] - bbox[1] + 6
    pill_x -= pw + 5
    draw.rounded_rectangle((pill_x, PY1 + 11, pill_x + pw, PY1 + 11 + ph), radius=ph // 2, fill=bg, outline=br, width=1)
    draw.text((pill_x + 9, PY1 + 14), label, font=F_TINY, fill=fg)


# ---------------------------------------------------------------------------- #
# Generate REAL ASCII output to embed
# ---------------------------------------------------------------------------- #
print("Generating real ASCII rendering for the preview…")
src_h, src_w = 320, 460
yy, xx = np.mgrid[0:src_h, 0:src_w].astype(np.float32)
cx, cy = src_w * 0.5, src_h * 0.42
dist = np.sqrt(((xx - cx) / (src_w * 0.18)) ** 2 + ((yy - cy) / (src_h * 0.22)) ** 2)
face = np.exp(-dist ** 2 * 0.8)
body_y = (yy - src_h * 0.78) / (src_h * 0.22)
body_x = (xx - cx) / (src_w * 0.28)
body = np.exp(-(body_x ** 2 + body_y ** 2) * 0.7)
sky = np.clip(1.0 - yy / src_h * 1.4, 0, 1)
ground = np.clip((yy - src_h * 0.6) / (src_h * 0.4), 0, 1)
src_r = (sky * 200 + ground * 90 + face * 220 + body * 120).clip(20, 255).astype(np.uint8)
src_g = (sky * 210 + ground * 130 + face * 180 + body * 140).clip(20, 255).astype(np.uint8)
src_b = (sky * 230 + ground * 80 + face * 150 + body * 180).clip(20, 255).astype(np.uint8)
sample = np.dstack([src_r, src_g, src_b])

toned = adjust_tonemap(sample, brightness=0.0, contrast=1.30, gamma=0.85,
                       saturation=1.0, sharpness=0.30)
chars, colors = image_to_ascii(toned, output_width=110, aspect_ratio_correction=0.50,
                                charset=DEFAULT_CHARSET, dither="None")
print(f"  char grid: {chars.shape}")
renderer = AsciiRenderer(charset=DEFAULT_CHARSET, font_size=10)
ascii_img = renderer.render(chars, colors, bg_color=(2, 10, 2),
                             fg_color=(124, 255, 158), mode="mono")
ascii_arr = np.array(ascii_img)
ascii_arr = apply_glow(ascii_arr, strength=0.4)
ascii_arr = apply_scanlines(ascii_arr, intensity=0.30)
ascii_img = Image.fromarray(ascii_arr)


# ---------------------------------------------------------------------------- #
# Comparison slider area
# ---------------------------------------------------------------------------- #
CX1, CY1 = MX1 + 18, PY1 + 46
CX2, CY2 = MX2 - 18, PY2 - 18
cw, ch = CX2 - CX1, CY2 - CY1

# Make the source image (gradient -> looks portrait-ish)
source_img = Image.fromarray(sample).resize((cw, ch), Image.LANCZOS)

# Resize ASCII to fit
asc = ascii_img
ar_a = asc.width / asc.height
ar_c = cw / ch
if ar_a > ar_c:
    new_w = cw
    new_h = int(cw / ar_a)
else:
    new_h = ch
    new_w = int(ch * ar_a)
asc = asc.resize((new_w, new_h), Image.LANCZOS)

# Paste both into canvas
ascii_canvas = Image.new("RGB", (cw, ch), (0, 0, 0))
ascii_canvas.paste(asc, ((cw - new_w) // 2, (ch - new_h) // 2))

# Composite: left half is source, right half is ASCII
split_pct = 0.5
split_x = int(cw * split_pct)

# Convert canvas to RGB for clean compositing
if canvas.mode != "RGBA":
    canvas = canvas.convert("RGBA")

# Paste ASCII full-width
canvas.paste(ascii_canvas.convert("RGBA"), (CX1, CY1))
# Then paste source on the left (clipped)
src_clip = source_img.crop((0, 0, split_x, ch))
canvas.paste(src_clip.convert("RGBA"), (CX1, CY1))

# Re-init draw on the (possibly rebuilt) canvas
draw = ImageDraw.Draw(canvas, "RGBA")

# Divider line
for i in range(ch):
    alpha = int(220 * min(1.0, max(0.0, (1 - abs((i - ch / 2) / (ch / 2)) * 1.4))))
    draw.line((CX1 + split_x, CY1 + i, CX1 + split_x + 1, CY1 + i),
              fill=(255, 255, 255, max(80, alpha)))

# Handle
hx, hy = CX1 + split_x, CY1 + ch // 2
draw.ellipse((hx - 24, hy - 24, hx + 24, hy + 24), fill=(255, 255, 255, 245),
              outline=(255, 255, 255, 60), width=4)
draw.polygon([(hx - 12, hy - 7), (hx - 12, hy + 7), (hx - 5, hy)], fill=(26, 14, 31))
draw.polygon([(hx + 12, hy - 7), (hx + 12, hy + 7), (hx + 5, hy)], fill=(26, 14, 31))

# Labels
def overlay_label(x, y, msg, fg, w=0):
    bbox = draw.textbbox((0, 0), msg, font=F_TINY)
    tw = bbox[2] - bbox[0] + 22
    th = bbox[3] - bbox[1] + 10
    draw.rounded_rectangle((x, y, x + tw, y + th), radius=6, fill=(0, 0, 0, 180))
    draw.text((x + 11, y + 5), msg, font=F_TINY, fill=fg)
    return tw

overlay_label(CX1 + 12, CY1 + 12, "ORIGINAL", (255, 255, 255))
lw = draw.textbbox((0, 0), "ASCII · MATRIX", font=F_TINY)
lw_w = lw[2] - lw[0] + 22
overlay_label(CX2 - 12 - lw_w, CY1 + 12, "ASCII · MATRIX", (124, 255, 158))

# Reveal slider strip below
RSY = CY2 + 8
draw.rounded_rectangle((CX1, RSY, CX2, RSY + 32), radius=8, fill=(22, 14, 34, 200), outline=(42, 31, 58, 255), width=1)
text(CX1 + 14, RSY + 9, "REVEAL", font=F_TINY, fill=(122, 107, 142))
slider_track_x1 = CX1 + 80
slider_track_x2 = CX2 - 60
hbar(slider_track_x1, RSY + 14, slider_track_x2 - slider_track_x1, 0.50,
     color=(255, 90, 180), bg=(42, 31, 58), height=4)
text(CX2 - 12, RSY + 9, "50%", font=F_TINY, fill=(232, 230, 240), anchor="rt")


# ---------------------------------------------------------------------------- #
# Sticky export bar
# ---------------------------------------------------------------------------- #
EBY = MY2 - 70
panel(MX1, EBY, MX2, MY2, fill=(13, 10, 20, 240), outline=(42, 31, 58, 255), radius=12)

# Three export buttons + author signature
btn_w = (MX2 - MX1 - 60 - 220) // 3
bx = MX1 + 18

# .txt
draw.rounded_rectangle((bx, EBY + 16, bx + btn_w, EBY + 54), radius=8,
                       fill=(22, 14, 34, 220), outline=(42, 31, 58, 255), width=1)
text(bx + btn_w // 2, EBY + 27, "Download .txt", font=F_BODY, fill=(232, 230, 240), anchor="mt")
bx += btn_w + 10

# .png (primary)
gradient = Image.new("RGB", (btn_w, 38), (0, 0, 0))
gd = ImageDraw.Draw(gradient)
for i in range(btn_w):
    t = i / btn_w
    c = (int(255 * (1 - t) + 140 * t),
         int(90  * (1 - t) + 90  * t),
         int(180 * (1 - t) + 255 * t))
    gd.rectangle((i, 0, i + 1, 38), fill=c)
mask = Image.new("L", (btn_w, 38), 0)
md = ImageDraw.Draw(mask)
md.rounded_rectangle((0, 0, btn_w, 38), radius=8, fill=255)
canvas.paste(gradient, (bx, EBY + 16), mask)
draw = ImageDraw.Draw(canvas, "RGBA")
text(bx + btn_w // 2, EBY + 27, "Download .png", font=F_BODY, fill=(255, 255, 255), anchor="mt")
bx += btn_w + 10

# 2x png
draw.rounded_rectangle((bx, EBY + 16, bx + btn_w, EBY + 54), radius=8,
                       fill=(22, 14, 34, 220), outline=(42, 31, 58, 255), width=1)
text(bx + btn_w // 2, EBY + 27, "Render 2× .png", font=F_BODY, fill=(232, 230, 240), anchor="mt")

# Author chip on the right
chip_x = MX2 - 220
draw.rounded_rectangle((chip_x, EBY + 18, MX2 - 18, EBY + 52), radius=18,
                       fill=(255, 90, 180, 28), outline=(255, 90, 180, 80), width=1)
draw.ellipse((chip_x + 6, EBY + 22, chip_x + 32, EBY + 48), fill=(255, 90, 180))
text(chip_x + 19, EBY + 35, "K", font=F_BODY, fill=(255, 255, 255), anchor="mm")
text(chip_x + 42, EBY + 35, "crafted by Kans", font=F_BODY, fill=(255, 200, 230), anchor="lm")


# ---------------------------------------------------------------------------- #
# Footer
# ---------------------------------------------------------------------------- #
FY = H - 70
panel(HX, FY, W - HX, H - 28, fill=(13, 10, 20, 235), outline=(42, 31, 58, 255), radius=12)
text(HX + 18, FY + 12, "Crafted with care by Kans · 2026", font=F_BODY, fill=(232, 230, 240))
text(HX + 18, FY + 30, "v1.0 · open-source · MIT", font=F_TINY, fill=(122, 107, 142))
text(W - HX - 18, FY + 12, "Palettes via lospec.com", font=F_BODY, fill=(168, 156, 184), anchor="rt")
text(W - HX - 18, FY + 30, "Built with Streamlit · NumPy · OpenCV · Pillow", font=F_TINY, fill=(122, 107, 142), anchor="rt")


# ---------------------------------------------------------------------------- #
canvas.convert("RGB").save(OUT, format="PNG", optimize=True)
print(f"\n✅ wrote {OUT}  ({os.path.getsize(OUT) // 1024} KB)")
