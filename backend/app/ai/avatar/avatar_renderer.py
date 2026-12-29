"""Smooth 2x-supersampled animated human teacher avatar renderer (Pillow, CPU-fast).

Design goals:
- Clean, friendly, professional human teacher characters (male & female options).
- Zero distorted pixel-warping, zero glitching, zero choppy frame snapping.
- Continuous smooth sinusoidal motion (breathing, head nod/tilt, gentle sway,
  articulated arm/hand gestures, and pointing toward educational diagrams).
- Smooth curved blinking (no hard flicker), subtle gaze drift, expressive eyebrows,
  and 8-viseme lip-sync (SIL, MBP, FV, I, E, U, O, A) synced to Mithi TTS audio.
- Rendered at 2x resolution and LANCZOS-downsampled for crisp, anti-aliased edges.
"""
from __future__ import annotations

import math
from functools import lru_cache

from PIL import Image, ImageDraw

from app.ai.avatar.avatar_registry import AvatarPreset, get_avatar_preset

_SS = 2  # 2x supersampling for silky anti-aliased lines and curves


def _hex_to_rgb(hx: str) -> tuple[int, int, int]:
    h = hx.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _shade(hx: str, factor: float) -> str:
    r, g, b = _hex_to_rgb(hx)
    return (
        f"#{max(0, min(255, int(r * factor))):02x}"
        f"{max(0, min(255, int(g * factor))):02x}"
        f"{max(0, min(255, int(b * factor))):02x}"
    )


def _smooth_blink_amount(t_sec: float) -> float:
    """Smooth eyelid closure [0..1] on a natural, non-robotic cadence."""
    cycle = 14.8
    phase = t_sec % cycle
    for start in (2.3, 6.1, 9.7, 13.4):
        dur = 0.22
        if start <= phase <= start + dur:
            u = (phase - start) / dur
            return math.sin(u * math.pi)
    return 0.0


@lru_cache(maxsize=16)
def _cached_studio_bg(w: int, h: int) -> Image.Image:
    """Warm, calm Golden & Black digital classroom backdrop with soft halo depth."""
    sw, sh = w * _SS, h * _SS
    top = _hex_to_rgb("#111A29")
    bot = _hex_to_rgb("#070B12")
    img = Image.new("RGB", (sw, sh))
    draw = ImageDraw.Draw(img)
    for y in range(sh):
        ratio = y / max(1, sh - 1)
        r = int(top[0] + (bot[0] - top[0]) * ratio)
        g = int(top[1] + (bot[1] - top[1]) * ratio)
        b = int(top[2] + (bot[2] - top[2]) * ratio)
        draw.line([(0, y), (sw, y)], fill=(r, g, b))

    # Subtle studio glow behind presenter
    cx = sw // 2
    cy = int(sh * 0.42)
    rad = int(min(sw, sh) * 0.39)
    draw.ellipse([cx - rad - 10, cy - rad - 10, cx + rad + 10, cy + rad + 10], fill="#1C1914")
    draw.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill="#162133", outline="#9D7D2B", width=3)

    # Outer muted-gold border
    draw.rounded_rectangle([3, 3, sw - 4, sh - 4], radius=24, outline="#3B311B", width=4)
    return img


def avatar_state_key(
    width: int,
    height: int,
    t_sec: float,
    viseme: str = "SIL",
    expression: str = "explaining",
    gesture: str = "explaining",
    energy: float = 0.0,
    avatar_id: str | None = None,
) -> tuple:
    """Smoothly quantized state key so motion stays fluid with efficient caching."""
    speaking = viseme != "SIL" and energy > 0.05
    breath_q = round(math.sin(t_sec * 1.4) * 2)
    nod_q = round(math.sin(t_sec * 3.8) * min(1.0, 0.35 + energy) * 2) if speaking else 0
    sway_q = round(math.sin(t_sec * 0.95) * 2)
    gesture_q = round(math.sin(t_sec * (2.2 if speaking else 1.05)) * 4)
    blink_q = round(_smooth_blink_amount(t_sec) * 3)
    gaze_q = round(math.sin(t_sec * 0.65) * 1)
    return (
        avatar_id or "default",
        width,
        height,
        viseme,
        expression,
        gesture,
        speaking,
        breath_q,
        nod_q,
        sway_q,
        gesture_q,
        blink_q,
        gaze_q,
    )


