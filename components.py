"""
Custom HTML/CSS components used by the Streamlit UI.

Streamlit doesn't ship a comparison slider, sticky bar, or preset gallery
out of the box, so we render them inline via st.markdown(unsafe_allow_html=True)
and st.components.v1.html. Keeping them in one file makes the app.py
shorter and lets us reskin without touching app logic.
"""

from __future__ import annotations

import base64
import io
from typing import Iterable

from PIL import Image


# --------------------------------------------------------------------------- #
# Global CSS — Aurora Studio aesthetic
# --------------------------------------------------------------------------- #
GLOBAL_CSS = """
<style>
/* === Aurora gradient backdrop === */
.stApp {
  background:
    radial-gradient(ellipse at 5% 12%, rgba(255,90,180,0.18) 0%, transparent 45%),
    radial-gradient(ellipse at 92% 18%, rgba(140,90,255,0.20) 0%, transparent 50%),
    radial-gradient(ellipse at 85% 95%, rgba(90,200,255,0.15) 0%, transparent 50%),
    radial-gradient(ellipse at 15% 90%, rgba(255,150,90,0.12) 0%, transparent 50%),
    #0a0712;
}

/* === Sidebar glass === */
section[data-testid="stSidebar"] {
  background: rgba(13, 10, 20, 0.85);
  backdrop-filter: blur(28px);
  -webkit-backdrop-filter: blur(28px);
  border-right: 1px solid #2a1f3a;
}
section[data-testid="stSidebar"] .stMarkdown h3 {
  font-size: 0.78rem;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: #a89cb8;
  margin: 1.4rem 0 0.6rem;
}

/* === Headings === */
h1, h2, h3, h4 { letter-spacing: -0.01em; }

/* === Expanders (sidebar accordions) === */
[data-testid="stExpander"] summary {
  font-weight: 500;
  color: #e8e6f0;
}
[data-testid="stExpander"] details {
  background: rgba(22, 14, 34, 0.5) !important;
  border: 1px solid #2a1f3a !important;
  border-radius: 10px !important;
}

/* === Buttons & download buttons === */
.stButton button, .stDownloadButton button {
  background: rgba(255,255,255,0.06);
  border: 1px solid rgba(255,255,255,0.12);
  color: #e8e6f0;
  border-radius: 8px;
  transition: all 0.15s ease;
}
.stButton button:hover, .stDownloadButton button:hover {
  border-color: rgba(255,90,180,0.5);
  background: rgba(255,90,180,0.08);
  color: #ff8fcc;
}
.stButton button[kind="primary"], .stDownloadButton button[kind="primary"] {
  background: linear-gradient(135deg, #ff5ab4, #8c5aff);
  border: none;
  color: #fff;
  font-weight: 500;
}

/* === Sliders (gradient track) === */
.stSlider [data-baseweb="slider"] [role="slider"] {
  background: #fff;
  border: 2px solid #ff5ab4;
}
.stSlider [data-baseweb="slider"] > div > div > div {
  background: linear-gradient(90deg, #ff5ab4, #8c5aff) !important;
}

/* === Tabs === */
button[data-baseweb="tab"] {
  font-weight: 500;
  color: #a89cb8;
}
button[data-baseweb="tab"][aria-selected="true"] {
  color: #fff;
}
[data-baseweb="tab-highlight"] {
  background: linear-gradient(90deg, #ff5ab4, #8c5aff) !important;
  height: 2px !important;
}

/* === Hero header === */
.aurora-hero {
  padding: 0.5rem 0 1rem;
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.aurora-hero .brand {
  display: flex; align-items: center; gap: 12px;
}
.aurora-hero .logo {
  width: 32px; height: 32px;
  background: linear-gradient(135deg, #ff5ab4, #8c5aff, #50c8ff);
  border-radius: 9px;
}
.aurora-hero .title {
  font-size: 1.4rem; font-weight: 600; letter-spacing: -0.015em;
  background: linear-gradient(90deg, #ff8fcc, #c4a8ff, #88d8ff);
  -webkit-background-clip: text; -webkit-text-fill-color: transparent;
  background-clip: text;
}
.aurora-hero .subtitle {
  font-size: 0.78rem; color: #7a6b8e; margin-top: 2px;
}

/* === Preset gallery === */
.preset-gallery {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
  gap: 10px;
  margin: 0.5rem 0 1rem;
}
.preset-card {
  position: relative; padding: 12px 14px;
  background: rgba(22, 14, 34, 0.5);
  border: 1px solid #2a1f3a;
  border-radius: 12px;
  cursor: pointer;
  transition: all 0.15s ease;
  overflow: hidden;
}
.preset-card:hover {
  border-color: rgba(255,90,180,0.5);
  transform: translateY(-1px);
}
.preset-card.active {
  border-color: #ff5ab4;
  box-shadow: 0 0 0 1px rgba(255,90,180,0.4), 0 0 24px rgba(255,90,180,0.15);
}
.preset-card .swatch {
  width: 100%; height: 28px;
  border-radius: 6px;
  margin-bottom: 8px;
  display: flex; align-items: center; justify-content: center;
  font-family: 'JetBrains Mono', ui-monospace, monospace;
  font-size: 11px; font-weight: 600;
  letter-spacing: 0.05em;
}
.preset-card .name {
  font-size: 12.5px; font-weight: 500; color: #e8e6f0;
}
.preset-card .tagline {
  font-size: 10.5px; color: #7a6b8e; margin-top: 2px;
}

/* === Footer credit === */
.aurora-footer {
  margin-top: 2rem; padding: 14px 18px;
  background: rgba(22, 14, 34, 0.5);
  border: 1px solid #2a1f3a;
  border-radius: 12px;
  display: flex; justify-content: space-between; align-items: center;
  font-size: 11.5px; color: #7a6b8e;
}
.aurora-footer .credit {
  display: flex; align-items: center; gap: 9px;
}
.aurora-footer .credit .avatar {
  width: 22px; height: 22px;
  background: linear-gradient(135deg, #ff5ab4, #8c5aff);
  border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  font-weight: 600; font-size: 10px; color: #fff;
}
.aurora-footer .credit a {
  color: #ff8fcc; text-decoration: none;
}

/* === Status pills === */
.pill {
  display: inline-block;
  padding: 3px 10px; border-radius: 14px;
  font-size: 10.5px; font-weight: 500;
  background: rgba(255,255,255,0.05);
  border: 1px solid rgba(255,255,255,0.1);
  color: #a89cb8;
  margin-right: 4px;
}
.pill.success { background: rgba(124,255,158,0.08); border-color: rgba(124,255,158,0.25); color: #7cff9e; }
.pill.warning { background: rgba(255,176,0,0.08);  border-color: rgba(255,176,0,0.25);  color: #ffd070; }
.pill.danger  { background: rgba(255,90,90,0.08);  border-color: rgba(255,90,90,0.25);  color: #ff8888; }
.pill.brand   { background: rgba(255,90,180,0.08); border-color: rgba(255,90,180,0.3);  color: #ff8fcc; }

/* === Section card === */
.section-card {
  background: rgba(13, 10, 20, 0.55);
  border: 1px solid #2a1f3a;
  border-radius: 14px;
  padding: 16px;
  margin-bottom: 12px;
}
.section-card .label {
  font-size: 10.5px; color: #7a6b8e;
  letter-spacing: 0.1em; text-transform: uppercase;
  margin-bottom: 10px;
}

/* === Hide Streamlit chrome === */
#MainMenu { visibility: hidden; }
footer { visibility: hidden; }
header [data-testid="stToolbar"] { display: none; }
</style>
"""


