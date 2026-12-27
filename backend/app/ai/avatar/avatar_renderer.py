"""Lightweight 2D rigged AI teacher avatar renderer (Pillow + math).

Supports:
- Natural periodic blinking
- Subtle eye gaze movement
- Breathing idle loop & gentle head bob while speaking
- 6 facial expressions: neutral, happy, encouraging, thinking, explaining, emphasizing
- 5 hand gestures: idle, explaining, pointing, welcoming, summarizing
- 8 viseme mouth shapes: SIL, A, E, I, O, U, FV, MBP
- Zero GPU VRAM required (fast CPU rendering on RTX 3050 laptop hardware)
"""
from __future__ import annotations

import math

from PIL import Image, ImageDraw

from app.ai.avatar.avatar_registry import AvatarPreset, get_avatar_preset


def _hex_to_rgb(hx: str) -> tuple[int, int, int]:
    h = hx.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _draw_gradient_bg(w: int, h: int, top_hex: str, bot_hex: str) -> Image.Image:
    t = _hex_to_rgb(top_hex)
    b = _hex_to_rgb(bot_hex)
    img = Image.new("RGB", (w, h))
    draw = ImageDraw.Draw(img)
    for y in range(h):
        ratio = y / max(1, h - 1)
        r = int(t[0] + (b[0] - t[0]) * ratio)
        g = int(t[1] + (b[1] - t[1]) * ratio)
        bl = int(t[2] + (b[2] - t[2]) * ratio)
        draw.line([(0, y), (w, y)], fill=(r, g, bl))
    return img