def _draw_capsule(
    draw: ImageDraw.ImageDraw,
    p1: tuple[float, float],
    p2: tuple[float, float],
    width: float,
    color: str,
    outline_color: str | None = None,
) -> None:
    """Draw a smooth anti-aliased limb segment with rounded joint end-caps."""
    if outline_color:
        ow = width + max(3.0, width * 0.14)
        draw.line([p1, p2], fill=outline_color, width=int(round(ow)))
        ro = ow * 0.5
        for px, py in (p1, p2):
            draw.ellipse([px - ro, py - ro, px + ro, py + ro], fill=outline_color)
    draw.line([p1, p2], fill=color, width=int(round(width)))
    r = width * 0.5
    for px, py in (p1, p2):
        draw.ellipse([px - r, py - r, px + r, py + r], fill=color)


def _draw_hand(
    draw: ImageDraw.ImageDraw,
    wrist: tuple[float, float],
    scale: float,
    skin: str,
    skin_shadow: str,
    mode: str,
    dir_x: int,
    tilt_rad: float = 0.0,
) -> None:
    """Clean, natural-looking hand oriented smoothly toward its gesture direction."""
    wx, wy = wrist
    palm_w = 13.5 * scale
    palm_h = 12.5 * scale
    cx = wx + dir_x * (6.0 * scale)
    cy = wy - 1.5 * scale

    draw.ellipse(
        [cx - palm_w, cy - palm_h, cx + palm_w, cy + palm_h],
        fill=skin,
        outline=skin_shadow,
        width=max(1, int(1.6 * scale)),
    )

    if mode == "point":
        # Extended pointing index finger angled gently upward toward board
        fx = cx + dir_x * (28 * scale)
        fy = cy - (10 * scale) + math.sin(tilt_rad) * 3 * scale
        _draw_capsule(draw, (cx + dir_x * 4 * scale, cy - 3 * scale), (fx, fy), 6.2 * scale, skin, skin_shadow)
        # Soft tucked fingers
        for dy in (1.0, 5.5):
            _draw_capsule(
                draw,
                (cx - dir_x * 2 * scale, cy + dy * scale),
                (cx + dir_x * 7 * scale, cy + dy * scale),
                5.4 * scale,
                skin,
                skin_shadow,
            )
    else:
        # Warm open-palm explaining fingers
        angles = (-0.34, -0.10, 0.14, 0.36)
        lengths = (15.5, 19.0, 17.5, 13.5)
        for ang, fl in zip(angles, lengths, strict=True):
            a = ang + tilt_rad * 0.25
            bx = cx + dir_x * 6 * scale
            by = cy + math.sin(a) * 9 * scale
            tx = bx + dir_x * math.cos(a) * fl * scale
            ty = by + math.sin(a) * fl * scale * 0.72
            _draw_capsule(draw, (bx, by), (tx, ty), 4.6 * scale, skin)
        # Natural thumb upward
        _draw_capsule(
            draw,
            (cx - dir_x * 1 * scale, cy - 5 * scale),
            (cx + dir_x * 2 * scale, cy - 16.5 * scale),
            5.2 * scale,
            skin,
        )


def _draw_arm(
    draw: ImageDraw.ImageDraw,
    shoulder: tuple[float, float],
    elbow: tuple[float, float],
    wrist: tuple[float, float],
    scale: float,
    outfit: str,
    outfit_dark: str,
    cuff: str,
    skin: str,
    skin_shadow: str,
    mode: str,
    dir_x: int,
    tilt_rad: float = 0.0,
) -> None:
    """Articulated blazer sleeve + cuff + clean expressive hand."""
    _draw_capsule(draw, shoulder, elbow, 26 * scale, outfit, outfit_dark)
    _draw_capsule(draw, elbow, wrist, 21.5 * scale, outfit, outfit_dark)
    # Shirt cuff at wrist
    cr = 9.5 * scale
    draw.ellipse([wrist[0] - cr, wrist[1] - cr, wrist[0] + cr, wrist[1] + cr], fill=cuff)
    _draw_hand(draw, wrist, scale, skin, skin_shadow, mode=mode, dir_x=dir_x, tilt_rad=tilt_rad)