def hero_html(title: str = "ASCII Studio", subtitle: str = "Luminous text art for images & video") -> str:
    return f"""
<div class="aurora-hero">
  <div class="brand">
    <div class="logo"></div>
    <div>
      <div class="title">{title}</div>
      <div class="subtitle">{subtitle}</div>
    </div>
  </div>
  <div>
    <span class="pill brand">Aurora v1</span>
    <span class="pill">Lospec palettes</span>
    <span class="pill">True color · MP4</span>
  </div>
</div>
"""


def footer_html(author: str = "Kans") -> str:
    initial = author[0].upper() if author else "·"
    return f"""
<div class="aurora-footer">
  <div class="credit">
    <div class="avatar">{initial}</div>
    <span>Crafted with care by <strong style="color:#e8e6f0;">{author}</strong> · 2026</span>
  </div>
  <div>
    Palettes via <a href="https://lospec.com" target="_blank" rel="noopener">lospec.com</a>
    &nbsp;·&nbsp; Built with Streamlit, NumPy, OpenCV
  </div>
</div>
"""


# --------------------------------------------------------------------------- #
# Comparison slider (custom HTML — no third-party widget needed)
# --------------------------------------------------------------------------- #
def _pil_to_data_uri(img: Image.Image, fmt: str = "PNG") -> str:
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return f"data:image/{fmt.lower()};base64," + base64.b64encode(buf.getvalue()).decode()


