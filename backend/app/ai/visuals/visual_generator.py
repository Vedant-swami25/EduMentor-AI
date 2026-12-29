"""Rich, subject-aware animated educational visual generator (Pillow + Raqm/HarfBuzz).

Golden & Black digital classroom aesthetic with high contrast, shaped
multilingual typography (Devanagari Hindi/Marathi via Noto Sans Devanagari +
HarfBuzz/Raqm AND crisp Latin/math fallback so zero ``□□□`` tofu boxes appear),
and ZERO external paid APIs.
"""
from __future__ import annotations

import math
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

# Golden & Black Digital Classroom Palette
BG_DARK = "#0A0E14"
CARD_BG = "#111824"
CARD_ALT = "#162030"
BORDER_SUBTLE = "#263244"
GOLD = "#D4AF37"
GOLD_BRIGHT = "#F9D976"
TEXT_MAIN = "#F8FAFC"
TEXT_MUTED = "#94A3B8"
EMERALD = "#34D399"
SKY = "#38BDF8"
CORAL = "#FB7185"
VIOLET = "#A78BFA"

# Linux Docker (fonts-noto-core) + Windows host fallbacks
_DEVA_REGULAR_CANDIDATES = (
    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSerifDevanagari-Regular.ttf",
    "/usr/share/fonts/truetype/lohit-devanagari/Lohit-Devanagari.ttf",
    r"C:\Windows\Fonts\Nirmala.ttc",
)
_DEVA_BOLD_CANDIDATES = (
    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSerifDevanagari-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
    r"C:\Windows\Fonts\Nirmala.ttc",
)
_LATIN_REGULAR_CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
    r"C:\Windows\Fonts\segoeui.ttf",
    r"C:\Windows\Fonts\arial.ttf",
)
_LATIN_BOLD_CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
    r"C:\Windows\Fonts\segoeuib.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
)
_MONO_CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansMono-Bold.ttf",
    r"C:\Windows\Fonts\consolab.ttf",
    r"C:\Windows\Fonts\consola.ttf",
)

# Match contiguous Devanagari runs (including zwj/zwnj/danda/nukta) separately from Latin/math
_DEVA_RUN_RE = re.compile(r"([\u0900-\u097F\u200C\u200D]+(?:\s+[\u0900-\u097F\u200C\u200D]+)*)")

_HAS_RAQM = False
try:
    from PIL import features as _pil_features

    _HAS_RAQM = bool(_pil_features.check("raqm"))
except Exception:
    _HAS_RAQM = False

# Localized static labels inside animated classroom visuals & diagrams
_VISUAL_LABELS: dict[str, dict[str, str]] = {
    "en": {
        "what_you_learn": "WHAT YOU WILL LEARN",
        "next_lesson": "Next Lesson:",
        "sunlight": "Sunlight",
        "leaf": "LEAF",
        "chlorophyll": "(Chlorophyll)",
        "co2": "CO₂ (Air)",
        "water": "Water (H₂O)",
        "oxygen": "O₂ (Oxygen)",
        "glucose": "+ Glucose (Food)",
        "impossible": "Impossible",
        "unlikely": "Unlikely",
        "even_chance": "Even Chance",
        "likely": "Likely",
        "certain": "Certain",
        "coin_toss_title": "Coin Toss — Equal Chance",
        "coin_heads_tails": "Heads: 1/2   •   Tails: 1/2",
        "basket_title": "Basket Example (Apples)",
        "red_likely": "Red: Likely (3/5)",
        "green_less": "Green: Less (2/5)",
        "banana_imp": "Banana: Impossible",
        "die_title": "Rolling a Fair Die — 6 Possible Outcomes (1 to 6)",
        "coin_tree": "Coin Toss Tree",
        "coin_word": "COIN",
        "base": "Base (b)",
        "height": "Height (h)",
        "radius": "Radius (r)",
        "mass": "Mass",
        "force": "Force (F)",
    },
    "hi": {
        "what_you_learn": "आप क्या सीखेंगे",
        "next_lesson": "अगला पाठ:",
        "sunlight": "सूर्यप्रकाश",
        "leaf": "पत्ती",
        "chlorophyll": "(क्लोरोफिल)",
        "co2": "CO₂ (हवा)",
        "water": "जल (H₂O)",
        "oxygen": "O₂ (ऑक्सीजन)",
        "glucose": "+ ग्लूकोज़ (भोजन)",
        "impossible": "असंभव",
        "unlikely": "कम संभव",
        "even_chance": "बराबर अवसर",
        "likely": "संभव",
        "certain": "निश्चित",
        "coin_toss_title": "सिक्का उछाल — बराबर अवसर",
        "coin_heads_tails": "चित: 1/2   •   पट: 1/2",
        "basket_title": "टोकरी उदाहरण (सेब)",
        "red_likely": "लाल: अधिक (3/5)",
        "green_less": "हरा: कम (2/5)",
        "banana_imp": "केला: असंभव",
        "die_title": "पासा फेंकना — 6 संभावित परिणाम (1 से 6)",
        "coin_tree": "सिक्का उछाल वृक्ष",
        "coin_word": "सिक्का",
        "base": "आधार (b)",
        "height": "ऊँचाई (h)",
        "radius": "त्रिज्या (r)",
        "mass": "द्रव्यमान",
        "force": "बल (F)",
    },
    "mr": {
        "what_you_learn": "तुम्ही काय शिकणार आहात",
        "next_lesson": "पुढील धडा:",
        "sunlight": "सूर्यप्रकाश",
        "leaf": "पान",
        "chlorophyll": "(हरितद्रव्य)",
        "co2": "CO₂ (हवा)",
        "water": "पाणी (H₂O)",
        "oxygen": "O₂ (ऑक्सिजन)",
        "glucose": "+ ग्लुकोज (अन्न)",
        "impossible": "अशक्य",
        "unlikely": "कमी शक्य",
        "even_chance": "समान संधी",
        "likely": "शक्य",
        "certain": "निश्चित",
        "coin_toss_title": "नाणेफेक — समान संधी",
        "coin_heads_tails": "छापा: 1/2   •   काटा: 1/2",
        "basket_title": "टोपली उदाहरण (सफरचंद)",
        "red_likely": "लाल: जास्त (3/5)",
        "green_less": "हिरवे: कमी (2/5)",
        "banana_imp": "केळे: अशक्य",
        "die_title": "फासा फेकणे — 6 संभाव्य परिणाम (1 ते 6)",
        "coin_tree": "नाणेफेक वृक्ष",
        "coin_word": "नाणे",
        "base": "पाया (b)",
        "height": "उंची (h)",
        "radius": "त्रिज्या (r)",
        "mass": "वस्तुमान",
        "force": "बल (F)",
    },
}


