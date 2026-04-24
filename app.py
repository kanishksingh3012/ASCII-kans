"""
ASCII Art Studio — Aurora edition.

Features:
- One-click style presets (Matrix, Vaporwave, Blueprint, Gameboy, …)
- Lospec palette library (16 bundled, plus live fetch from lospec.com)
- Drag-to-reveal comparison slider (custom HTML)
- Accordion sidebar grouped: Basic / Image Tuning / Color & Palette / FX / Advanced
- Sticky export bar (always visible regardless of scroll)
- Video processing with a real progress bar + frame counter
- Resolution warning when output width gets too large
- Optional background removal (rembg, gracefully hidden if unavailable)
- Tooltips on every non-obvious control

Run:    streamlit run app.py
Deploy: see README.md
"""

from __future__ import annotations

import os
import tempfile
import time

import cv2
import numpy as np
import streamlit as st
import streamlit.components.v1 as components
from PIL import Image

from ascii_engine import (
    DEFAULT_CHARSET,
    adjust_tonemap,
    ascii_to_text,
    background_removal_available,
    image_to_ascii,
    remove_background,
)
from components import (
    GLOBAL_CSS,
    comparison_slider_html,
    footer_html,
    hero_html,
)
from fx import apply_glow, apply_noise, apply_scanlines
from palettes import (
    BUILTIN_PALETTES,
    fetch_lospec,
    install_lospec,
    list_palette_names,
)
from presets import PRESETS
from renderer import AsciiRenderer
from themes import THEMES
from utils import (
    MAX_IMAGE_MB,
    MAX_VIDEO_MB,
    WIDTH_HARD_MAX,
    WIDTH_SAFE_MAX,
    hex_to_rgb,
    pil_to_bytes,
    read_image_bytes,
    rgb_to_hex,
)


# =============================================================================
# Page setup
# =============================================================================
st.set_page_config(
    page_title="ASCII Art Studio",
    page_icon="▓",
    layout="wide",
    initial_sidebar_state="expanded",
)
st.markdown(GLOBAL_CSS, unsafe_allow_html=True)


# =============================================================================
# Session state defaults
# =============================================================================
DEFAULTS = {
    "preset_active": "Matrix",
    "output_width": 160,
    "aspect_corr": 0.50,
    "brightness": 0.00,
    "contrast": 1.30,
    "gamma": 0.85,
    "sharpness": 0.30,
    "saturation": 1.00,
    "remove_bg": False,
    "remove_bg_color": "#000000",
    "theme": "Matrix Green",
    "color_mode": "mono",
    "palette_name": "Iridescent Crystal",
    "bg_color": "#020a02",
    "fg_color": "#7cff9e",
    "invert_luminance": False,
    "dither": "None",
    "scanlines": 0.30,
    "noise": 0.05,
    "glow": 0.40,
    "charset": DEFAULT_CHARSET,
    "font_size": 12,
    "view_mode": "Compare",
}
for k, v in DEFAULTS.items():
    st.session_state.setdefault(k, v)


def apply_preset(name: str) -> None:
    """Write every key from PRESETS[name].config into session state."""
    cfg = PRESETS[name]["config"]
    for k, v in cfg.items():
        st.session_state[k] = v
    st.session_state["preset_active"] = name


# =============================================================================
# Hero
# =============================================================================
st.markdown(hero_html(), unsafe_allow_html=True)


# =============================================================================
# Preset gallery (above the fold so users can one-click into a look)
# =============================================================================
st.markdown(
    "<div style='font-size:11px; letter-spacing:0.12em; color:#7a6b8e;"
    " text-transform:uppercase; margin:0.4rem 0 0.5rem;'>One-click presets</div>",
    unsafe_allow_html=True,
)

