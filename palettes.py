"""
Color palette library + Lospec.com integration.

- BUILTIN_PALETTES: a curated bundle of popular Lospec palettes shipped
  in-process so the app works offline. Names match Lospec slugs where
  possible.
- fetch_lospec(slug): pulls any palette from the public Lospec API
  (https://lospec.com/palette-list/<slug>.json). Cached at the call
  site by Streamlit.

Palette format internally: list[tuple[int, int, int]] of RGB triples.
"""

from __future__ import annotations

from typing import List, Tuple
import json
import urllib.request

RGB = Tuple[int, int, int]


def _h(*hex_codes: str) -> List[RGB]:
    """Compact hex → RGB list helper for the bundled palettes below."""
    out: List[RGB] = []
    for h in hex_codes:
        h = h.strip().lstrip("#")
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        out.append((int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)))
    return out


# Curated palettes — all credit to original Lospec authors.
# Slugs in comments link to source: https://lospec.com/palette-list/<slug>
BUILTIN_PALETTES: dict[str, List[RGB]] = {
    "Gameboy DMG":       _h("0f380f", "306230", "8bac0f", "9bbc0f"),                                                                # gameboy
    "Iridescent Crystal": _h("9381b3", "ffd2fc", "f4f4f9", "9bf6ff", "ade8f4", "ff99c8", "fcf6bd", "d0f4de"),                       # iridescent-crystal
    "Vanilla Milkshake":  _h("28282e", "6c5671", "d9c8bf", "f98284", "b0a9e4", "accce4", "b3e3da", "feaae4", "87a889", "b0eb93", "e9f59d", "ffe6c6", "dea38b", "ffc384", "fff7a0", "fff7e4"),  # vanilla-milkshake
    "Pastel QT":          _h("cb8175", "e2a97e", "f0cf8e", "f6edcd", "a8c8a6", "6d8d8a", "655057"),                                  # pastel-qt
    "Fairydust 8":        _h("f0dab1", "e39aac", "c45d9f", "634b7d", "6461c2", "2ba9b4", "93d4b5", "f0f6e8"),                       # fairydust-8
    "Sweetie 16":         _h("1a1c2c", "5d275d", "b13e53", "ef7d57", "ffcd75", "a7f070", "38b764", "257179", "29366f", "3b5dc9", "41a6f6", "73eff7", "f4f4f4", "94b0c2", "566c86", "333c57"),  # sweetie-16
    "Endesga 32":         _h("be4a2f", "d77643", "ead4aa", "e4a672", "b86f50", "733e39", "3e2731", "a22633", "e43b44", "f77622", "feae34", "fee761", "63c74d", "3e8948", "265c42", "193c3e", "124e89", "0099db", "2ce8f5", "ffffff", "c0cbdc", "8b9bb4", "5a6988", "3a4466", "262b44", "181425", "ff0044", "68386c", "b55088", "f6757a", "e8b796", "c28569"),  # endesga-32
    "Mulfok32":           _h("5ba675", "7bc47f", "bccca6", "e7e0a8", "fcd479", "fc9e63", "fa6a4f", "d44d3a", "8e3537", "532c43", "352b42", "3a4666", "536a8c", "618cb1", "75aedb", "98d9eb", "c2eddd", "ddffe5", "ffffff", "fff7e0", "fce0a4", "ddb371", "9c6b3f", "634025", "351f12", "1a1416", "382f33", "5b454c", "8a6b6e", "ad8b8b", "d3b1a4", "f0d2c0"),  # mulfok32
    "Hydrangea 11":       _h("030710", "0e1e3a", "1a3962", "365e8f", "6798c0", "9bc6e0", "d2e7f6", "ffe8c0", "f5b070", "c2685b", "722f56"),                                                  # hydrangea-11
    "SOBEACHY8":          _h("f0c297", "cf968c", "8f5765", "52294b", "0f032b", "030f4f", "13668f", "1ba0a2"),                       # sobeachy8
    "Resurrect 64":       _h("2e222f", "3e3546", "625565", "966c6c", "ab947a", "694f62", "7f708a", "9babb2", "c7dcd0", "ffffff", "6e2727", "b33831", "ea4f36", "f57d4a", "ae2334", "e83b3b", "fb6b1d", "f79617", "f9c22b", "7a3045", "9e4539", "cd683d", "e6904e", "fbb954", "4c3e24", "676633", "a2a947", "d5e04b", "fbff86", "165a4c", "239063", "1ebc73", "91db69", "cddf6c", "313638", "374e4a", "547e64", "92a984", "b2ba90", "0b5e65", "0b8a8f", "0eaf9b", "30e1b9", "8ff8e2", "323353", "484a77", "4d65b4", "4d9be6", "8fd3ff", "45293f", "6b3e75", "905ea9", "a884f3", "eaaded", "753c54", "a24b6f", "cf657f", "ed8099", "831c5d", "c32454", "f04f78", "f68181", "fca790", "fdcbb0"),                                                                                                                                                # resurrect-64
    "Pico-8":             _h("000000", "1d2b53", "7e2553", "008751", "ab5236", "5f574f", "c2c3c7", "fff1e8", "ff004d", "ffa300", "ffec27", "00e436", "29adff", "83769c", "ff77a8", "ffccaa"),  # pico-8
    "NA16":               _h("8c8fae", "584563", "3e2137", "9a6348", "d79b7d", "f5edba", "c0c741", "647d34", "e4943a", "9d303b", "d26471", "70377f", "7ec4c1", "34859d", "17434b", "1f0e1c"),  # na16
    "AAP-64":             _h("060608", "141013", "3b1725", "73172d", "b4202a", "df3e23", "fa6a0a", "f9a31b", "ffd541", "fffc40", "d6f264", "9cdb43", "59c135", "14a02e", "1a7a3e", "24523b", "122020", "143464", "285cc4", "249fde", "20d6c7", "a6fcdb", "ffffff", "fef3c0", "fad6b8", "f5a097", "e86a73", "bc4a9b", "793a80", "403353", "242234", "221c1a", "322b28", "71413b", "bb7547", "dba463", "f4d29c", "dae0ea", "b3b9d1", "8b93af", "6d758d", "4a5462", "333941", "422433", "5b3138", "8e5252", "ba756a", "e9b5a3", "e3e6ff", "b9bffb", "849be4", "588dbe", "477d85", "23674e", "328464", "5daf8d", "92dcba", "cdf7e2", "e4d2aa", "c7b08b", "a08662", "796755", "5a4e44", "423934"),                                                                                                                                                # aap-64
    "Vaporwave":          _h("1a0030", "5b0080", "ff66cc", "00f0ff", "ffe6f4", "1a1a2e"),                                            # custom hand-tuned
    "Solarized":          _h("002b36", "073642", "586e75", "657b83", "839496", "93a1a1", "eee8d5", "fdf6e3", "b58900", "cb4b16", "dc322f", "d33682", "6c71c4", "268bd2", "2aa198", "859900"),  # solarized
}


def get_palette(name: str) -> List[RGB]:
    """Return a palette by name. Raises KeyError if unknown."""
    return BUILTIN_PALETTES[name]


def list_palette_names() -> list[str]:
    return list(BUILTIN_PALETTES.keys())


def fetch_lospec(slug: str, timeout: float = 6.0) -> List[RGB]:
    """
    Fetch any Lospec palette by its URL slug, e.g. 'iridescent-crystal'.

    Returns a list of RGB tuples. Raises on network failure.
    """
    slug = slug.strip().lower().replace(" ", "-")
    url = f"https://lospec.com/palette-list/{slug}.json"
    req = urllib.request.Request(url, headers={"User-Agent": "ascii-studio/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    colors = data.get("colors", [])
    return _h(*colors)


def install_lospec(slug: str, display_name: str | None = None) -> str:
    """
    Fetch + register a Lospec palette into the in-memory registry.
    Returns the name under which it was registered.
    """
    palette = fetch_lospec(slug)
    name = display_name or slug.replace("-", " ").title()
    BUILTIN_PALETTES[name] = palette
    return name
