"""
Character-grid → PIL image renderer (with palette mode).

Strategy
--------
1. Pre-rasterize every unique glyph in the charset into a grayscale mask
   tensor (N, char_h, char_w) at construction time.
2. At render time, build a uint32 code-point grid from the character grid
   and use it as a fancy index into the mask stack — one NumPy gather
   produces every glyph tile in (H, W, ch, cw).
3. Reshape into a full alpha mask, then alpha-composite over the
   background using either:
     - mono mode:    flat fg color
     - color mode:   per-cell RGB upsampled by np.repeat
     - palette mode: per-cell RGB snapped to nearest palette neighbour
"""

from __future__ import annotations

import os
from typing import List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont

RGB = Tuple[int, int, int]


FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/Library/Fonts/Menlo.ttc",
    "/System/Library/Fonts/Menlo.ttc",
    "/System/Library/Fonts/Monaco.ttf",
    "C:\\Windows\\Fonts\\consola.ttf",
    "C:\\Windows\\Fonts\\cour.ttf",
    "./fonts/DejaVuSansMono.ttf",
]


def _load_font(size: int) -> ImageFont.ImageFont:
    for path in FONT_CANDIDATES:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    try:
        import matplotlib  # type: ignore
        mpl_font = os.path.join(
            matplotlib.get_data_path(), "fonts/ttf/DejaVuSansMono.ttf"
        )
        if os.path.exists(mpl_font):
            return ImageFont.truetype(mpl_font, size)
    except Exception:
        pass
    return ImageFont.load_default()


class AsciiRenderer:
    """
    Pre-builds per-glyph masks for fast vectorized grid rendering.
    Reuse one as long as (charset, font_size) don't change.
    """

    def __init__(self, charset: str, font_size: int = 12):
        self.font = _load_font(font_size)

        try:
            self.char_w = max(1, int(round(self.font.getlength("M"))))
        except AttributeError:
            bbox = self.font.getbbox("M")
            self.char_w = max(1, bbox[2] - bbox[0])
        ascent, descent = self.font.getmetrics()
        self.char_h = max(1, ascent + descent)

        unique_chars = list(dict.fromkeys(charset))

        masks = np.zeros((len(unique_chars), self.char_h, self.char_w), dtype=np.uint8)
        for i, ch in enumerate(unique_chars):
            tile = Image.new("L", (self.char_w, self.char_h), 0)
            ImageDraw.Draw(tile).text((0, 0), ch, font=self.font, fill=255)
            masks[i] = np.array(tile)
        self.masks = masks

        max_ord = max(ord(c) for c in unique_chars)
        self.lut = np.zeros(max_ord + 1, dtype=np.int32)
        for i, ch in enumerate(unique_chars):
            self.lut[ord(ch)] = i

    def _char_grid_to_idx(self, char_grid: np.ndarray) -> np.ndarray:
        contig = np.ascontiguousarray(char_grid)
        codes = contig.view(np.uint32).reshape(contig.shape).copy()
        np.clip(codes, 0, self.lut.shape[0] - 1, out=codes)
        return self.lut[codes]

    @staticmethod
    def _quantize_color_grid(
        color_grid: np.ndarray, palette: List[RGB]
    ) -> np.ndarray:
        """Snap a (h, w, 3) color grid to its nearest palette neighbours."""
        if not palette:
            return color_grid
        pal = np.asarray(palette, dtype=np.int16)
        flat = color_grid.reshape(-1, 3).astype(np.int16)
        diff = flat[:, None, :] - pal[None, :, :]
        idx = (diff * diff).sum(axis=2).argmin(axis=1)
        return pal[idx].astype(np.uint8).reshape(color_grid.shape)

    def render(
        self,
        char_grid: np.ndarray,
        color_grid: Optional[np.ndarray],
        bg_color: RGB,
        fg_color: Optional[RGB],
        mode: str = "mono",
        palette: Optional[List[RGB]] = None,
    ) -> Image.Image:
        """
        Render a character grid to a PIL RGB image.

        mode = "mono"    → all glyphs in fg_color
        mode = "color"   → glyphs inherit color_grid
        mode = "palette" → color_grid is snapped to the given palette
        """
        H, W = char_grid.shape
        ch_h, ch_w = self.char_h, self.char_w
        out_h, out_w = H * ch_h, W * ch_w

        idx_grid = self._char_grid_to_idx(char_grid)
        tiles = self.masks[idx_grid]
        full_mask = tiles.transpose(0, 2, 1, 3).reshape(out_h, out_w)

        alpha = full_mask.astype(np.uint16)
        inv_alpha = np.uint16(255) - alpha

        bg_arr = np.array(bg_color, dtype=np.uint16).reshape(1, 1, 3)

        if mode == "mono":
            if fg_color is None:
                raise ValueError("mono mode requires fg_color.")
            fg_arr = np.array(fg_color, dtype=np.uint16).reshape(1, 1, 3)
            out = (fg_arr * alpha[..., None] + bg_arr * inv_alpha[..., None]) // 255

        elif mode in ("color", "palette"):
            if color_grid is None:
                raise ValueError(f"{mode} mode requires a color_grid.")
            cg = color_grid
            if mode == "palette":
                if not palette:
                    raise ValueError("palette mode requires a non-empty palette.")
                cg = self._quantize_color_grid(cg, palette)
            color_up = np.repeat(np.repeat(cg, ch_h, axis=0), ch_w, axis=1).astype(np.uint16)
            out = (color_up * alpha[..., None] + bg_arr * inv_alpha[..., None]) // 255

        else:
            raise ValueError(f"unknown render mode: {mode!r}")

        return Image.fromarray(out.astype(np.uint8), mode="RGB")
