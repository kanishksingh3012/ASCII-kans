"""
Theme presets (color engines).

Presets in presets.py bundle these with tuning + FX; this file just
defines the underlying color engines the user can pick directly.
"""

THEMES: dict[str, dict] = {
    "Matrix Green": {
        "bg": (0, 8, 0), "fg": (0, 255, 70),
        "mode": "mono", "invert_luminance": False,
        "description": "Phosphor green on black.",
    },
    "Amber Terminal": {
        "bg": (16, 10, 0), "fg": (255, 176, 0),
        "mode": "mono", "invert_luminance": False,
        "description": "Vintage VT100 amber glow.",
    },
    "Synthwave Pink": {
        "bg": (18, 0, 40), "fg": (255, 60, 220),
        "mode": "mono", "invert_luminance": False,
        "description": "Neon magenta over deep indigo.",
    },
    "Monochrome Dark": {
        "bg": (10, 10, 10), "fg": (230, 230, 230),
        "mode": "mono", "invert_luminance": False,
        "description": "Classic light-on-dark.",
    },
    "Monochrome Light": {
        "bg": (245, 245, 245), "fg": (18, 18, 18),
        "mode": "mono", "invert_luminance": True,
        "description": "Newsprint dark-on-light.",
    },
    "True Color": {
        "bg": (0, 0, 0), "fg": None,
        "mode": "color", "invert_luminance": False,
        "description": "Every character inherits the source pixel's RGB.",
    },
    "Palette": {
        "bg": (0, 0, 0), "fg": None,
        "mode": "palette", "invert_luminance": False,
        "description": "Snap to a Lospec palette.",
    },
    "Custom": {
        "bg": (10, 10, 10), "fg": (230, 230, 230),
        "mode": "mono", "invert_luminance": False,
        "description": "Pick your own bg / fg.",
    },
}