def _labels(language: str) -> dict[str, str]:
    lang = (language or "en").lower().strip()
    if lang == "hinglish":
        return _VISUAL_LABELS["hi"]
    return _VISUAL_LABELS.get(lang, _VISUAL_LABELS["en"])


def _has_devanagari(text: str) -> bool:
    return any("\u0900" <= ch <= "\u097F" for ch in (text or ""))


def _load_truetype(
    candidates: tuple[str, ...], size: int, *, ttc_index: int = 0
) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    kwargs: dict[str, Any] = {"size": size}
    if _HAS_RAQM:
        kwargs["layout_engine"] = ImageFont.Layout.RAQM
    for path in candidates:
        if not Path(path).exists():
            continue
        try:
            if path.lower().endswith(".ttc"):
                return ImageFont.truetype(path, index=ttc_index, **kwargs)
            return ImageFont.truetype(path, **kwargs)
        except Exception:
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


@lru_cache(maxsize=96)
def _load_font_cached(
    size: int, bold: bool, mono: bool, use_devanagari: bool
) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    if use_devanagari:
        cands = _DEVA_BOLD_CANDIDATES if bold else _DEVA_REGULAR_CANDIDATES
        return _load_truetype(cands, size, ttc_index=1 if bold else 0)
    if mono:
        return _load_truetype(_MONO_CANDIDATES, size)
    return _load_truetype(_LATIN_BOLD_CANDIDATES if bold else _LATIN_REGULAR_CANDIDATES, size)


def load_font(
    size: int, bold: bool = False, mono: bool = False, text: str = ""
) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    return _load_font_cached(size, bold, mono, _has_devanagari(text))


def _split_script_runs(text: str) -> list[tuple[str, bool]]:
    """Split text into ``(substring, is_devanagari)`` runs for tofu-free mixed rendering."""
    if not text:
        return []
    if not _has_devanagari(text):
        return [(text, False)]
    runs: list[tuple[str, bool]] = []
    for part in _DEVA_RUN_RE.split(text):
        if not part:
            continue
        runs.append((part, _has_devanagari(part)))
    return runs


def measure_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    size: int,
    *,
    bold: bool = False,
    mono: bool = False,
) -> float:
    total = 0.0
    for seg, is_deva in _split_script_runs(text):
        font = _load_font_cached(size, bold, False if is_deva else mono, is_deva)
        total += float(draw.textlength(seg, font=font))
    return total


def draw_text_shaped(
    draw: ImageDraw.ImageDraw,
    xy: tuple[float, float],
    text: str,
    size: int,
    *,
    fill: str,
    bold: bool = False,
    mono: bool = False,
) -> float:
    """Render Latin and Devanagari runs with proper fonts & Raqm/HarfBuzz shaping."""
    x, y = xy
    for seg, is_deva in _split_script_runs(text):
        font = _load_font_cached(size, bold, False if is_deva else mono, is_deva)
        draw.text((x, y), seg, font=font, fill=fill)
        x += float(draw.textlength(seg, font=font))
    return x


def _wrap_text_px(
    draw: ImageDraw.ImageDraw,
    text: str,
    max_width_px: int,
    size: int,
    *,
    bold: bool = False,
    mono: bool = False,
) -> list[str]:
    """Pixel-accurate word wrapper safe for mixed Devanagari + English text."""
    lines: list[str] = []
    safe_w = max(80, max_width_px)
    for raw in (text or "").splitlines():
        words = raw.strip().split()
        if not words:
            continue
        cur = words[0]
        for word in words[1:]:
            candidate = f"{cur} {word}"
            if measure_text(draw, candidate, size, bold=bold, mono=mono) <= safe_w:
                cur = candidate
            else:
                lines.append(cur)
                cur = word
        lines.append(cur)
    return lines or [""]


def _line_height(size: int, text: str) -> int:
    # Devanagari matras sit above & below the headline/baseline — give extra vertical room
    return int(round(size * (1.46 if _has_devanagari(text) else 1.28)))