def render_avatar_frame(
    width: int,
    height: int,
    t_sec: float,
    viseme: str = "SIL",
    expression: str = "explaining",
    gesture: str = "explaining",
    energy: float = 0.0,
    avatar_id: str | None = None,
    preset: AvatarPreset | None = None,
) -> Image.Image:
    """Render a crisp single frame of the animated 2D AI teacher avatar."""
    p = preset or get_avatar_preset(avatar_id)
    st = p.style

    img = _draw_gradient_bg(width, height, st["bg_top"], st["bg_bottom"])
    draw = ImageDraw.Draw(img)

    cx = width // 2
    scale = min(width, height) / 420.0
    speaking = viseme != "SIL" and energy > 0.05

    # Subtle natural motion
    breath_y = math.sin(t_sec * 1.9) * 3.0 * scale
    head_bob = (math.sin(t_sec * 5.2) * 3.2 * min(1.0, energy + 0.35) if speaking else 0.0) * scale
    head_sway = math.sin(t_sec * 1.3) * 2.5 * scale

    # Blink cycle (~every 3.7 seconds for ~0.16s)
    blink_phase = t_sec % 3.7
    is_blinking = 3.48 <= blink_phase <= 3.64
    gaze_x = math.sin(t_sec * 0.85) * 2.8 * scale
    gaze_y = math.cos(t_sec * 0.65) * 1.2 * scale

    # Soft decorative halo circle behind presenter
    halo_r = int(145 * scale)
    halo_cy = int(height * 0.44 + breath_y * 0.5)
    draw.ellipse(
        [cx - halo_r, halo_cy - halo_r, cx + halo_r, halo_cy + halo_r],
        fill="#FFFFFF",
    )

    # Shoulders & torso (blazer)
    shoulder_top = int(height * 0.63 + breath_y)
    torso_w = int(125 * scale)
    draw.rounded_rectangle(
        [cx - torso_w, shoulder_top, cx + torso_w, height + int(20 * scale)],
        radius=int(55 * scale),
        fill=st["outfit"],
    )
    # Shirt / collar V-neck
    draw.polygon(
        [
            (cx - int(32 * scale), shoulder_top),
            (cx + int(32 * scale), shoulder_top),
            (cx, shoulder_top + int(70 * scale)),
        ],
        fill=st["collar"],
    )
    # Lapel accent stripe
    draw.line(
        [(cx - int(30 * scale), shoulder_top + int(5 * scale)), (cx, shoulder_top + int(72 * scale))],
        fill=st["outfit_accent"],
        width=max(2, int(4 * scale)),
    )
    draw.line(
        [(cx + int(30 * scale), shoulder_top + int(5 * scale)), (cx, shoulder_top + int(72 * scale))],
        fill=st["outfit_accent"],
        width=max(2, int(4 * scale)),
    )

    # Animated Hand Gestures (drawn near shoulder edges so never blocking face)
    wave = math.sin(t_sec * (3.6 if speaking else 1.4)) * 10 * scale
    skin = st["skin"]
    if gesture == "pointing":
        # Right hand pointing toward diagram on right side
        hx = int(cx + 128 * scale + wave * 0.6)
        hy = int(shoulder_top + 12 * scale - abs(wave) * 0.5)
        draw.line(
            [(cx + int(88 * scale), shoulder_top + int(65 * scale)), (hx, hy)],
            fill=st["outfit"],
            width=max(8, int(22 * scale)),
        )
        draw.ellipse(
            [hx - int(16 * scale), hy - int(14 * scale), hx + int(16 * scale), hy + int(14 * scale)],
            fill=skin,
        )
        # Index finger pointing right
        draw.rounded_rectangle(
            [hx + int(8 * scale), hy - int(6 * scale), hx + int(34 * scale), hy + int(4 * scale)],
            radius=max(2, int(4 * scale)),
            fill=skin,
        )
    elif gesture == "welcoming":
        for side in (-1, 1):
            hx = int(cx + side * (112 * scale) + side * wave * 0.4)
            hy = int(shoulder_top + 28 * scale - wave * 0.5 * side)
            draw.line(
                [(cx + side * int(84 * scale), shoulder_top + int(70 * scale)), (hx, hy)],
                fill=st["outfit"],
                width=max(8, int(20 * scale)),
            )
            draw.ellipse(
                [hx - int(15 * scale), hy - int(15 * scale), hx + int(15 * scale), hy + int(15 * scale)],
                fill=skin,
            )
    elif gesture in {"explaining", "summarizing"} and speaking:
        hx = int(cx - 102 * scale + wave * 0.5)
        hy = int(shoulder_top + 38 * scale - abs(wave) * 0.6)
        draw.line(
            [(cx - int(76 * scale), shoulder_top + int(76 * scale)), (hx, hy)],
            fill=st["outfit"],
            width=max(8, int(20 * scale)),
        )
        draw.ellipse(
            [hx - int(14 * scale), hy - int(14 * scale), hx + int(14 * scale), hy + int(14 * scale)],
            fill=skin,
        )

    # Neck
    head_cx = int(cx + head_sway)
    head_cy = int(height * 0.43 + breath_y + head_bob)
    draw.rectangle(
        [
            head_cx - int(22 * scale),
            head_cy + int(56 * scale),
            head_cx + int(22 * scale),
            shoulder_top + int(12 * scale),
        ],
        fill=st["skin_shadow"],
    )

    # Back hair for long-hair persona
    if st.get("hair_style") == "long":
        draw.rounded_rectangle(
            [
                head_cx - int(84 * scale),
                head_cy - int(80 * scale),
                head_cx + int(84 * scale),
                head_cy + int(98 * scale),
            ],
            radius=int(64 * scale),
            fill=st["hair"],
        )

    # Ears
    ear_r = int(14 * scale)
    draw.ellipse(
        [head_cx - int(72 * scale) - ear_r, head_cy - ear_r, head_cx - int(72 * scale) + ear_r, head_cy + ear_r],
        fill=st["skin_shadow"],
    )
    draw.ellipse(
        [head_cx + int(72 * scale) - ear_r, head_cy - ear_r, head_cx + int(72 * scale) + ear_r, head_cy + ear_r],
        fill=st["skin_shadow"],
    )

    # Head oval
    hw, hh = int(68 * scale), int(80 * scale)
    draw.ellipse([head_cx - hw, head_cy - hh, head_cx + hw, head_cy + hh], fill=skin)

    # Front hair cap
    draw.pieslice(
        [head_cx - hw - int(5 * scale), head_cy - hh - int(10 * scale), head_cx + hw + int(5 * scale), head_cy + int(18 * scale)],
        start=185,
        end=355,
        fill=st["hair"],
    )

    # Soft cheek warmth
    cheek_y = head_cy + int(16 * scale)
    for side in (-1, 1):
        chx = head_cx + side * int(38 * scale)
        draw.ellipse(
            [chx - int(12 * scale), cheek_y - int(6 * scale), chx + int(12 * scale), cheek_y + int(6 * scale)],
            fill="#F4A6A6",
        )

    # Eyebrows (expression driven)
    brow_y = head_cy - int(26 * scale)
    brow_lift = {
        "happy": -4,
        "encouraging": -3,
        "emphasizing": -6,
        "thinking": -2,
        "explaining": -1,
        "neutral": 0,
    }.get(expression, 0) * scale
    for side in (-1, 1):
        bx1 = head_cx + side * int(14 * scale)
        bx2 = head_cx + side * int(42 * scale)
        tilt = (-4 * scale if expression == "thinking" and side == -1 else 2 * scale if expression == "emphasizing" else 0)
        draw.line(
            [(bx1, brow_y + brow_lift + tilt), (bx2, brow_y + brow_lift - tilt)],
            fill=st["hair"],
            width=max(2, int(4 * scale)),
        )

    # Eyes (blinking + subtle gaze drift)
    eye_y = head_cy - int(6 * scale)
    for side in (-1, 1):
        ex = head_cx + side * int(27 * scale)
        if is_blinking:
            draw.arc(
                [ex - int(11 * scale), eye_y - int(4 * scale), ex + int(11 * scale), eye_y + int(6 * scale)],
                start=0,
                end=180,
                fill="#1F2937",
                width=max(2, int(3 * scale)),
            )
        else:
            draw.ellipse(
                [ex - int(11 * scale), eye_y - int(9 * scale), ex + int(11 * scale), eye_y + int(9 * scale)],
                fill="#FFFFFF",
                outline="#374151",
                width=max(1, int(1.5 * scale)),
            )
            px, py = int(ex + gaze_x), int(eye_y + gaze_y)
            pr = int(5.5 * scale)
            draw.ellipse([px - pr, py - pr, px + pr, py + pr], fill="#1F2937")
            # Catchlight
            draw.ellipse(
                [px - int(2 * scale), py - int(3 * scale), px + int(1 * scale), py],
                fill="#FFFFFF",
            )

    # Optional glasses
    if st.get("glasses"):
        for side in (-1, 1):
            ex = head_cx + side * int(27 * scale)
            draw.rounded_rectangle(
                [ex - int(18 * scale), eye_y - int(14 * scale), ex + int(18 * scale), eye_y + int(14 * scale)],
                radius=int(8 * scale),
                outline="#334155",
                width=max(2, int(2.5 * scale)),
            )
        draw.line(
            [(head_cx - int(9 * scale), eye_y - int(2 * scale)), (head_cx + int(9 * scale), eye_y - int(2 * scale))],
            fill="#334155",
            width=max(2, int(2.5 * scale)),
        )

    # Nose
    draw.arc(
        [head_cx - int(6 * scale), head_cy + int(2 * scale), head_cx + int(6 * scale), head_cy + int(18 * scale)],
        start=10,
        end=170,
        fill=st["skin_shadow"],
        width=max(1, int(2 * scale)),
    )

    # Viseme-driven mouth shapes
    mouth_y = head_cy + int(38 * scale)
    _draw_mouth(draw, head_cx, mouth_y, scale, viseme, expression)

    return img