def comparison_slider_html(
    before: Image.Image,
    after: Image.Image,
    height: int = 420,
    label_left: str = "ORIGINAL",
    label_right: str = "ASCII",
) -> str:
    """
    Drag-to-reveal before/after slider, self-contained HTML + JS.
    Passed to st.components.v1.html so the JS actually runs.
    """
    before_uri = _pil_to_data_uri(before)
    after_uri = _pil_to_data_uri(after)
    return f"""
<div id="cmp-wrap" style="
  position:relative; width:100%; height:{height}px;
  border-radius:12px; overflow:hidden; user-select:none;
  background:#000; border:1px solid #2a1f3a;">

  <img src="{after_uri}" style="
    position:absolute; inset:0; width:100%; height:100%;
    object-fit:contain; background:#000; pointer-events:none;">

  <div id="cmp-clip" style="
    position:absolute; inset:0; width:50%; overflow:hidden;
    border-right:1.5px solid rgba(255,255,255,0.85); pointer-events:none;">
    <img src="{before_uri}" style="
      position:absolute; inset:0; width:200%; height:100%;
      object-fit:contain; pointer-events:none;">
  </div>

  <div id="cmp-handle" style="
    position:absolute; top:50%; left:50%; transform:translate(-50%, -50%);
    width:42px; height:42px; background:rgba(255,255,255,0.95);
    border-radius:50%; cursor:ew-resize; touch-action:none;
    box-shadow:0 0 0 4px rgba(255,255,255,0.12), 0 4px 18px rgba(0,0,0,0.4);
    display:flex; align-items:center; justify-content:center; gap:4px;">
    <div style="width:0;height:0;border-style:solid;border-width:6px 7px 6px 0;border-color:transparent #1a0e1f transparent transparent;"></div>
    <div style="width:0;height:0;border-style:solid;border-width:6px 0 6px 7px;border-color:transparent transparent transparent #1a0e1f;"></div>
  </div>

  <div style="position:absolute; top:12px; left:12px; padding:4px 11px;
              background:rgba(0,0,0,0.6); backdrop-filter:blur(8px);
              border-radius:6px; font:500 10.5px 'Inter',sans-serif;
              letter-spacing:0.06em; color:#fff;">{label_left}</div>
  <div style="position:absolute; top:12px; right:12px; padding:4px 11px;
              background:rgba(0,0,0,0.6); backdrop-filter:blur(8px);
              border-radius:6px; font:500 10.5px 'Inter',sans-serif;
              letter-spacing:0.06em; color:#7cff9e;">{label_right}</div>
</div>

<script>
(function() {{
  const wrap   = document.getElementById('cmp-wrap');
  const clip   = document.getElementById('cmp-clip');
  const handle = document.getElementById('cmp-handle');
  if (!wrap || !clip || !handle) return;

  let dragging = false;
  function setPos(clientX) {{
    const rect = wrap.getBoundingClientRect();
    let x = clientX - rect.left;
    x = Math.max(0, Math.min(rect.width, x));
    const pct = (x / rect.width) * 100;
    clip.style.width = pct + '%';
    handle.style.left = pct + '%';
  }}
  handle.addEventListener('pointerdown', e => {{
    dragging = true; handle.setPointerCapture(e.pointerId);
  }});
  handle.addEventListener('pointermove', e => {{
    if (dragging) setPos(e.clientX);
  }});
  handle.addEventListener('pointerup', e => {{
    dragging = false;
  }});
  wrap.addEventListener('click', e => {{
    if (e.target === handle) return;
    setPos(e.clientX);
  }});
}})();
</script>
"""


# --------------------------------------------------------------------------- #
# Sticky export bar
# --------------------------------------------------------------------------- #
def sticky_bar_open() -> str:
    return """<div style="
      position:sticky; bottom:0; z-index:99;
      margin:1rem -1rem -1rem; padding:14px 22px;
      background:rgba(13,10,20,0.9);
      backdrop-filter:blur(18px); -webkit-backdrop-filter:blur(18px);
      border-top:1px solid #2a1f3a;
      display:flex; gap:14px; align-items:center; justify-content:space-between;">
    """


def sticky_bar_close() -> str:
    return "</div>"