def _infer_visual_type(
    visual_type: str,
    title: str,
    payload: dict[str, Any],
    subject_tag: str,
) -> str:
    """Automatically promote generic boards to rich subject-specific illustrations."""
    if visual_type in {
        "probability_visual",
        "photosynthesis_diagram",
        "geometry_diagram",
        "physics_diagram",
        "timeline_diagram",
        "comparison_card",
        "formula_card",
        "graph_plot",
        "summary_board",
        "title_slide",
    }:
        return visual_type

    blob = f"{title} {subject_tag} {' '.join(str(x) for x in (payload.get('items') or []))}".lower()
    if any(
        k in blob
        for k in (
            "probability", "chance", "likely", "certain", "impossible", "coin", "dice",
            "marble", "toss", "head", "tail", "संभाव्यता", "प्रायिकता", "सिक्का", "पासा", "नाणे",
        )
    ):
        return "probability_visual"
    if any(
        k in blob
        for k in (
            "photosynthesis", "chlorophyll", "sunlight", "carbon dioxide", "oxygen",
            "प्रकाश संश्लेषण", "प्रकाशसंश्लेषण", "क्लोरोफिल", "हरितद्रव्य", "सूर्यप्रकाश",
        )
    ):
        return "photosynthesis_diagram"
    if any(
        k in blob
        for k in (
            "triangle", "circle", "rectangle", "geometry", "perimeter", "angle", "area of",
            "त्रिकोण", "त्रिभुज", "वृत्त", "वर्तुळ", "ज्यामिति", "भूमिती",
        )
    ):
        return "geometry_diagram"
    if any(
        k in blob
        for k in (
            "newton", "force", "acceleration", "friction", "gravity", "motion", "velocity",
            "न्यूटन", "त्वरण", "गती", "गति", "गुरुत्वाकर्षण", " बल ",
        )
    ):
        return "physics_diagram"
    if any(k in blob for k in ("1857", "timeline", "century", "history", "revolt", "independence", "इतिहास")):
        return "timeline_diagram"
    return visual_type


def render_visual_panel(
    width: int,
    height: int,
    visual_type: str,
    title: str,
    payload: dict[str, Any] | None = None,
    subject_tag: str = "Edumentor AI",
    anim_progress: float = 1.0,
    language: str = "en",
) -> Image.Image:
    """Render a crisp, animated Golden & Black educational visual panel."""
    data = payload or {}
    progress = max(0.0, min(1.0, float(anim_progress)))
    eff_type = _infer_visual_type(visual_type, title, data, subject_tag)
    lbl = _labels(language)

    img = Image.new("RGB", (width, height), CARD_BG)
    draw = ImageDraw.Draw(img)

    # Outer classroom board frame with subtle gold accent line
    draw.rounded_rectangle([1, 1, width - 2, height - 2], radius=18, fill=CARD_BG, outline=BORDER_SUBTLE, width=2)
    draw.rounded_rectangle([0, 0, width, 7], radius=4, fill=GOLD)

    pad = 36
    max_w = width - 2 * pad
    tag_text = subject_tag if _has_devanagari(subject_tag) else subject_tag.upper()[:32]
    draw_text_shaped(draw, (pad, 20), tag_text, 15, bold=True, fill=GOLD_BRIGHT)

    y = 48
    title_size = 27 if _has_devanagari(title) else 28
    title_lh = _line_height(title_size, title)
    for line in _wrap_text_px(draw, title, max_w, title_size, bold=True)[:2]:
        draw_text_shaped(draw, (pad, y), line, title_size, bold=True, fill=TEXT_MAIN)
        y += title_lh

    draw.line([(pad, y + 6), (width - pad, y + 6)], fill=BORDER_SUBTLE, width=2)
    y += 22

    if eff_type == "title_slide":
        _draw_title_slide(draw, pad, y, width - pad, height - 24, data, progress, lbl)
    elif eff_type == "probability_visual":
        _draw_probability_scene(draw, pad, y, width - pad, height - 24, title, data, progress, lbl)
    elif eff_type == "photosynthesis_diagram":
        _draw_photosynthesis_scene(draw, pad, y, width - pad, height - 24, progress, lbl)
    elif eff_type == "geometry_diagram":
        _draw_geometry_scene(draw, pad, y, width - pad, height - 24, data, progress, lbl)
    elif eff_type == "physics_diagram":
        _draw_physics_scene(draw, pad, y, width - pad, height - 24, data, progress, lbl)
    elif eff_type == "timeline_diagram":
        _draw_timeline_scene(draw, pad, y, width - pad, height - 24, data, progress)
    elif eff_type == "comparison_card":
        _draw_comparison_scene(draw, pad, y, width - pad, height - 24, data)
    elif eff_type == "formula_card":
        formula = str(data.get("formula") or title)
        notes = list(data.get("items") or [])
        box_h = 108
        draw.rounded_rectangle([pad, y, width - pad, y + box_h], radius=16, fill="#192232", outline=GOLD, width=3)
        f_size = 30 if _has_devanagari(formula) else 34
        f_line = _wrap_text_px(draw, formula, max_w - 48, f_size, bold=True, mono=not _has_devanagari(formula))[0]
        draw_text_shaped(
            draw,
            (pad + 24, y + 32),
            f_line,
            f_size,
            bold=True,
            mono=not _has_devanagari(formula),
            fill=GOLD_BRIGHT,
        )
        y += box_h + 24
        _draw_bullets(draw, notes, pad, y, width - pad, height - 28, TEXT_MAIN, GOLD)
    elif eff_type == "concept_diagram":
        steps = list(data.get("steps") or data.get("items") or [])
        _draw_flowchart(draw, steps[:5], pad, y, width - pad, height - 28, progress)
    elif eff_type == "graph_plot":
        _draw_graph_plot(
            draw,
            pad + 20,
            y + 8,
            width - pad - 20,
            height - 38,
            str(data.get("curve") or "quadratic"),
            str(data.get("label") or "y = f(x)"),
            progress,
        )
    elif eff_type == "summary_board":
        items = list(data.get("items") or [])
        _draw_bullets(draw, items, pad, y, width - pad, height - 76, TEXT_MAIN, EMERALD)
        next_topic = str(data.get("next_topic") or "")
        if next_topic:
            draw.rounded_rectangle([pad, height - 64, width - pad, height - 16], radius=12, fill="#132620", outline=EMERALD, width=2)
            next_txt = f"{lbl['next_lesson']} {next_topic}"
            shown = _wrap_text_px(draw, next_txt, max_w - 32, 17, bold=True)[0]
            draw_text_shaped(draw, (pad + 18, height - 51), shown, 17, bold=True, fill=EMERALD)
    else:
        _draw_bullets(draw, list(data.get("items") or []), pad, y, width - pad, height - 28, TEXT_MAIN, GOLD)

    return img