preset_cols = st.columns(len(PRESETS), gap="small")
for col, (pname, pdata) in zip(preset_cols, PRESETS.items()):
    with col:
        active = (st.session_state["preset_active"] == pname)
        # Visual preview chip — pure HTML for tighter styling than st.button alone
        swatch_style = (
            f"background:{pdata['swatch_bg']}; color:{pdata['swatch_fg']};"
            if pdata["swatch_fg"] != "linear-gradient"
            else "background:linear-gradient(135deg,#ff5ab4,#8c5aff,#50c8ff); color:#fff;"
        )
        st.markdown(
            f"""<div class="preset-card{' active' if active else ''}">
            <div class="swatch" style="{swatch_style}">{pname[:3].upper()}</div>
            <div class="name">{pname}</div>
            <div class="tagline">{pdata['tagline']}</div>
            </div>""",
            unsafe_allow_html=True,
        )
        if st.button(
            "Apply" if not active else "Active ✓",
            key=f"preset_{pname}",
            use_container_width=True,
            type="primary" if active else "secondary",
        ):
            apply_preset(pname)
            st.rerun()


# =============================================================================
# Sidebar — accordion-grouped settings
# =============================================================================
with st.sidebar:
    st.markdown(
        "<div style='display:flex; align-items:center; gap:9px; padding:6px 0 14px;'>"
        "<div style='width:10px; height:10px; background:linear-gradient(135deg,#ff5ab4,#8c5aff); border-radius:50%;'></div>"
        "<div style='font-size:13px; font-weight:600; letter-spacing:-0.01em;'>Studio settings</div>"
        "</div>",
        unsafe_allow_html=True,
    )

    # ---- Basic --------------------------------------------------------------
    with st.expander("Basic", expanded=True):
        st.session_state["output_width"] = st.slider(
            "Output width (chars)", 60, WIDTH_HARD_MAX, st.session_state["output_width"], 10,
            help="More columns = more detail but slower. Above ~240 may stutter on slow machines.",
        )
        if st.session_state["output_width"] > WIDTH_SAFE_MAX:
            st.warning(
                f"Width {st.session_state['output_width']} is past the safe range "
                f"({WIDTH_SAFE_MAX}). Preview may lag.",
                icon="⚠",
            )

        st.session_state["aspect_corr"] = st.slider(
            "Aspect-ratio correction", 0.30, 0.90, st.session_state["aspect_corr"], 0.05,
            help="Fixes the 'stretched' look caused by tall monospace cells. 0.5 is the classic default.",
        )
        st.session_state["font_size"] = st.slider(
            "Render font size (px)", 8, 22, st.session_state["font_size"], 1,
            help="Affects the rendered PNG/MP4 size only — not the text-grid resolution.",
        )

    # ---- Image tuning -------------------------------------------------------
    with st.expander("Image tuning", expanded=True):
        st.session_state["brightness"] = st.slider(
            "Brightness", -0.50, 0.50, st.session_state["brightness"], 0.05,
            help="Adds light to every pixel. Negative darkens.",
        )
        st.session_state["contrast"] = st.slider(
            "Contrast", 0.50, 2.00, st.session_state["contrast"], 0.05,
            help="Multiplies distance from mid-grey. Higher = punchier.",
        )
        st.session_state["gamma"] = st.slider(
            "Gamma", 0.40, 2.50, st.session_state["gamma"], 0.05,
            help="Mid-tone curve. <1 darkens midtones, >1 brightens them.",
        )
        st.session_state["sharpness"] = st.slider(
            "Sharpness", 0.00, 1.00, st.session_state["sharpness"], 0.05,
            help="Unsharp-mask amount applied before luminance mapping.",
        )
        st.session_state["saturation"] = st.slider(
            "Saturation", 0.00, 2.00, st.session_state["saturation"], 0.05,
            help="0 = greyscale, 1 = unchanged, 2 = supersaturated.",
        )

    # ---- Subject (background removal) --------------------------------------
    with st.expander("Subject", expanded=False):
        if background_removal_available():
            st.session_state["remove_bg"] = st.toggle(
                "Remove background", value=st.session_state["remove_bg"],
                help="Uses a small neural model (rembg) to isolate the subject.",
            )
            if st.session_state["remove_bg"]:
                st.session_state["remove_bg_color"] = st.color_picker(
                    "Replace bg with", st.session_state["remove_bg_color"],
                    help="Solid colour to drop in behind the subject.",
                )
        else:
            st.info(
                "Background removal needs the optional `rembg` package. "
                "Install with `pip install rembg` to enable.",
                icon="ℹ",
            )

    # ---- Color & palette ---------------------------------------------------
    with st.expander("Color & palette", expanded=True):
        theme_keys = list(THEMES.keys())
        theme_idx = theme_keys.index(st.session_state["theme"]) if st.session_state["theme"] in theme_keys else 0
        st.session_state["theme"] = st.selectbox("Color engine", theme_keys, index=theme_idx)
        theme = THEMES[st.session_state["theme"]]
        st.session_state["color_mode"] = theme["mode"]
        st.caption(theme["description"])

        if theme["mode"] == "mono":
            c1, c2 = st.columns(2)
            with c1:
                st.session_state["bg_color"] = st.color_picker(
                    "Background", st.session_state["bg_color"]
                )
            with c2:
                fg_default = (
                    st.session_state["fg_color"] if theme["fg"] is None
                    else rgb_to_hex(theme["fg"])
                )
                st.session_state["fg_color"] = st.color_picker("Foreground", fg_default)

        elif theme["mode"] == "color":
            st.session_state["bg_color"] = st.color_picker(
                "Backdrop", st.session_state["bg_color"],
                help="Glyph alpha is composited over this colour.",
            )

        elif theme["mode"] == "palette":
            pal_names = list_palette_names()
            cur = st.session_state.get("palette_name", pal_names[0])
            if cur not in pal_names:
                cur = pal_names[0]
            st.session_state["palette_name"] = st.selectbox(
                "Palette", pal_names, index=pal_names.index(cur),
                help="Bundled Lospec palettes. Add more from lospec.com below.",
            )
            # Visual swatch row
            pal = BUILTIN_PALETTES[st.session_state["palette_name"]]
            swatch_html = "<div style='display:flex; flex-wrap:wrap; gap:2px; margin:6px 0 10px;'>"
            for r, g, b in pal[:32]:
                swatch_html += (
                    f"<div style='width:14px; height:14px; border-radius:2px;"
                    f" background:rgb({r},{g},{b});'></div>"
                )
            swatch_html += "</div>"
            st.markdown(swatch_html, unsafe_allow_html=True)

            with st.popover("+ Import from lospec.com"):
                slug = st.text_input(
                    "Palette slug",
                    placeholder="e.g. iridescent-crystal",
                    help="The last part of a lospec.com/palette-list/<slug> URL.",
                )
                if st.button("Fetch palette", use_container_width=True) and slug:
                    try:
                        name = install_lospec(slug)
                        st.session_state["palette_name"] = name
                        st.success(f"Imported '{name}' ({len(BUILTIN_PALETTES[name])} colors).")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Could not fetch '{slug}': {e}")

        st.session_state["invert_luminance"] = st.checkbox(
            "Invert luminance",
            value=st.session_state["invert_luminance"],
            help="Useful for dark-on-light themes.",
        )

    # ---- Visual FX ---------------------------------------------------------
    with st.expander("Visual FX", expanded=False):
        st.session_state["scanlines"] = st.slider(
            "CRT scanlines", 0.00, 0.60, st.session_state["scanlines"], 0.05,
            help="Darkens every other row to mimic CRT phosphor lines.",
        )
        st.session_state["noise"] = st.slider(
            "Grain / noise", 0.00, 0.20, st.session_state["noise"], 0.01,
            help="Gaussian noise. Pairs well with retro themes.",
        )
        st.session_state["glow"] = st.slider(
            "Phosphor glow", 0.00, 0.80, st.session_state["glow"], 0.05,
            help="Soft bloom from a Gaussian-blurred copy.",
        )

    # ---- Expert tuning -----------------------------------------------------
    with st.expander("Expert tuning", expanded=False):
        st.session_state["dither"] = st.selectbox(
            "Dithering", ["None", "Bayer", "Floyd-Steinberg"],
            index=["None", "Bayer", "Floyd-Steinberg"].index(st.session_state["dither"]),
            help="Adds patterned noise to break up flat regions. FS is slower but smoother.",
        )
        st.session_state["charset"] = st.text_area(
            "Character ramp (dense → sparse)",
            value=st.session_state["charset"], height=80,
            help="First char maps to brightest pixel on dark themes. Last char to darkest.",
        )
        if len(st.session_state["charset"]) < 2:
            st.warning("Charset too short; using the default.")
            st.session_state["charset"] = DEFAULT_CHARSET

    st.caption("Made by **Kans** · v1.0")


