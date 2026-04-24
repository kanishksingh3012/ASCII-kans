"""
Post-processing visual effects: scanlines, grain, phosphor glow.
All take and return RGB uint8 arrays so they stack freely.
"""

from __future__ import annotations

import numpy as np
import cv2


def apply_scanlines(img: np.ndarray, intensity: float = 0.35, period: int = 2) -> np.ndarray:
    if intensity <= 0:
        return img
    mask = np.ones(img.shape[0], dtype=np.float32)
    mask[::period] = max(0.0, 1.0 - float(intensity))
    out = img.astype(np.float32) * mask[:, None, None]
    return np.clip(out, 0, 255).astype(np.uint8)


def apply_noise(img: np.ndarray, amount: float = 0.08, monochrome: bool = True) -> np.ndarray:
    if amount <= 0:
        return img
    rng = np.random.default_rng()
    sigma = float(amount) * 255.0
    if monochrome:
        n = rng.normal(0, sigma, img.shape[:2]).astype(np.float32)[..., None]
    else:
        n = rng.normal(0, sigma, img.shape).astype(np.float32)
    out = img.astype(np.float32) + n
    return np.clip(out, 0, 255).astype(np.uint8)


def apply_glow(img: np.ndarray, strength: float = 0.3, sigma: float = 2.0) -> np.ndarray:
    if strength <= 0:
        return img
    blur = cv2.GaussianBlur(img, (0, 0), sigmaX=sigma, sigmaY=sigma)
    out = img.astype(np.float32) + blur.astype(np.float32) * float(strength)
    return np.clip(out, 0, 255).astype(np.uint8)


def apply_vignette(img: np.ndarray, strength: float = 0.3) -> np.ndarray:
    if strength <= 0:
        return img
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cy, cx = h / 2.0, w / 2.0
    dist = np.sqrt(((xx - cx) / cx) ** 2 + ((yy - cy) / cy) ** 2)
    mask = np.clip(1.0 - dist * float(strength), 0.0, 1.0)
    out = img.astype(np.float32) * mask[..., None]
    return np.clip(out, 0, 255).astype(np.uint8)