# ─── Title Slide ──────────────────────────────────────────────────────────

def _draw_title_slide(
    draw: ImageDraw.ImageDraw,
    x1: int,
    y1: int,
    x2: int,
    y2: int,
    data: dict[str, Any],
    progress: float,
    lbl: dict[str, str],
) -> None:
    subtitle = str(data.get("subtitle") or "")
    objectives = list(data.get("items") or [])
    cur_y = y1 + 4
    if subtitle:
        sub_size = 20 if _has_devanagari(subtitle) else 21
        sub_lh = _line_height(sub_size, subtitle)
        for line in _wrap_text_px(draw, subtitle, x2 - x1, sub_size)[:3]:
            draw_text_shaped(draw, (x1, cur_y), line, sub_size, fill=TEXT_MUTED)
            cur_y += sub_lh
        cur_y += 14

    badge_txt = lbl["what_you_learn"]
    badge_w = int(measure_text(draw, badge_txt, 14, bold=True)) + 36
    badge_h = 36
    draw.rounded_rectangle([x1, cur_y, x1 + badge_w, cur_y + badge_h], radius=18, fill="#241F12", outline=GOLD, width=2)
    draw_text_shaped(draw, (x1 + 18, cur_y + 8), badge_txt, 14, bold=True, fill=GOLD_BRIGHT)
    cur_y += badge_h + 18

    visible_n = max(1, int(math.ceil(max(1, len(objectives)) * min(1.0, progress * 1.4))))
    _draw_bullets(draw, objectives[:visible_n], x1, cur_y, x2, y2, TEXT_MAIN, GOLD_BRIGHT)


# ─── Rich Probability Illustrations ───────────────────────────────────────

def _draw_coin(draw: ImageDraw.ImageDraw, cx: int, cy: int, r: int, face: str, highlight: bool) -> None:
    draw.ellipse([cx - r - 3, cy - r - 3, cx + r + 3, cy + r + 3], fill="#7C5E10" if highlight else "#263244")
    fill_col = GOLD_BRIGHT if face == "H" else "#E2E8F0"
    ring_col = "#B8860B" if face == "H" else "#64748B"
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=fill_col, outline=ring_col, width=4)
    draw.ellipse([cx - r + 7, cy - r + 7, cx + r - 7, cy + r - 7], outline=ring_col, width=2)
    draw_text_shaped(draw, (cx - int(r * 0.28), cy - int(r * 0.48)), face, max(18, int(r * 0.85)), bold=True, fill="#111827")


