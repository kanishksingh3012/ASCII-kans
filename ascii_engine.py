"""
Vectorized image → ASCII conversion engine.

The engine is decoupled from rendering: it turns an RGB image into a 2-D
grid of characters plus a matching grid of source colors. Renderers
consume that grid. This split keeps pixel math fully vectorized and lets
us reuse the same output for .txt, .png, and .mp4 export.

This module also handles all source-image preprocessing: tonemap,
sharpness, saturation, dithering, palette quantization, and optional
background removal.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

import numpy as np
import cv2

# Paul Bourke-style luminance ramp, ordered DENSEST → SPARSEST.
DEFAULT_CHARSET = (
    "$@B%8&WM#*oahkbdpqwmZO0QLCJUYXzcvunxrjft/"
    "\\|()1{}[]?-_+~<>i!lI;:,\"^`'. "
)

RGB = Tuple[int, int, int]


# --------------------------------------------------------------------------- #
# Tonemap & color preprocessing
# --------------------------------------------------------------------------- #
def adjust_tonemap(
    img_rgb: np.ndarray,
    brightness: float = 0.0,
    contrast: float = 1.0,
    gamma: float = 1.0,
    saturation: float = 1.0,
    sharpness: float = 0.0,
) -> np.ndarray:
    """
    Apply brightness/contrast/gamma/saturation/sharpness in one pass.

    All inputs are normalized:
      brightness ∈ [-1, 1] (additive)
      contrast   ∈ [0.5, 2] (mid-grey pivot)
      gamma      ∈ [0.4, 2.5] (1.0 = identity)
      saturation ∈ [0, 2] (1.0 = identity, 0 = greyscale)
      sharpness  ∈ [0, 1] (unsharp-mask amount)
    """
    f = img_rgb.astype(np.float32, copy=False) / 255.0

    # contrast around mid-grey, then brightness
    f = (f - 0.5) * contrast + 0.5
    f = f + brightness
    np.clip(f, 0.0, 1.0, out=f)

    # gamma
    if not np.isclose(gamma, 1.0):
        np.power(f, 1.0 / gamma, out=f)

    # saturation: blend with luminance
    if not np.isclose(saturation, 1.0):
        gray = (0.299 * f[..., 0] + 0.587 * f[..., 1] + 0.114 * f[..., 2])[..., None]
        f = gray + (f - gray) * saturation
        np.clip(f, 0.0, 1.0, out=f)

    out = (f * 255.0).astype(np.uint8)

    # sharpness via unsharp mask (cheap and good for downscaled previews)
    if sharpness > 0:
        blurred = cv2.GaussianBlur(out, (0, 0), sigmaX=1.2, sigmaY=1.2)
        amount = float(sharpness) * 1.5
        out = cv2.addWeighted(out, 1 + amount, blurred, -amount, 0)

    return out


# --------------------------------------------------------------------------- #
# Background removal (optional, lazy-loaded)
# --------------------------------------------------------------------------- #
_REMBG_SESSION = None
_REMBG_AVAILABLE: Optional[bool] = None


def background_removal_available() -> bool:
    """True if the optional rembg dependency can be imported successfully."""
    global _REMBG_AVAILABLE
    if _REMBG_AVAILABLE is not None:
        return _REMBG_AVAILABLE
    try:
        import rembg  # noqa: F401
        _REMBG_AVAILABLE = True
    except Exception:
        _REMBG_AVAILABLE = False
    return _REMBG_AVAILABLE


def remove_background(
    img_rgb: np.ndarray, bg_color: RGB = (0, 0, 0)
) -> np.ndarray:
    """
    Run rembg on `img_rgb` and composite the foreground over `bg_color`.

    Falls back to returning the input unchanged if rembg isn't installed
    or model loading fails — the caller should keep the UI usable in
    that case.
    """
    if not background_removal_available():
        return img_rgb
    try:
        global _REMBG_SESSION
        from rembg import new_session, remove
        if _REMBG_SESSION is None:
            # u2netp is the smallest model; first call downloads ~5MB
            _REMBG_SESSION = new_session("u2netp")
        rgba = remove(img_rgb, session=_REMBG_SESSION)  # H, W, 4 uint8
    except Exception:
        return img_rgb

    if rgba.ndim != 3 or rgba.shape[2] != 4:
        return img_rgb

    alpha = rgba[..., 3:4].astype(np.float32) / 255.0
    fg = rgba[..., :3].astype(np.float32)
    bg = np.array(bg_color, dtype=np.float32).reshape(1, 1, 3)
    out = fg * alpha + bg * (1.0 - alpha)
    return out.astype(np.uint8)


# --------------------------------------------------------------------------- #
# Dithering
# --------------------------------------------------------------------------- #
def _bayer_matrix(n: int = 8) -> np.ndarray:
    """Generate an n×n Bayer threshold matrix (recursive doubling)."""
    M = np.array([[0, 2], [3, 1]], dtype=np.float32)
    while M.shape[0] < n:
        M = np.block([
            [4 * M,     4 * M + 2],
            [4 * M + 3, 4 * M + 1],
        ])
    return M / (M.size) - 0.5


def apply_dither_to_luminance(gray: np.ndarray, mode: str) -> np.ndarray:
    """
    Apply ordered (Bayer) or error-diffusion (Floyd-Steinberg) dithering
    to a [0, 1] greyscale array, returning the same shape and range.
    """
    if mode == "Bayer":
        h, w = gray.shape
        m = _bayer_matrix(8)
        tile = np.tile(m, (h // 8 + 1, w // 8 + 1))[:h, :w]
        return np.clip(gray + tile * 0.18, 0.0, 1.0)

    if mode == "Floyd-Steinberg":
        # Quantize to 8 levels with FS error diffusion. This Python loop
        # is unavoidable for true error diffusion, but at 160-cols-wide
        # ASCII grids it's fast enough to stay interactive.
        levels = 8
        out = gray.copy()
        h, w = out.shape
        for y in range(h):
            for x in range(w):
                old = out[y, x]
                new = round(old * (levels - 1)) / (levels - 1)
                out[y, x] = new
                err = old - new
                if x + 1 < w:
                    out[y, x + 1] += err * 7 / 16
                if y + 1 < h:
                    if x > 0:
                        out[y + 1, x - 1] += err * 3 / 16
                    out[y + 1, x] += err * 5 / 16
                    if x + 1 < w:
                        out[y + 1, x + 1] += err * 1 / 16
        return np.clip(out, 0.0, 1.0)

    return gray  # "None"


# --------------------------------------------------------------------------- #
# Palette quantization
# --------------------------------------------------------------------------- #
def quantize_to_palette(img_rgb: np.ndarray, palette: List[RGB]) -> np.ndarray:
    """
    Snap every pixel to its nearest neighbour in `palette` (Euclidean RGB).
    Vectorized — no Python loop over pixels.
    """
    if not palette:
        return img_rgb
    pal = np.asarray(palette, dtype=np.int16)              # (P, 3)
    flat = img_rgb.reshape(-1, 3).astype(np.int16)         # (N, 3)
    # Squared distances (N, P) — fine for palettes up to a few hundred entries
    diff = flat[:, None, :] - pal[None, :, :]              # (N, P, 3)
    dist2 = (diff * diff).sum(axis=2)                       # (N, P)
    idx = dist2.argmin(axis=1)                              # (N,)
    return pal[idx].astype(np.uint8).reshape(img_rgb.shape)


# --------------------------------------------------------------------------- #
# Image → ASCII grid
# --------------------------------------------------------------------------- #
def image_to_ascii(
    img_rgb: np.ndarray,
    output_width: int,
    charset: str = DEFAULT_CHARSET,
    aspect_ratio_correction: float = 0.5,
    invert: bool = False,
    dither: str = "None",
) -> tuple[np.ndarray, np.ndarray]:
    """
    Convert an RGB image into an ASCII character grid.

    Parameters
    ----------
    img_rgb : (H, W, 3) uint8
    output_width : target number of character columns
    charset : dense-to-sparse glyph ramp
    aspect_ratio_correction : ~0.5 compensates for tall monospace cells
    invert : if True, bright pixels map to sparse glyphs
    dither : "None" | "Bayer" | "Floyd-Steinberg"

    Returns
    -------
    char_grid  : (h', w')   dtype '<U1'  — ASCII characters
    color_grid : (h', w', 3) uint8       — resized RGB source per cell
    """
    if img_rgb.ndim != 3 or img_rgb.shape[2] != 3:
        raise ValueError("image_to_ascii expects an RGB image of shape (H, W, 3).")

    output_width = max(20, int(output_width))
    h, w = img_rgb.shape[:2]
    new_w = output_width
    new_h = max(1, int(h * (new_w / w) * aspect_ratio_correction))

    resized = cv2.resize(img_rgb, (new_w, new_h), interpolation=cv2.INTER_AREA)

    gray = cv2.cvtColor(resized, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
    gray = apply_dither_to_luminance(gray, dither)

    chars = np.array(list(charset))
    n = len(chars)
    if n < 2:
        raise ValueError("charset must contain at least 2 characters.")

    if invert:
        idx = gray * (n - 1)
    else:
        idx = (1.0 - gray) * (n - 1)

    idx = np.clip(idx, 0, n - 1).astype(np.int32)
    char_grid = chars[idx]

    return char_grid, resized


def ascii_to_text(char_grid: np.ndarray) -> str:
    """Flatten a character grid to a newline-joined plain-text string."""
    return "\n".join("".join(row) for row in char_grid)
