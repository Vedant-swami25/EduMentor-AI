"""Subject-aware programmatic educational visual generator (Pillow + NumPy).

Uses native Windows fonts including ``Nirmala.ttc`` so English, Hindi (Devanagari),
and Hinglish render crisply without downloads or external paid image APIs.
"""
from __future__ import annotations

import math
import textwrap
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

_FONT_CANDIDATES_REGULAR = [
    r"C:\Windows\Fonts\Nirmala.ttc",
    r"C:\Windows\Fonts\segoeui.ttf",
    r"C:\Windows\Fonts\arial.ttf",
]
_FONT_CANDIDATES_BOLD = [
    r"C:\Windows\Fonts\segoeuib.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
    r"C:\Windows\Fonts\Nirmala.ttc",
]
_FONT_CANDIDATES_MONO = [
    r"C:\Windows\Fonts\consolab.ttf",
    r"C:\Windows\Fonts\consola.ttf",
    r"C:\Windows\Fonts\arial.ttf",
]


def _has_devanagari(text: str) -> bool:
    return any("\u0900" <= ch <= "\u097f" for ch in (text or ""))


def load_font(size: int, bold: bool = False, mono: bool = False, text: str = "") -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    # Always prioritize Nirmala.ttc when text contains Hindi Devanagari characters
    if _has_devanagari(text):
        nirmala = Path(r"C:\Windows\Fonts\Nirmala.ttc")
        if nirmala.exists():
            try:
                return ImageFont.truetype(str(nirmala), size=size, index=1 if bold else 0)
            except Exception:
                return ImageFont.truetype(str(nirmala), size=size)

    candidates = _FONT_CANDIDATES_MONO if mono else _FONT_CANDIDATES_BOLD if bold else _FONT_CANDIDATES_REGULAR
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def _wrap_text(text: str, width_chars: int = 44) -> list[str]:
    lines: list[str] = []
    for raw in (text or "").splitlines():
        wrapped = textwrap.wrap(raw.strip(), width=width_chars) or [""]
        lines.extend(wrapped)
    return lines