def _draw_die(draw: ImageDraw.ImageDraw, x: int, y: int, size: int, value: int, accent: str = GOLD) -> None:
    draw.rounded_rectangle([x + 5, y + 5, x + size + 5, y + size + 5], radius=14, fill="#05080D")
    draw.rounded_rectangle([x, y, x + size, y + size], radius=14, fill="#F8FAFC", outline=accent, width=3)
    pip_r = max(4, size // 11)
    q1, mid, q3 = x + size * 0.28, x + size * 0.5, x + size * 0.72
    p1, pmid, p3 = y + size * 0.28, y + size * 0.5, y + size * 0.72
    layouts = {
        1: [(mid, pmid)],
        2: [(q1, p1), (q3, p3)],
        3: [(q1, p1), (mid, pmid), (q3, p3)],
        4: [(q1, p1), (q3, p1), (q1, p3), (q3, p3)],
        5: [(q1, p1), (q3, p1), (mid, pmid), (q1, p3), (q3, p3)],
        6: [(q1, p1), (q3, p1), (q1, pmid), (q3, pmid), (q1, p3), (q3, p3)],
    }
    for px, py in layouts.get(value, layouts[1]):
        draw.ellipse([px - pip_r, py - pip_r, px + pip_r, py + pip_r], fill="#0F172A")


def _draw_likelihood_scale(
    draw: ImageDraw.ImageDraw, x1: int, y: int, x2: int, progress: float, lbl: dict[str, str]
) -> None:
    bar_h = 20
    labels = [
        (0.0, lbl["impossible"], "0", CORAL),
        (0.25, lbl["unlikely"], "1/4", "#F59E0B"),
        (0.5, lbl["even_chance"], "1/2", GOLD_BRIGHT),
        (0.75, lbl["likely"], "3/4", SKY),
        (1.0, lbl["certain"], "1", EMERALD),
    ]
    segments = [CORAL, "#F59E0B", GOLD, SKY, EMERALD]
    seg_w = (x2 - x1) / len(segments)
    for i, col in enumerate(segments):
        sx1 = x1 + i * seg_w
        sx2 = sx1 + seg_w
        draw.rounded_rectangle([sx1 + 2, y, sx2 - 2, y + bar_h], radius=8, fill=col)

    for frac, name, val, col in labels:
        lx = int(x1 + (x2 - x1) * frac)
        draw.ellipse([lx - 7, y + bar_h // 2 - 7, lx + 7, y + bar_h // 2 + 7], fill="#FFFFFF", outline="#0A0E14", width=2)
        tw = measure_text(draw, name, 15, bold=True)
        tx = max(x1 - 12, min(x2 + 12 - tw, lx - tw / 2))
        draw_text_shaped(draw, (tx, y + bar_h + 10), name, 15, bold=True, fill=col)
        draw_text_shaped(draw, (lx - 10, y - 24), val, 14, bold=True, fill=TEXT_MAIN)

    pin_x = int(x1 + (x2 - x1) * (0.1 + 0.8 * progress))
    draw.polygon([(pin_x, y - 2), (pin_x - 8, y - 14), (pin_x + 8, y - 14)], fill=GOLD_BRIGHT)


def _draw_probability_scene(
    draw: ImageDraw.ImageDraw,
    x1: int,
    y1: int,
    x2: int,
    y2: int,
    title: str,
    data: dict[str, Any],
    progress: float,
    lbl: dict[str, str],
) -> None:
    w = x2 - x1
    h = y2 - y1
    items = [str(i) for i in (data.get("items") or [])]
    text_blob = f"{title} {' '.join(items)}".lower()

    if any(k in text_blob for k in ("certain", "impossible", "possible", "likely", "chance", "निश्चित", "असंभव", "अशक्य", "संभाव्यता")) and not any(k in text_blob for k in ("dice", "die", "पासा", "फासा")):
        scale_y = y1 + 48
        _draw_likelihood_scale(draw, x1 + 24, scale_y, x2 - 24, progress, lbl)

        card_y = scale_y + 72
        card_h = max(140, y2 - card_y - 12)
        card_w = (w - 24) // 2

        draw.rounded_rectangle([x1, card_y, x1 + card_w, card_y + card_h], radius=16, fill=CARD_ALT, outline=BORDER_SUBTLE, width=2)
        draw_text_shaped(draw, (x1 + 18, card_y + 14), lbl["coin_toss_title"], 17, bold=True, fill=GOLD_BRIGHT)
        coin_r = min(38, max(24, card_h // 4))
        mid_cy = card_y + int(card_h * 0.56)
        show_heads = int(progress * 6) % 2 == 0
        _draw_coin(draw, x1 + card_w // 3, mid_cy, coin_r, "H", highlight=show_heads)
        _draw_coin(draw, x1 + (2 * card_w) // 3, mid_cy, coin_r, "T", highlight=not show_heads)
        draw_text_shaped(draw, (x1 + 18, card_y + card_h - 34), lbl["coin_heads_tails"], 16, bold=True, fill=TEXT_MAIN)

        rx = x1 + card_w + 24
        draw.rounded_rectangle([rx, card_y, rx + card_w, card_y + card_h], radius=16, fill=CARD_ALT, outline=BORDER_SUBTLE, width=2)
        draw_text_shaped(draw, (rx + 18, card_y + 14), lbl["basket_title"], 17, bold=True, fill=SKY)
        jar_x1, jar_x2 = rx + 24, rx + min(186, int(card_w * 0.54))
        jar_y1, jar_y2 = card_y + 72, card_y + card_h - 32
        jar_mid = (jar_x1 + jar_x2) // 2
        draw.rounded_rectangle([jar_mid - 34, jar_y1 - 16, jar_mid + 34, jar_y1 + 4], radius=6, fill="#1E293B", outline=TEXT_MUTED, width=2)
        draw.rounded_rectangle([jar_x1, jar_y1, jar_x2, jar_y2], radius=24, fill="#0D1420", outline=TEXT_MUTED, width=3)
        ball_colors = [CORAL, CORAL, CORAL, EMERALD, EMERALD]
        coords = [(0.26, 0.74), (0.50, 0.76), (0.74, 0.74), (0.37, 0.44), (0.63, 0.44)]
        br = max(12, min(18, (jar_x2 - jar_x1) // 9))
        for col, (fx, fy) in zip(ball_colors, coords, strict=True):
            bx = int(jar_x1 + (jar_x2 - jar_x1) * fx)
            by = int(jar_y1 + (jar_y2 - jar_y1) * fy)
            draw.ellipse([bx - br, by - br, bx + br, by + br], fill=col, outline="#FFFFFF", width=1)
        tx = jar_x2 + 18
        draw_text_shaped(draw, (tx, jar_y1 + 18), lbl["red_likely"], 16, bold=True, fill=CORAL)
        draw_text_shaped(draw, (tx, jar_y1 + 52), lbl["green_less"], 16, bold=True, fill=EMERALD)
        draw_text_shaped(draw, (tx, jar_y1 + 86), lbl["banana_imp"], 15, bold=True, fill=TEXT_MUTED)
        return

    top_h = int(h * 0.50)
    draw_text_shaped(draw, (x1, y1), lbl["die_title"], 18, bold=True, fill=GOLD_BRIGHT)
    die_size = min(78, max(44, (w - 80) // 6))
    gap = max(10, (w - die_size * 6) // 5)
    active_die = (int(progress * 6) % 6) + 1
    for i in range(1, 7):
        dx = x1 + (i - 1) * (die_size + gap)
        dy = y1 + 36
        _draw_die(draw, dx, dy, die_size, i, accent=GOLD_BRIGHT if i == active_die else BORDER_SUBTLE)

    bot_y = y1 + top_h + 12
    bot_h = max(120, y2 - bot_y)
    half_w = (w - 24) // 2

    draw.rounded_rectangle([x1, bot_y, x1 + half_w, bot_y + bot_h], radius=16, fill=CARD_ALT, outline=BORDER_SUBTLE, width=2)
    draw_text_shaped(draw, (x1 + 16, bot_y + 12), lbl["coin_tree"], 17, bold=True, fill=SKY)
    root = (x1 + 58, bot_y + bot_h // 2 + 10)
    h_node = (x1 + half_w - 82, bot_y + int(bot_h * 0.34) + 8)
    t_node = (x1 + half_w - 82, bot_y + int(bot_h * 0.74) + 4)
    draw.line([root, h_node], fill=GOLD, width=3)
    draw.line([root, t_node], fill=SKY, width=3)
    draw.ellipse([root[0] - 26, root[1] - 26, root[0] + 26, root[1] + 26], fill=GOLD_BRIGHT)
    cw = measure_text(draw, lbl["coin_word"], 12, bold=True)
    draw_text_shaped(draw, (root[0] - cw / 2, root[1] - 9), lbl["coin_word"], 12, bold=True, fill="#111827")
    _draw_coin(draw, h_node[0], h_node[1], 22, "H", highlight=True)
    _draw_coin(draw, t_node[0], t_node[1], 22, "T", highlight=False)
    draw_text_shaped(draw, (h_node[0] + 28, h_node[1] - 10), "1/2", 16, bold=True, fill=GOLD_BRIGHT)
    draw_text_shaped(draw, (t_node[0] + 28, t_node[1] - 10), "1/2", 16, bold=True, fill=SKY)

    rx = x1 + half_w + 24
    draw.rounded_rectangle([rx, bot_y, rx + half_w, bot_y + bot_h], radius=16, fill=CARD_ALT, outline=BORDER_SUBTLE, width=2)
    short_items = items[:4] if items else [
        "Each face of a fair die has 1/6 chance.",
        "Each side of a coin has 1/2 chance.",
        "Chance = Favorable / Total outcomes.",
    ]
    _draw_bullets(draw, short_items, rx + 18, bot_y + 18, rx + half_w - 14, bot_y + bot_h - 10, TEXT_MAIN, GOLD)


# ─── Photosynthesis Diagram ───────────────────────────────────────────────

def _draw_photosynthesis_scene(
    draw: ImageDraw.ImageDraw,
    x1: int,
    y1: int,
    x2: int,
    y2: int,
    progress: float,
    lbl: dict[str, str],
) -> None:
    cx = (x1 + x2) // 2
    cy = (y1 + y2) // 2 + 12

    sx, sy = x1 + 90, y1 + 78
    draw.ellipse([sx - 34, sy - 34, sx + 34, sy + 34], fill=GOLD_BRIGHT, outline=GOLD, width=3)
    for a_i in range(8):
        ang = a_i * (math.pi / 4) + progress * 0.4
        rx1, ry1 = sx + math.cos(ang) * 42, sy + math.sin(ang) * 42
        rx2, ry2 = sx + math.cos(ang) * 56, sy + math.sin(ang) * 56
        draw.line([(rx1, ry1), (rx2, ry2)], fill=GOLD_BRIGHT, width=3)
    sw = measure_text(draw, lbl["sunlight"], 16, bold=True)
    draw_text_shaped(draw, (sx - sw / 2, sy + 64), lbl["sunlight"], 16, bold=True, fill=GOLD_BRIGHT)

    draw.ellipse([cx - 114, cy - 72, cx + 114, cy + 72], fill="#14532D", outline=EMERALD, width=4)
    draw.line([(cx - 105, cy + 4), (cx + 105, cy + 4)], fill="#1F7A44", width=2)
    lw = measure_text(draw, lbl["leaf"], 24, bold=True)
    draw_text_shaped(draw, (cx - lw / 2, cy - 34), lbl["leaf"], 24, bold=True, fill=TEXT_MAIN)
    clw = measure_text(draw, lbl["chlorophyll"], 15, bold=True)
    draw_text_shaped(draw, (cx - clw / 2, cy + 16), lbl["chlorophyll"], 15, bold=True, fill=EMERALD)

    pulse = int(math.sin(progress * math.pi * 2) * 8)
    draw.line([(sx + 48, sy + 30), (cx - 72, cy - 42)], fill=GOLD_BRIGHT, width=4)
    draw.polygon([(cx - 66, cy - 38), (cx - 82, cy - 38), (cx - 74, cy - 52)], fill=GOLD_BRIGHT)

    co2_tip = cx - 122 + pulse
    draw.line([(x1 + 36, cy), (co2_tip, cy)], fill=SKY, width=4)
    draw.polygon([(co2_tip + 8, cy), (co2_tip - 8, cy - 9), (co2_tip - 8, cy + 9)], fill=SKY)
    draw_text_shaped(draw, (x1 + 16, cy - 38), lbl["co2"], 17, bold=True, fill=SKY)

    w_tip = cy + 78 - abs(pulse)
    draw.line([(cx, y2 - 36), (cx, w_tip)], fill="#60A5FA", width=4)
    draw.polygon([(cx, w_tip - 8), (cx - 9, w_tip + 8), (cx + 9, w_tip + 8)], fill="#60A5FA")
    draw_text_shaped(draw, (cx + 14, y2 - 48), lbl["water"], 16, bold=True, fill="#60A5FA")

    o2_tip = x2 - 44 - pulse
    draw.line([(cx + 120, cy - 22), (o2_tip, cy - 22)], fill=EMERALD, width=4)
    draw.polygon([(o2_tip + 8, cy - 22), (o2_tip - 8, cy - 31), (o2_tip - 8, cy - 13)], fill=EMERALD)
    draw_text_shaped(draw, (cx + 124, cy - 58), lbl["oxygen"], 17, bold=True, fill=EMERALD)
    draw_text_shaped(draw, (cx + 124, cy + 14), lbl["glucose"], 17, bold=True, fill=GOLD_BRIGHT)


# ─── Geometry Diagram ─────────────────────────────────────────────────────

def _draw_geometry_scene(
    draw: ImageDraw.ImageDraw,
    x1: int,
    y1: int,
    x2: int,
    y2: int,
    data: dict[str, Any],
    progress: float,
    lbl: dict[str, str],
) -> None:
    w = x2 - x1
    cy = (y1 + y2) // 2 + 12
    tx1, ty1 = x1 + 40, cy + 70
    tx2, ty2 = x1 + 220, cy + 70
    tx3, ty3 = x1 + 40, cy - 70
    draw.polygon([(tx1, ty1), (tx2, ty2), (tx3, ty3)], fill="#162238", outline=GOLD, width=4)
    draw.rectangle([tx1, ty1 - 18, tx1 + 18, ty1], outline=SKY, width=2)
    draw_text_shaped(draw, (tx1 + 56, ty1 + 12), lbl["base"], 16, bold=True, fill=GOLD_BRIGHT)
    draw_text_shaped(draw, (tx1 - 16, ty3 - 34), lbl["height"], 16, bold=True, fill=SKY)

    r = min(78, max(48, w // 9))
    ccx, ccy = x2 - r - 48, cy
    draw.ellipse([ccx - r, ccy - r, ccx + r, ccy + r], fill="#162238", outline=EMERALD, width=4)
    ang = progress * math.pi * 2
    draw.line([(ccx, ccy), (ccx + math.cos(ang) * r, ccy + math.sin(ang) * r)], fill=GOLD_BRIGHT, width=3)
    draw.ellipse([ccx - 5, ccy - 5, ccx + 5, ccy + 5], fill=GOLD_BRIGHT)
    rw = measure_text(draw, lbl["radius"], 16, bold=True)
    draw_text_shaped(draw, (ccx - rw / 2, ccy + r + 12), lbl["radius"], 16, bold=True, fill=EMERALD)

    items = list(data.get("items") or [])
    if items:
        _draw_bullets(draw, items[:3], x1 + 20, y2 - 102, x2 - 20, y2 - 10, TEXT_MAIN, GOLD)


# ─── Physics Force / Motion Diagram ───────────────────────────────────────

def _draw_physics_scene(
    draw: ImageDraw.ImageDraw,
    x1: int,
    y1: int,
    x2: int,
    y2: int,
    data: dict[str, Any],
    progress: float,
    lbl: dict[str, str],
) -> None:
    ground_y = y1 + 210
    draw.line([(x1 + 16, ground_y), (x2 - 16, ground_y)], fill=BORDER_SUBTLE, width=4)
    bx = int(x1 + 110 + (x2 - x1 - 310) * progress)
    bw, bh = 112, 74
    draw.rounded_rectangle([bx, ground_y - bh, bx + bw, ground_y], radius=12, fill="#1E3A5F", outline=GOLD, width=3)
    mw = measure_text(draw, lbl["mass"], 17, bold=True)
    draw_text_shaped(draw, (bx + (bw - mw) / 2, ground_y - bh + 22), lbl["mass"], 17, bold=True, fill=TEXT_MAIN)

    ay = ground_y - bh // 2
    draw.line([(bx + bw + 8, ay), (bx + bw + 92, ay)], fill=GOLD_BRIGHT, width=6)
    draw.polygon([(bx + bw + 104, ay), (bx + bw + 84, ay - 12), (bx + bw + 84, ay + 12)], fill=GOLD_BRIGHT)
    draw_text_shaped(draw, (bx + bw + 14, ay - 40), lbl["force"], 17, bold=True, fill=GOLD_BRIGHT)

    draw.rounded_rectangle([x1 + 24, y1 + 16, x2 - 24, y1 + 80], radius=14, fill=CARD_ALT, outline=GOLD, width=2)
    draw_text_shaped(draw, (x1 + 44, y1 + 30), "F  =  m  ×  a", 28, mono=True, bold=True, fill=GOLD_BRIGHT)

    _draw_bullets(draw, list(data.get("items") or [])[:3], x1 + 20, ground_y + 26, x2 - 20, y2 - 10, TEXT_MAIN, SKY)


# ─── Timeline Diagram ─────────────────────────────────────────────────────

def _draw_timeline_scene(
    draw: ImageDraw.ImageDraw, x1: int, y1: int, x2: int, y2: int, data: dict[str, Any], progress: float
) -> None:
    steps = [str(s) for s in (data.get("steps") or data.get("items") or [])][:4]
    if not steps:
        return
    ly = (y1 + y2) // 2
    draw.line([(x1 + 36, ly), (x2 - 36, ly)], fill=GOLD, width=4)
    n = len(steps)
    visible = max(1, int(math.ceil(n * min(1.0, progress * 1.25))))
    for i, text in enumerate(steps[:visible]):
        mx = int(x1 + 60 + i * ((x2 - x1 - 120) / max(1, n - 1))) if n > 1 else (x1 + x2) // 2
        draw.ellipse([mx - 12, ly - 12, mx + 12, ly + 12], fill=GOLD_BRIGHT, outline=BG_DARK, width=3)
        above = i % 2 == 0
        ty = ly - 92 if above else ly + 26
        draw.rounded_rectangle([mx - 95, ty, mx + 95, ty + 66], radius=10, fill=CARD_ALT, outline=BORDER_SUBTLE, width=2)
        lh = _line_height(14, text)
        for j, line in enumerate(_wrap_text_px(draw, text, 170, 14)[:2]):
            draw_text_shaped(draw, (mx - 84, ty + 10 + j * lh), line, 14, fill=TEXT_MAIN)


# ─── Comparison Card ──────────────────────────────────────────────────────

def _draw_comparison_scene(
    draw: ImageDraw.ImageDraw, x1: int, y1: int, x2: int, y2: int, data: dict[str, Any]
) -> None:
    items = [str(s) for s in (data.get("items") or [])]
    mid = (x1 + x2) // 2
    left_items = items[: max(1, len(items) // 2)]
    right_items = items[max(1, len(items) // 2) :]
    draw.rounded_rectangle([x1, y1 + 8, mid - 12, y2 - 8], radius=16, fill=CARD_ALT, outline=GOLD, width=2)
    draw.rounded_rectangle([mid + 12, y1 + 8, x2, y2 - 8], radius=16, fill=CARD_ALT, outline=SKY, width=2)
    _draw_bullets(draw, left_items, x1 + 18, y1 + 26, mid - 26, y2 - 18, TEXT_MAIN, GOLD)
    _draw_bullets(draw, right_items, mid + 30, y1 + 26, x2 - 18, y2 - 18, TEXT_MAIN, SKY)


# ─── Shared Bullets, Flowchart, Graph Plot ────────────────────────────────

def _draw_bullets(
    draw: ImageDraw.ImageDraw,
    items: list[Any],
    x: int,
    y: int,
    max_x: int,
    max_y: int,
    fg: str,
    bullet_color: str,
) -> None:
    usable_w = max(120, max_x - x - 34)
    cur_y = y
    for item in items:
        text = str(item).strip()
        if not text:
            continue
        size = 19 if _has_devanagari(text) else 20
        lh = _line_height(size, text)
        lines = _wrap_text_px(draw, text, usable_w, size)
        if cur_y + len(lines) * lh > max_y:
            break
        draw.ellipse([x, cur_y + 8, x + 12, cur_y + 20], fill=bullet_color)
        for line in lines:
            draw_text_shaped(draw, (x + 24, cur_y), line, size, fill=fg)
            cur_y += lh
        cur_y += 12


def _draw_flowchart(
    draw: ImageDraw.ImageDraw,
    steps: list[Any],
    x1: int,
    y1: int,
    x2: int,
    y2: int,
    progress: float,
) -> None:
    if not steps:
        return
    n = len(steps)
    gap = 22
    total_h = max(120, y2 - y1)
    box_h = min(78, (total_h - gap * (n - 1)) // n)
    palette = [GOLD, SKY, EMERALD, VIOLET, CORAL]
    visible = max(1, int(math.ceil(n * min(1.0, progress * 1.35))))
    cur_y = y1 + max(0, (total_h - (box_h * n + gap * (n - 1))) // 2)

    for idx, step in enumerate(steps):
        active = idx < visible
        label = str(step).strip()
        color = palette[idx % len(palette)] if active else BORDER_SUBTLE
        draw.rounded_rectangle([x1, cur_y, x2, cur_y + box_h], radius=14, fill=CARD_ALT if active else "#0D121B", outline=color, width=3)
        draw.rounded_rectangle([x1, cur_y, x1 + 52, cur_y + box_h], radius=12, fill=color)
        draw_text_shaped(draw, (x1 + 19, cur_y + max(8, (box_h - 26) // 2)), str(idx + 1), 22, bold=True, fill="#0A0E14")

        if active:
            size = 18 if _has_devanagari(label) else 19
            lh = _line_height(size, label)
            wrapped = _wrap_text_px(draw, label, max(120, x2 - x1 - 88), size)[:2]
            ty = cur_y + max(8, (box_h - len(wrapped) * lh) // 2)
            for line in wrapped:
                draw_text_shaped(draw, (x1 + 68, ty), line, size, fill=TEXT_MAIN)
                ty += lh

        if idx < n - 1:
            mid_x = (x1 + x2) // 2
            draw.line([(mid_x, cur_y + box_h + 2), (mid_x, cur_y + box_h + gap - 6)], fill=TEXT_MUTED, width=3)
            draw.polygon([(mid_x - 7, cur_y + box_h + gap - 9), (mid_x + 7, cur_y + box_h + gap - 9), (mid_x, cur_y + box_h + gap - 1)], fill=TEXT_MUTED)
        cur_y += box_h + gap


def _draw_graph_plot(
    draw: ImageDraw.ImageDraw,
    x1: int,
    y1: int,
    x2: int,
    y2: int,
    curve_type: str,
    label: str,
    progress: float,
) -> None:
    w = max(100, x2 - x1)
    h = max(100, y2 - y1)
    ox = x1 + w // 2
    oy = y1 + h // 2

    for i in range(-4, 5):
        gx = ox + int(i * w / 10)
        gy = oy + int(i * h / 10)
        draw.line([(gx, y1), (gx, y2)], fill="#1E293B", width=1)
        draw.line([(x1, gy), (x2, gy)], fill="#1E293B", width=1)

    draw.line([(x1, oy), (x2, oy)], fill=TEXT_MUTED, width=3)
    draw.line([(ox, y1), (ox, y2)], fill=TEXT_MUTED, width=3)

    max_x = x1 + 10 + int((x2 - x1 - 20) * max(0.15, progress))
    pts: list[tuple[float, float]] = []
    for px in range(x1 + 10, max_x, 4):
        nx = (px - ox) / (w * 0.42)
        if curve_type == "sine":
            ny = math.sin(nx * math.pi) * 0.75
        elif curve_type == "linear":
            ny = nx * 0.75
        else:
            ny = (nx * nx) * 0.65 - 0.35
        py = oy - ny * (h * 0.42)
        if y1 + 4 <= py <= y2 - 4:
            pts.append((px, py))

    if len(pts) >= 2:
        draw.line(pts, fill=GOLD_BRIGHT, width=4)
    draw_text_shaped(draw, (x1 + 12, y1 + 8), label, 19, bold=True, fill=GOLD_BRIGHT)