# =============================================================================
# Cached resources
# =============================================================================
@st.cache_resource(max_entries=8, show_spinner=False)
def get_renderer(charset_str: str, font_size_: int) -> AsciiRenderer:
    return AsciiRenderer(charset=charset_str, font_size=font_size_)


def convert_frame(rgb: np.ndarray, renderer: AsciiRenderer) -> tuple[np.ndarray, np.ndarray]:
    """End-to-end pipeline: bg removal → tonemap → ascii grid → render → FX."""
    if st.session_state["remove_bg"] and background_removal_available():
        rgb = remove_background(rgb, hex_to_rgb(st.session_state["remove_bg_color"]))

    rgb = adjust_tonemap(
        rgb,
        brightness=st.session_state["brightness"],
        contrast=st.session_state["contrast"],
        gamma=st.session_state["gamma"],
        saturation=st.session_state["saturation"],
        sharpness=st.session_state["sharpness"],
    )

    char_grid, color_grid = image_to_ascii(
        rgb,
        output_width=st.session_state["output_width"],
        charset=st.session_state["charset"],
        aspect_ratio_correction=st.session_state["aspect_corr"],
        invert=st.session_state["invert_luminance"],
        dither=st.session_state["dither"],
    )

    theme = THEMES[st.session_state["theme"]]
    palette = (
        BUILTIN_PALETTES.get(st.session_state["palette_name"])
        if theme["mode"] == "palette" else None
    )
    bg = hex_to_rgb(st.session_state["bg_color"]) if theme["mode"] != "color" else hex_to_rgb(st.session_state["bg_color"])
    fg = hex_to_rgb(st.session_state["fg_color"]) if theme["mode"] == "mono" else None

    img = renderer.render(
        char_grid, color_grid,
        bg_color=bg, fg_color=fg,
        mode=theme["mode"], palette=palette,
    )
    arr = np.array(img)

    if st.session_state["glow"] > 0:
        arr = apply_glow(arr, strength=st.session_state["glow"])
    if st.session_state["scanlines"] > 0:
        arr = apply_scanlines(arr, intensity=st.session_state["scanlines"])
    if st.session_state["noise"] > 0:
        arr = apply_noise(arr, amount=st.session_state["noise"])
    return arr, char_grid