def render_visual_panel(
    width: int,
    height: int,
    visual_type: str,
    title: str,
    payload: dict[str, Any] | None = None,
    subject_tag: str = "EduMentorAI",
) -> Image.Image:
    """Render a crisp educational slide/diagram panel of size ``(width, height)``."""
    data = payload or {}
    dark_mode = visual_type == "formula_card"
    bg = "#0F172A" if dark_mode else "#FFFFFF"
    fg = "#F8FAFC" if dark_mode else "#0F172A"
    muted = "#94A3B8" if dark_mode else "#475569"
    accent = "#38BDF8" if dark_mode else "#2563EB"

    img = Image.new("RGB", (width, height), bg)
    draw = ImageDraw.Draw(img)

    # Top accent bar
    draw.rectangle([0, 0, width, 8], fill=accent)

    # Subject pill & title
    pad = 40
    pill_font = load_font(16, bold=True, text=subject_tag)
    draw.text((pad, 24), subject_tag.upper(), font=pill_font, fill=accent)

    title_font = load_font(30, bold=True, text=title)
    y = 54
    for line in _wrap_text(title, width_chars=max(22, width // 22))[:2]:
        draw.text((pad, y), line, font=title_font, fill=fg)
        y += 38

    draw.line([(pad, y + 8), (width - pad, y + 8)], fill="#334155" if dark_mode else "#E2E8F0", width=2)
    y += 28

    if visual_type == "title_slide":
        subtitle = str(data.get("subtitle") or "")
        objectives = list(data.get("items") or [])
        if subtitle:
            sub_font = load_font(22, text=subtitle)
            for line in _wrap_text(subtitle, width_chars=max(28, width // 17))[:3]:
                draw.text((pad, y), line, font=sub_font, fill=muted)
                y += 30
            y += 16
        _draw_bullets(draw, objectives, pad, y, width - pad, height - 30, fg, accent)

    elif visual_type == "formula_card":
        formula = str(data.get("formula") or title)
        notes = list(data.get("items") or [])
        box_h = 110
        draw.rounded_rectangle(
            [pad, y, width - pad, y + box_h],
            radius=16,
            fill="#1E293B",
            outline=accent,
            width=3,
        )
        f_font = load_font(34, mono=not _has_devanagari(formula), bold=True, text=formula)
        draw.text((pad + 26, y + 34), formula[:48], font=f_font, fill="#E0F2FE")
        y += box_h + 28
        _draw_bullets(draw, notes, pad, y, width - pad, height - 30, "#E2E8F0", "#38BDF8")

    elif visual_type == "concept_diagram":
        steps = list(data.get("steps") or data.get("items") or [])
        _draw_flowchart(draw, steps[:5], pad, y, width - pad, height - 36, fg, muted)

    elif visual_type == "graph_plot":
        _draw_graph_plot(
            draw,
            x1=pad + 20,
            y1=y + 10,
            x2=width - pad - 20,
            y2=height - 46,
            curve_type=str(data.get("curve") or "quadratic"),
            label=str(data.get("label") or "y = f(x)"),
            fg=fg,
            accent=accent,
            muted=muted,
        )

    elif visual_type == "summary_board":
        items = list(data.get("items") or [])
        _draw_bullets(draw, items, pad, y, width - pad, height - 80, fg, "#10B981")
        next_topic = str(data.get("next_topic") or "")
        if next_topic:
            draw.rounded_rectangle(
                [pad, height - 68, width - pad, height - 22],
                radius=12,
                fill="#EFF6FF",
                outline="#93C5FD",
                width=2,
            )
            nf = load_font(18, bold=True, text=next_topic)
            draw.text((pad + 18, height - 56), f"Next Topic: {next_topic[:55]}", font=nf, fill="#1D4ED8")

    else:  # bullet_board default
        items = list(data.get("items") or [])
        _draw_bullets(draw, items, pad, y, width - pad, height - 30, fg, accent)

    return img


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
    chars_per_line = max(24, usable_w // 12)
    cur_y = y
    for item in items:
        text = str(item).strip()
        if not text:
            continue
        font = load_font(21, text=text)
        lines = _wrap_text(text, width_chars=chars_per_line)
        if cur_y + len(lines) * 28 > max_y:
            break
        draw.ellipse([x, cur_y + 8, x + 12, cur_y + 20], fill=bullet_color)
        for line in lines:
            draw.text((x + 24, cur_y), line, font=font, fill=fg)
            cur_y += 28
        cur_y += 12


def _draw_flowchart(
    draw: ImageDraw.ImageDraw,
    steps: list[Any],
    x1: int,
    y1: int,
    x2: int,
    y2: int,
    fg: str,
    muted: str,
) -> None:
    if not steps:
        return
    n = len(steps)
    gap = 26
    total_h = max(120, y2 - y1)
    box_h = min(78, (total_h - gap * (n - 1)) // n)
    palette = ["#2563EB", "#0D9488", "#7C3AED", "#D97706", "#059669"]

    cur_y = y1 + max(0, (total_h - (box_h * n + gap * (n - 1))) // 2)
    for idx, step in enumerate(steps):
        label = str(step).strip()
        color = palette[idx % len(palette)]
        draw.rounded_rectangle(
            [x1, cur_y, x2, cur_y + box_h],
            radius=14,
            fill="#F8FAFC",
            outline=color,
            width=3,
        )
        draw.rounded_rectangle([x1, cur_y, x1 + 52, cur_y + box_h], radius=12, fill=color)
        num_font = load_font(24, bold=True)
        draw.text((x1 + 18, cur_y + max(10, (box_h - 28) // 2)), str(idx + 1), font=num_font, fill="#FFFFFF")

        t_font = load_font(20, text=label)
        wrapped = _wrap_text(label, width_chars=max(24, (x2 - x1 - 90) // 11))[:2]
        ty = cur_y + max(8, (box_h - len(wrapped) * 24) // 2)
        for line in wrapped:
            draw.text((x1 + 68, ty), line, font=t_font, fill=fg)
            ty += 24

        if idx < n - 1:
            mid_x = (x1 + x2) // 2
            draw.line([(mid_x, cur_y + box_h + 2), (mid_x, cur_y + box_h + gap - 6)], fill=muted, width=3)
            draw.polygon(
                [
                    (mid_x - 8, cur_y + box_h + gap - 10),
                    (mid_x + 8, cur_y + box_h + gap - 10),
                    (mid_x, cur_y + box_h + gap - 1),
                ],
                fill=muted,
            )
        cur_y += box_h + gap


def _draw_graph_plot(
    draw: ImageDraw.ImageDraw,
    x1: int,
    y1: int,
    x2: int,
    y2: int,
    curve_type: str,
    label: str,
    fg: str,
    accent: str,
    muted: str,
) -> None:
    w = max(100, x2 - x1)
    h = max(100, y2 - y1)
    ox = x1 + w // 2
    oy = y1 + h // 2

    # Grid lines
    for i in range(-4, 5):
        gx = ox + int(i * w / 10)
        gy = oy + int(i * h / 10)
        draw.line([(gx, y1), (gx, y2)], fill="#E2E8F0", width=1)
        draw.line([(x1, gy), (x2, gy)], fill="#E2E8F0", width=1)

    # Axes
    draw.line([(x1, oy), (x2, oy)], fill=fg, width=3)
    draw.line([(ox, y1), (ox, y2)], fill=fg, width=3)

    pts: list[tuple[float, float]] = []
    for px in range(x1 + 10, x2 - 10, 4):
        nx = (px - ox) / (w * 0.42)
        if curve_type == "sine":
            ny = math.sin(nx * math.pi) * 0.75
        elif curve_type == "linear":
            ny = nx * 0.75
        else:  # quadratic
            ny = (nx * nx) * 0.65 - 0.35
        py = oy - ny * (h * 0.42)
        if y1 + 4 <= py <= y2 - 4:
            pts.append((px, py))

    if len(pts) >= 2:
        draw.line(pts, fill=accent, width=4)

    lbl_font = load_font(20, bold=True, text=label)
    draw.text((x1 + 12, y1 + 8), label, font=lbl_font, fill=muted)
