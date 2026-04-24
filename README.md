# ASCII Studio — Aurora edition

A production-grade Streamlit app for converting images and video into
luminous ASCII art. Eight one-click presets, sixteen Lospec palettes,
drag-to-reveal comparison slider, optional background removal, and a
sticky export bar — all wrapped in a custom dark UI with subtle aurora
gradients.

![Preview](preview.png)

---

## What's new in Aurora

- **One-click presets** — Matrix, Vaporwave, Blueprint, Gameboy, Amber,
  Newsprint, True Color, Synthwave. Each bundles theme + tuning + FX so
  you don't have to fiddle with gamma manually.
- **Lospec palettes** — sixteen popular palettes ship in-process; import
  any other palette by slug from
  [lospec.com/palette-list](https://lospec.com/palette-list).
- **Comparison slider** — drag across the canvas to reveal more original
  vs. more ASCII. Side-by-side and result-only modes also available.
- **Accordion sidebar** — settings grouped into Basic / Image tuning /
  Subject / Color & palette / Visual FX / Expert. No more endless scroll.
- **Sticky export bar** — `.txt` · `.png` · `.mp4` always within reach.
- **Background removal** — optional, via [rembg](https://github.com/danielgatis/rembg).
- **Sharpness, saturation, dithering** — Floyd-Steinberg and Bayer.
- **Resolution warning** — flags when output width is past the safe range.
- **Tooltips** — every non-obvious slider has a plain-English help string.
- **Real progress bar** — frame counter + ETA for video processing.

---

## Project layout

```
ascii_art_studio/
├── app.py                  # Streamlit UI (hero, presets, sidebar, tabs, sticky bar)
├── ascii_engine.py         # Vectorized image → char grid, plus tonemap/dither/bg removal
├── renderer.py             # Char grid → PIL image (mono / color / palette)
├── fx.py                   # Scanlines, grain, phosphor glow
├── themes.py               # Underlying color engines
├── presets.py              # 8 one-click style presets
├── palettes.py             # 16 bundled Lospec palettes + live fetcher
├── components.py           # Custom HTML/CSS (slider, sticky bar, hero, footer)
├── video_processor.py      # Streaming MP4 pipeline with progress callback
├── utils.py                # Safe I/O helpers + size limits
├── requirements.txt
├── packages.txt            # apt deps (DejaVu fonts)
├── .streamlit/config.toml
├── _render_preview.py      # Generates preview.png (dev-only)
├── preview.png             # ↑ what the UI looks like
└── README.md
```

---

## Run locally

Requires Python 3.10+.

```bash
git clone <your-fork-url> ascii_art_studio
cd ascii_art_studio

python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

pip install -r requirements.txt
streamlit run app.py
```

Opens at `http://localhost:8501`.

> **Lighter install (no bg removal):** comment out `rembg` and
> `onnxruntime` in `requirements.txt`. The toggle will hide itself
> automatically and a hint will appear in the sidebar.

> **Fonts on Linux:** the renderer looks for DejaVu Sans Mono. On
> Debian/Ubuntu: `sudo apt-get install fonts-dejavu-core`. macOS uses
> Menlo/Monaco; Windows uses Consolas/Courier — both auto-detected.

---

## Deploy to Streamlit Community Cloud

Streamlit Cloud auto-detects `requirements.txt`, `packages.txt`, and
`.streamlit/config.toml`.

1. Push the directory to a public GitHub repo.
2. Go to <https://share.streamlit.io>, sign in with GitHub.
3. Click **New app** → pick your repo and branch, set main file to `app.py`.
4. Hit **Deploy**. First build takes 3–4 minutes (rembg + onnxruntime are
   the slowest installs).
5. Live at `https://<user>-<repo>-app-<hash>.streamlit.app`.

To update: push to the tracked branch. Cloud rebuilds within a minute.

**Tuning knobs** for the free tier (~1 GB RAM):
- Drop `MAX_VIDEO_MB` in `utils.py` for tighter limits.
- Comment out rembg if startup is slow.
- The default `output_width` of 160 is sized for free-tier responsiveness.

---

## Deploy to Hugging Face Spaces

Spaces also reads `requirements.txt` + `packages.txt` natively.

1. Sign in at <https://huggingface.co> → **New Space**.
2. SDK: **Streamlit** · Hardware: **CPU basic** (free).
3. Clone the new Space repo and copy this project in:

   ```bash
   git clone https://huggingface.co/spaces/<user>/ascii-studio
   cd ascii-studio
   cp -r /path/to/ascii_art_studio/. .
   git add . && git commit -m "Initial commit" && git push
   ```

4. Space rebuilds automatically; live at the Space URL.

---

## Architecture notes

**Why it's fast.** The expensive part of ASCII rendering is the per-glyph
draw call. The renderer rasterizes every glyph once into a stacked mask
tensor `(N, char_h, char_w)`, then at render time:

1. The character grid (`'<U1'` dtype) is reinterpreted as `uint32` via
   `.view()` — zero-copy.
2. A pre-computed LUT maps code points → mask indices in one fancy index.
3. `self.masks[idx_grid]` gathers all glyph tiles in one NumPy op.
4. A `transpose + reshape` lays them out into the final mask canvas.
5. The final composite is uint16 multiply-add over `(H·ch, W·cw, 3)` arrays.

No Python loops over pixels or characters at any stage — which is why
video runs at interactive frame rates.

**Video is streaming.** `process_video` reads from `cv2.VideoCapture`,
runs each frame through the pipeline, writes to `cv2.VideoWriter`. RAM
usage stays bounded regardless of clip length.

**Aspect correction.** ASCII row count is
`int(src_h * (out_w / src_w) * aspect_ratio_correction)`. `0.5` matches
typical monospace font cell ratios. Exposing it as a slider lets users
tune for non-standard fonts.

**Palette quantization.** Vectorized nearest-neighbour: each pixel's
distance to every palette entry is computed in one `(N, P, 3)` broadcast,
then `argmin(axis=1)` snaps in one shot. Fast for palettes up to a few
hundred entries.

---

## Credits

- Default character ramp: Paul Bourke's classic density ramp.
- Bundled palettes: all credit to original Lospec authors. Browse and
  attribute at [lospec.com/palette-list](https://lospec.com/palette-list).
- Background removal: [rembg](https://github.com/danielgatis/rembg) by
  Daniel Gatis.
- Fonts: DejaVu Sans Mono.

---

Crafted by **Kans** · 2026 · MIT licensed.