# =============================================================================
# Main stage
# =============================================================================
tab_image, tab_video, tab_about = st.tabs(["Image", "Video", "About"])


# ---------------- IMAGE TAB --------------------------------------------------
with tab_image:
    upload_col, view_col = st.columns([0.32, 0.68], gap="medium")

    with upload_col:
        st.markdown('<div class="section-card"><div class="label">Source</div>', unsafe_allow_html=True)
        img_file = st.file_uploader(
            f"JPG · PNG · WEBP — max {MAX_IMAGE_MB} MB",
            type=["jpg", "jpeg", "png", "webp", "bmp"],
            accept_multiple_files=False,
            label_visibility="collapsed",
            key="image_uploader",
        )
        use_sample = st.checkbox("Use sample image", value=(img_file is None))
        st.markdown("</div>", unsafe_allow_html=True)

        source_rgb: np.ndarray | None = None
        err: str | None = None
        if img_file is not None:
            raw = img_file.read()
            if len(raw) > MAX_IMAGE_MB * 1024 * 1024:
                err = f"Image too large (>{MAX_IMAGE_MB} MB)."
            else:
                try:
                    source_rgb = read_image_bytes(raw)
                except ValueError as e:
                    err = str(e)
        elif use_sample:
            yy, xx = np.meshgrid(np.arange(360), np.arange(640), indexing="ij")
            r = ((xx * 255) // 640).astype(np.uint8)
            g = ((yy * 255) // 360).astype(np.uint8)
            b = (180 - ((xx + yy) % 180)).astype(np.uint8)
            source_rgb = np.dstack([r, g, b])

        if err:
            st.error(err, icon="🚫")
        if source_rgb is not None:
            st.markdown('<div class="section-card"><div class="label">Live preview</div>', unsafe_allow_html=True)
            st.image(source_rgb, caption=None, use_container_width=True)
            st.markdown(
                f'<div style="margin-top:6px; font-size:10.5px; color:#7a6b8e;">'
                f'{source_rgb.shape[1]} × {source_rgb.shape[0]} px</div>',
                unsafe_allow_html=True,
            )
            st.markdown("</div>", unsafe_allow_html=True)

    with view_col:
        st.markdown(
            '<div class="section-card" style="padding-bottom:8px;"><div class="label" style="display:flex; justify-content:space-between;">'
            '<span>Result</span><span>'
            f'<span class="pill brand">{st.session_state["preset_active"]}</span>'
            f'<span class="pill">{st.session_state["output_width"]}c</span>'
            '</span></div>',
            unsafe_allow_html=True,
        )

        if source_rgb is None:
            st.info("Upload an image or tick **Use sample image** in the left panel.", icon="📂")
            st.markdown("</div>", unsafe_allow_html=True)
        else:
            view_mode = st.radio(
                "View",
                ["Compare", "Side-by-side", "Result only"],
                index=["Compare", "Side-by-side", "Result only"].index(st.session_state["view_mode"]),
                horizontal=True,
                label_visibility="collapsed",
            )
            st.session_state["view_mode"] = view_mode

            t0 = time.time()
            renderer = get_renderer(st.session_state["charset"], st.session_state["font_size"])
            with st.spinner("Rendering…"):
                out_arr, char_grid = convert_frame(source_rgb, renderer)
            render_ms = (time.time() - t0) * 1000

            ascii_pil = Image.fromarray(out_arr)
            source_pil = Image.fromarray(source_rgb)

            if view_mode == "Compare":
                # Pad both images to same dimensions for the slider
                target_h = 420
                ratio = target_h / max(ascii_pil.height, source_pil.height)
                ap = ascii_pil.resize(
                    (int(ascii_pil.width * ratio), int(ascii_pil.height * ratio)),
                    Image.LANCZOS,
                )
                sp = source_pil.resize(
                    (int(source_pil.width * (target_h / source_pil.height)), target_h),
                    Image.LANCZOS,
                )
                components.html(
                    comparison_slider_html(sp, ap, height=target_h),
                    height=target_h + 24,
                )
            elif view_mode == "Side-by-side":
                c1, c2 = st.columns(2)
                with c1:
                    st.markdown(
                        '<div style="font-size:10.5px; letter-spacing:0.1em; color:#a89cb8; margin-bottom:6px;">ORIGINAL</div>',
                        unsafe_allow_html=True,
                    )
                    st.image(source_rgb, use_container_width=True)
                with c2:
                    st.markdown(
                        '<div style="font-size:10.5px; letter-spacing:0.1em; color:#7cff9e; margin-bottom:6px;">ASCII</div>',
                        unsafe_allow_html=True,
                    )
                    st.image(out_arr, use_container_width=True)
            else:
                st.image(out_arr, use_container_width=True)

            st.markdown(
                f'<div style="margin-top:8px; font-size:10.5px; color:#7a6b8e;">'
                f'rendered in {render_ms:.0f} ms · {char_grid.shape[1]}×{char_grid.shape[0]} chars · '
                f'{out_arr.shape[1]}×{out_arr.shape[0]} px</div>',
                unsafe_allow_html=True,
            )
            st.markdown("</div>", unsafe_allow_html=True)

            # ---- Sticky export bar -------------------------------------------
            st.markdown(
                '<div style="position:sticky; bottom:0; z-index:99; margin-top:14px;'
                ' padding:14px 16px; background:rgba(13,10,20,0.92);'
                ' backdrop-filter:blur(18px); -webkit-backdrop-filter:blur(18px);'
                ' border:1px solid #2a1f3a; border-radius:12px;">',
                unsafe_allow_html=True,
            )
            ec1, ec2, ec3, ec4 = st.columns([1, 1, 1, 1.4], gap="small")
            with ec1:
                st.download_button(
                    "Download .txt",
                    data=ascii_to_text(char_grid),
                    file_name="ascii_art.txt",
                    mime="text/plain",
                    use_container_width=True,
                )
            with ec2:
                st.download_button(
                    "Download .png",
                    data=pil_to_bytes(ascii_pil, fmt="PNG"),
                    file_name="ascii_art.png",
                    mime="image/png",
                    type="primary",
                    use_container_width=True,
                )
            with ec3:
                if st.button("Render 2× .png", use_container_width=True):
                    with st.spinner("Rendering at 2× …"):
                        hi_renderer = get_renderer(st.session_state["charset"], st.session_state["font_size"] * 2)
                        hi_arr, _ = convert_frame(source_rgb, hi_renderer)
                    st.session_state["_hi_png"] = pil_to_bytes(Image.fromarray(hi_arr), fmt="PNG")
                if "_hi_png" in st.session_state:
                    st.download_button(
                        "↓ 2× ready",
                        data=st.session_state["_hi_png"],
                        file_name="ascii_art_2x.png",
                        mime="image/png",
                        use_container_width=True,
                    )
            with ec4:
                st.markdown(
                    '<div style="display:flex; align-items:center; justify-content:flex-end; height:100%;'
                    ' font-size:11px; color:#7a6b8e;">'
                    'crafted by <span style="color:#ff8fcc; font-weight:500; margin-left:5px;">Kans</span>'
                    '</div>',
                    unsafe_allow_html=True,
                )
            st.markdown("</div>", unsafe_allow_html=True)


# ---------------- VIDEO TAB --------------------------------------------------
with tab_video:
    st.markdown('<div class="section-card"><div class="label">Source video</div>', unsafe_allow_html=True)
    st.caption(
        f"MP4 · MOV · WEBM · MKV · AVI — max {MAX_VIDEO_MB} MB. "
        "Short clips (<15s) render fastest."
    )
    vid_file = st.file_uploader(
        "Upload",
        type=["mp4", "mov", "webm", "mkv", "avi"],
        label_visibility="collapsed",
        key="video_uploader",
    )
    max_seconds = st.slider(
        "Max duration to process (s)", 2, 60, 10, 1,
        help="Caps the number of frames rendered. Source FPS is preserved.",
    )
    st.markdown("</div>", unsafe_allow_html=True)

    process_btn = st.button(
        "Process and preview",
        type="primary",
        disabled=vid_file is None,
        use_container_width=True,
    )

    if process_btn and vid_file is not None:
        from video_processor import process_video

        raw = vid_file.read()
        if len(raw) > MAX_VIDEO_MB * 1024 * 1024:
            st.error(f"Video too large. Keep it under {MAX_VIDEO_MB} MB.", icon="🚫")
            st.stop()

        suffix = os.path.splitext(vid_file.name)[1] or ".mp4"
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as in_tmp:
            in_tmp.write(raw)
            input_path = in_tmp.name
        out_path = tempfile.NamedTemporaryFile(delete=False, suffix=".mp4").name

        probe = cv2.VideoCapture(input_path)
        src_fps = probe.get(cv2.CAP_PROP_FPS) or 30.0
        total = int(probe.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        probe.release()
        max_frames = (
            min(total, int(max_seconds * src_fps)) if total else int(max_seconds * src_fps)
        )

        progress = st.progress(0.0, text="Warming up…")
        counter = st.empty()
        t0 = time.time()
        renderer = get_renderer(st.session_state["charset"], st.session_state["font_size"])

        def _fn(rgb: np.ndarray) -> np.ndarray:
            arr, _ = convert_frame(rgb, renderer)
            return arr

        def _progress(frac: float, n: int, total_: int) -> None:
            elapsed = time.time() - t0
            eta = elapsed / max(frac, 1e-6) * (1 - frac)
            progress.progress(
                frac,
                text=f"Frame {n} / {total_}  ·  ETA {eta:.0f}s",
            )

        try:
            stats = process_video(
                input_path=input_path, output_path=out_path,
                frame_fn=_fn, progress_cb=_progress, max_frames=max_frames,
            )
        except Exception as e:
            st.error(f"Video processing failed: {e}", icon="🚫")
            st.stop()
        finally:
            try: os.unlink(input_path)
            except OSError: pass

        dt = time.time() - t0
        progress.progress(1.0, text=f"Done in {dt:.1f}s")
        counter.success(
            f"Rendered {stats['frames']} frames @ {stats['fps']:.1f} fps "
            f"→ {stats['size'][0]}×{stats['size'][1]}",
            icon="✓",
        )

        with open(out_path, "rb") as f:
            video_bytes = f.read()
        st.video(video_bytes)
        st.download_button(
            "Download .mp4",
            data=video_bytes, file_name="ascii_art.mp4", mime="video/mp4",
            type="primary", use_container_width=True,
        )


# ---------------- ABOUT TAB --------------------------------------------------
with tab_about:
    st.markdown(
        f"""
### How it works
Each pixel's luminance is mapped to a character from a customizable
ramp ordered by visual density. Tonemap (brightness/contrast/gamma/
saturation/sharpness) is applied first; optional dithering breaks up
flat regions; the image is then downscaled with an aspect-ratio
correction so output isn't vertically stretched; finally the character
grid is rendered by compositing pre-rasterized glyph masks.

All steps are vectorized NumPy — even the per-glyph mask gather.
Video is streaming, so RAM usage is bounded regardless of clip length.

### One-click presets
{len(PRESETS)} presets bundle theme + tuning + FX so you don't have to
fiddle with gamma manually. Pick a preset, then nudge any slider — the
preset card stays highlighted until you switch.

### Lospec palettes
{len(BUILTIN_PALETTES)} palettes ship in-process. Add any others by
slug from [lospec.com/palette-list](https://lospec.com/palette-list)
in the sidebar's **Color & palette** panel.

### Tips
- For **detail**: increase Output Width and decrease Font Size.
- For **print**: use **Render 2×** in the export bar.
- For **video**: keep width ≤ 180 and clips under 15s on free hosts.
- If the output looks vertically stretched: nudge **Aspect-ratio
  correction** down. If squashed: up.

### Limits
- Image upload: {MAX_IMAGE_MB} MB · longest side auto-scaled to 4096 px
- Video upload: {MAX_VIDEO_MB} MB · user-selectable duration cap
- Safe output width: ≤ {WIDTH_SAFE_MAX} chars (hard max {WIDTH_HARD_MAX})

Built with Streamlit · NumPy · OpenCV · Pillow.
Background removal via [rembg](https://github.com/danielgatis/rembg) (optional).
""",
        unsafe_allow_html=False,
    )


# =============================================================================
# Footer
# =============================================================================
st.markdown(footer_html("Kans"), unsafe_allow_html=True)