def _draw_mouth(
    draw: ImageDraw.ImageDraw,
    cx: int,
    cy: int,
    scale: float,
    viseme: str,
    expression: str,
) -> None:
    lip = "#9F3A3A"
    inner = "#4A151B"
    teeth = "#F8FAFC"

    if viseme == "SIL":
        if expression in {"happy", "encouraging", "welcoming"}:
            draw.arc(
                [cx - int(20 * scale), cy - int(12 * scale), cx + int(20 * scale), cy + int(10 * scale)],
                start=15,
                end=165,
                fill=lip,
                width=max(2, int(3.5 * scale)),
            )
        else:
            draw.arc(
                [cx - int(16 * scale), cy - int(6 * scale), cx + int(16 * scale), cy + int(6 * scale)],
                start=10,
                end=170,
                fill=lip,
                width=max(2, int(3 * scale)),
            )
    elif viseme == "A":
        draw.ellipse(
            [cx - int(17 * scale), cy - int(10 * scale), cx + int(17 * scale), cy + int(14 * scale)],
            fill=inner,
            outline=lip,
            width=max(2, int(3 * scale)),
        )
        draw.rectangle(
            [cx - int(10 * scale), cy - int(8 * scale), cx + int(10 * scale), cy - int(3 * scale)],
            fill=teeth,
        )
    elif viseme == "E":
        draw.rounded_rectangle(
            [cx - int(19 * scale), cy - int(6 * scale), cx + int(19 * scale), cy + int(8 * scale)],
            radius=int(6 * scale),
            fill=inner,
            outline=lip,
            width=max(2, int(2.5 * scale)),
        )
        draw.rectangle(
            [cx - int(12 * scale), cy - int(4 * scale), cx + int(12 * scale), cy + int(1 * scale)],
            fill=teeth,
        )
    elif viseme == "I":
        draw.rounded_rectangle(
            [cx - int(20 * scale), cy - int(5 * scale), cx + int(20 * scale), cy + int(5 * scale)],
            radius=int(5 * scale),
            fill=teeth,
            outline=lip,
            width=max(2, int(2.5 * scale)),
        )
    elif viseme == "O":
        draw.ellipse(
            [cx - int(12 * scale), cy - int(12 * scale), cx + int(12 * scale), cy + int(12 * scale)],
            fill=inner,
            outline=lip,
            width=max(2, int(3 * scale)),
        )
    elif viseme == "U":
        draw.ellipse(
            [cx - int(8 * scale), cy - int(9 * scale), cx + int(8 * scale), cy + int(9 * scale)],
            fill=inner,
            outline=lip,
            width=max(2, int(3 * scale)),
        )
    elif viseme == "FV":
        draw.rounded_rectangle(
            [cx - int(15 * scale), cy - int(3 * scale), cx + int(15 * scale), cy + int(4 * scale)],
            radius=int(3 * scale),
            fill=teeth,
            outline=lip,
            width=max(2, int(3 * scale)),
        )
    else:  # MBP (closed pressed lips)
        draw.line(
            [(cx - int(15 * scale), cy), (cx + int(15 * scale), cy)],
            fill=lip,
            width=max(3, int(4.5 * scale)),
        )