def _draw_mouth(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    scale: float,
    viseme: str,
    expression: str,
    energy: float,
) -> None:
    """Clean, natural lip-sync shapes matched to speech visemes & energy."""
    lip = "#A84A4B"
    inner = "#4A1A20"
    tongue = "#C5656A"
    teeth = "#F5F3EE"
    e_scale = 0.72 + 0.38 * max(0.0, min(1.0, energy))

    if viseme == "SIL":
        if expression in {"happy", "encouraging", "welcoming"}:
            draw.arc(
                [cx - 17 * scale, cy - 10 * scale, cx + 17 * scale, cy + 9 * scale],
                start=15,
                end=165,
                fill=lip,
                width=max(2, int(3.4 * scale)),
            )
        else:
            draw.arc(
                [cx - 14 * scale, cy - 6 * scale, cx + 14 * scale, cy + 6 * scale],
                start=12,
                end=168,
                fill=lip,
                width=max(2, int(3.0 * scale)),
            )
    elif viseme == "MBP":
        draw.line(
            [(cx - 14 * scale, cy), (cx + 14 * scale, cy)],
            fill=lip,
            width=max(3, int(3.8 * scale)),
        )
    elif viseme == "FV":
        rx, ry = 14 * scale, 4.2 * scale
        draw.rounded_rectangle(
            [cx - rx, cy - ry, cx + rx, cy + ry],
            radius=max(2, int(3.5 * scale)),
            fill=teeth,
            outline=lip,
            width=max(2, int(2.6 * scale)),
        )
    elif viseme == "I":
        rx, ry = 17.5 * scale, 5.2 * scale * e_scale
        draw.rounded_rectangle(
            [cx - rx, cy - ry, cx + rx, cy + ry],
            radius=max(2, int(4.5 * scale)),
            fill=teeth,
            outline=lip,
            width=max(2, int(2.5 * scale)),
        )
    elif viseme == "E":
        rx, ry = 16 * scale, 7.0 * scale * e_scale
        draw.rounded_rectangle(
            [cx - rx, cy - ry, cx + rx, cy + ry],
            radius=max(3, int(5.5 * scale)),
            fill=inner,
            outline=lip,
            width=max(2, int(2.6 * scale)),
        )
        draw.rectangle(
            [cx - 10 * scale, cy - ry + 2 * scale, cx + 10 * scale, cy - ry * 0.25],
            fill=teeth,
        )
    elif viseme == "U":
        rx, ry = 8.5 * scale, 8.2 * scale * e_scale
        draw.ellipse(
            [cx - rx, cy - ry, cx + rx, cy + ry],
            fill=inner,
            outline=lip,
            width=max(2, int(2.8 * scale)),
        )
    elif viseme == "O":
        rx, ry = 11 * scale, 11.5 * scale * e_scale
        draw.ellipse(
            [cx - rx, cy - ry, cx + rx, cy + ry],
            fill=inner,
            outline=lip,
            width=max(2, int(2.8 * scale)),
        )
        draw.ellipse(
            [cx - 6 * scale, cy + 2 * scale, cx + 6 * scale, cy + ry - 2 * scale],
            fill=tongue,
        )
    else:  # A
        rx, ry = 14.5 * scale, 11.5 * scale * e_scale
        draw.ellipse(
            [cx - rx, cy - ry * 0.78, cx + rx, cy + ry],
            fill=inner,
            outline=lip,
            width=max(2, int(2.7 * scale)),
        )
        draw.rounded_rectangle(
            [cx - 8.5 * scale, cy - ry * 0.56, cx + 8.5 * scale, cy - ry * 0.16],
            radius=max(1, int(2.0 * scale)),
            fill=teeth,
        )
        draw.ellipse(
            [cx - 7.0 * scale, cy + ry * 0.24, cx + 7.0 * scale, cy + ry * 0.80],
            fill=tongue,
        )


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
    point_dir: int = 1,
) -> Image.Image:
    """Render a smooth, glitch-free, 2x-supersampled animated human teacher frame."""
    p = preset or get_avatar_preset(avatar_id)
    st = p.style
    is_male = p.gender == "male" or p.id.startswith(("male_", "arjun", "teacher_05"))
    has_beard = p.id == "male_teacher_02"
    has_glasses = bool(st.get("glasses"))

    img = _cached_studio_bg(width, height).copy()
    draw = ImageDraw.Draw(img)

    sw, sh = width * _SS, height * _SS
    cx = sw * 0.5
    scale = min(sw / 380.0, sh / 520.0)
    speaking = viseme != "SIL" and energy > 0.05

    # Continuous silky-smooth motion (NO choppy rounding jumps!)
    breath = math.sin(t_sec * 1.4) * 2.4 * scale
    head_nod = math.sin(t_sec * 3.8) * min(1.0, 0.35 + energy) * 2.2 * scale if speaking else 0.0
    head_sway = math.sin(t_sec * 0.95) * 3.2 * scale
    g_wave = math.sin(t_sec * (2.2 if speaking else 1.05))
    blink_amt = _smooth_blink_amount(t_sec)
    gaze_x = math.sin(t_sec * 0.65) * 2.1 * scale

    outfit = st.get("outfit", "#1C2E4A")
    outfit_dark = _shade(outfit, 0.62)
    gold = "#D4AF37"
    collar = "#F8FAFC"
    skin = st.get("skin", "#EBC09C")
    skin_shadow = st.get("skin_shadow", "#D4A37E")
    hair = st.get("hair", "#231A16")

    head_cx = cx + head_sway
    head_cy = sh * 0.415 + breath + head_nod
    sh_y = sh * 0.56 + breath
    desk_y = sh * 0.90

    # Back hair for female teachers (sits cleanly behind shoulders)
    if not is_male:
        draw.rounded_rectangle(
            [head_cx - 72 * scale, head_cy - 68 * scale, head_cx + 72 * scale, sh_y + 42 * scale],
            radius=int(38 * scale),
            fill=hair,
        )

    # ── Seamless Torso & Tailored Blazer (no horizontal seam!) ──
    torso_hw = 94 * scale
    draw.pieslice(
        [cx - torso_hw, sh_y - 10 * scale, cx + torso_hw, sh_y + 112 * scale],
        start=180,
        end=360,
        fill=outfit,
    )
    draw.rectangle(
        [cx - torso_hw, sh_y + 48 * scale, cx + torso_hw, desk_y],
        fill=outfit,
    )
    # Soft outer shoulder/side blazer borders only (zero seam across chest)
    draw.line([(cx - torso_hw, sh_y + 50 * scale), (cx - torso_hw, desk_y)], fill=outfit_dark, width=max(2, int(2.2 * scale)))
    draw.line([(cx + torso_hw, sh_y + 50 * scale), (cx + torso_hw, desk_y)], fill=outfit_dark, width=max(2, int(2.2 * scale)))
    # Shirt / blouse inner V
    draw.polygon([(cx - 30 * scale, sh_y), (cx + 30 * scale, sh_y), (cx, sh_y + 92 * scale)], fill=collar)
    # Lapels
    draw.polygon(
        [(cx - 30 * scale, sh_y), (cx - 54 * scale, sh_y + 20 * scale), (cx - 21 * scale, sh_y + 78 * scale), (cx, sh_y + 94 * scale)],
        fill=outfit_dark,
    )
    draw.polygon(
        [(cx + 30 * scale, sh_y), (cx + 54 * scale, sh_y + 20 * scale), (cx + 21 * scale, sh_y + 78 * scale), (cx, sh_y + 94 * scale)],
        fill=outfit_dark,
    )
    if is_male:
        # Crisp tie
        draw.polygon(
            [
                (cx - 5.5 * scale, sh_y + 18 * scale),
                (cx + 5.5 * scale, sh_y + 18 * scale),
                (cx + 8.5 * scale, sh_y + 82 * scale),
                (cx, sh_y + 96 * scale),
                (cx - 8.5 * scale, sh_y + 82 * scale),
            ],
            fill=gold,
        )
    else:
        # Delicate gold pendant necklace
        draw.arc([cx - 20 * scale, sh_y + 14 * scale, cx + 20 * scale, sh_y + 42 * scale], start=15, end=165, fill=gold, width=max(2, int(2.2 * scale)))
        draw.ellipse([cx - 3.5 * scale, sh_y + 38 * scale, cx + 3.5 * scale, sh_y + 46 * scale], fill="#F9D976")
    if is_male:
        # Subtle pocket square for male blazer only
        draw.polygon(
            [(cx + 42 * scale, sh_y + 58 * scale), (cx + 62 * scale, sh_y + 58 * scale), (cx + 58 * scale, sh_y + 49 * scale), (cx + 51 * scale, sh_y + 54 * scale), (cx + 46 * scale, sh_y + 48 * scale)],
            fill=gold,
        )

    # ── Smooth Articulated Arms & Hands (always point toward diagram!) ──
    left_sh = (cx - 90 * scale, sh_y + 34 * scale)
    right_sh = (cx + 90 * scale, sh_y + 34 * scale)
    wave_px = g_wave * (8.5 if speaking else 2.8) * scale

    if gesture == "pointing":
        if point_dir < 0:
            l_el = (cx - 116 * scale, sh_y + 70 * scale)
            l_wr = (cx - 140 * scale - wave_px * 0.25, sh_y + 28 * scale + wave_px * 0.3)
            r_el = (cx + 112 * scale, sh_y + 92 * scale)
            r_wr = (cx + 88 * scale, sh_y + 112 * scale - wave_px * 0.25)
            l_mode, r_mode = "point", "open"
        else:
            l_el = (cx - 112 * scale, sh_y + 92 * scale)
            l_wr = (cx - 88 * scale, sh_y + 112 * scale - wave_px * 0.25)
            r_el = (cx + 116 * scale, sh_y + 70 * scale)
            r_wr = (cx + 140 * scale + wave_px * 0.25, sh_y + 28 * scale + wave_px * 0.3)
            l_mode, r_mode = "open", "point"
    elif gesture == "welcoming":
        l_el = (cx - 118 * scale, sh_y + 84 * scale)
        l_wr = (cx - 108 * scale - wave_px * 0.22, sh_y + 42 * scale - abs(wave_px) * 0.25)
        r_el = (cx + 118 * scale, sh_y + 84 * scale)
        r_wr = (cx + 108 * scale + wave_px * 0.22, sh_y + 42 * scale - abs(wave_px) * 0.25)
        l_mode, r_mode = "open", "open"
    elif gesture == "summarizing":
        l_el = (cx - 114 * scale, sh_y + 90 * scale)
        l_wr = (cx - 66 * scale, sh_y + 80 * scale + wave_px * 0.28)
        r_el = (cx + 114 * scale, sh_y + 90 * scale)
        r_wr = (cx + 66 * scale, sh_y + 80 * scale - wave_px * 0.28)
        l_mode, r_mode = "open", "open"
    else:  # explaining | idle
        l_el = (cx - 114 * scale, sh_y + 90 * scale)
        l_wr = (cx - 94 * scale, sh_y + 66 * scale + wave_px * 0.65)
        r_el = (cx + 114 * scale, sh_y + 90 * scale)
        r_wr = (cx + 94 * scale, sh_y + 66 * scale - wave_px * 0.65)
        l_mode, r_mode = "open", "open"

    _draw_arm(draw, left_sh, l_el, l_wr, scale, outfit, outfit_dark, collar, skin, skin_shadow, l_mode, dir_x=-1, tilt_rad=g_wave * 0.35)
    _draw_arm(draw, right_sh, r_el, r_wr, scale, outfit, outfit_dark, collar, skin, skin_shadow, r_mode, dir_x=1, tilt_rad=-g_wave * 0.35)

    # Crisp desk foreground edge
    draw.rectangle([0, desk_y, sw, sh], fill="#0E131B")
    draw.line([(0, desk_y), (sw, desk_y)], fill=gold, width=4)

    # ── Neck & Head (smooth proportions) ──
    draw.rounded_rectangle(
        [head_cx - 21 * scale, head_cy + 46 * scale, head_cx + 21 * scale, sh_y + 18 * scale],
        radius=int(9 * scale),
        fill=skin_shadow,
    )
    # Ears
    ear_r = 11.5 * scale
    for side in (-1, 1):
        ex = head_cx + side * 63 * scale
        draw.ellipse([ex - ear_r, head_cy - ear_r + 4 * scale, ex + ear_r, head_cy + ear_r + 4 * scale], fill=skin_shadow)

    # Face oval
    hw, hh = 61 * scale, 72 * scale
    draw.ellipse([head_cx - hw, head_cy - hh, head_cx + hw, head_cy + hh], fill=skin)

    # Subtle trimmed beard for Prof. Vikram
    if has_beard:
        draw.pieslice(
            [head_cx - hw + 5 * scale, head_cy - 6 * scale, head_cx + hw - 5 * scale, head_cy + hh + 2 * scale],
            start=10,
            end=170,
            fill=_shade(hair, 1.15),
        )
        # Re-open crisp skin around mouth
        draw.ellipse([head_cx - 28 * scale, head_cy + 20 * scale, head_cx + 28 * scale, head_cy + 52 * scale], fill=skin)

    # Styled hair
    draw.pieslice(
        [head_cx - hw - 4 * scale, head_cy - hh - 10 * scale, head_cx + hw + 4 * scale, head_cy + 14 * scale],
        start=184,
        end=356,
        fill=hair,
    )
    if not is_male:
        draw.pieslice(
            [head_cx - 64 * scale, head_cy - 70 * scale, head_cx + 24 * scale, head_cy - 10 * scale],
            start=190,
            end=340,
            fill=hair,
        )

    # Soft cheek warmth
    if not has_beard:
        cheek_y = head_cy + 16 * scale
        for side in (-1, 1):
            chx = head_cx + side * 32 * scale
            draw.ellipse([chx - 10 * scale, cheek_y - 4.5 * scale, chx + 10 * scale, cheek_y + 4.5 * scale], fill="#E7A5A0")

    # Expressive Eyebrows (subtle continuous prosody lift)
    brow_y = head_cy - 24 * scale
    base_lift = {
        "happy": -3.5,
        "welcoming": -3.5,
        "encouraging": -2.8,
        "emphasizing": -4.5,
        "thinking": -1.8,
        "explaining": -1.0,
    }.get(expression, 0.0)
    dyn_lift = math.sin(t_sec * 2.6) * 1.4 * energy if speaking else 0.0
    lift = (base_lift + dyn_lift) * scale
    for side in (-1, 1):
        bx1 = head_cx + side * 12 * scale
        bx2 = head_cx + side * 37 * scale
        tilt = -2.2 * scale if expression == "thinking" and side == -1 else 1.5 * scale if expression == "emphasizing" else 0.0
        draw.line([(bx1, brow_y + lift + tilt), (bx2, brow_y + lift - tilt)], fill=hair, width=max(2, int(3.8 * scale)))

    # Smooth Eyes with Continuous Eyelid Blinking
    eye_y = head_cy - 6 * scale
    for side in (-1, 1):
        ex = head_cx + side * 24 * scale
        if blink_amt >= 0.72:
            draw.arc(
                [ex - 10 * scale, eye_y - 2 * scale, ex + 10 * scale, eye_y + 6 * scale],
                start=10,
                end=170,
                fill="#1F2937",
                width=max(2, int(2.8 * scale)),
            )
        else:
            open_h = max(2.2, 8.0 * (1.0 - blink_amt * 0.82)) * scale
            draw.ellipse(
                [ex - 10.5 * scale, eye_y - open_h, ex + 10.5 * scale, eye_y + open_h],
                fill="#FFFFFF",
                outline="#374151",
                width=max(1, int(1.4 * scale)),
            )
            px = ex + gaze_x
            ir = min(open_h * 0.86, 5.4 * scale)
            pr = min(open_h * 0.56, 3.1 * scale)
            draw.ellipse([px - ir, eye_y - ir, px + ir, eye_y + ir], fill="#3B2B23")
            draw.ellipse([px - pr, eye_y - pr, px + pr, eye_y + pr], fill="#0F172A")
            if blink_amt < 0.35:
                draw.ellipse([px - 2.2 * scale, eye_y - 2.8 * scale, px + 0.8 * scale, eye_y + 0.2 * scale], fill="#FFFFFF")

    # Optional thin professional glasses
    if has_glasses:
        for side in (-1, 1):
            ex = head_cx + side * 24 * scale
            draw.rounded_rectangle(
                [ex - 16.5 * scale, eye_y - 12 * scale, ex + 16.5 * scale, eye_y + 11.5 * scale],
                radius=int(6 * scale),
                outline=gold,
                width=max(2, int(2.1 * scale)),
            )
        draw.line([(head_cx - 7.5 * scale, eye_y - 2 * scale), (head_cx + 7.5 * scale, eye_y - 2 * scale)], fill=gold, width=max(2, int(2.1 * scale)))

    # Soft nose contour
    draw.arc([head_cx - 4.8 * scale, head_cy + 4 * scale, head_cx + 4.8 * scale, head_cy + 16.5 * scale], start=12, end=168, fill=skin_shadow, width=max(1, int(2.0 * scale)))

    # Smooth audio-driven lip-sync mouth
    _draw_mouth(draw, head_cx, head_cy + 35 * scale, scale, viseme, expression, energy)

    # Fast anti-aliased 2x->1x downsample (BILINEAR is ~3x faster than LANCZOS on clean vectors)
    return img.resize((width, height), Image.Resampling.BILINEAR)
