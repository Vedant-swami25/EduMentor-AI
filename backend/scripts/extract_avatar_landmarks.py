"""One-time offline MediaPipe Face Landmarker extractor for presenter meta.json.

Uses Apache-2.0 ``D:\\EduMentorAI\\avatars\\models\\mediapipe\\face_landmarker.task``
to write exact normalized facial polygons (lips, eyes, eyebrows, chin, shoulders)
into each teacher's ``meta.json`` AND create a standardized ``explaining.png``.

Running this offline keeps runtime Docker images tiny (zero MediaPipe wheel needed
at serving time).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

MODEL_PATH = Path(r"D:\EduMentorAI\avatars\models\mediapipe\face_landmarker.task")
PRESENTERS_ROOT = Path(r"D:\EduMentorAI\avatars\presenters")

# Standard MediaPipe 478-landmark indices
OUTER_LIP = [61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291, 409, 270, 269, 267, 0, 37, 39, 40, 185]
INNER_LIP = [78, 95, 88, 178, 87, 14, 317, 402, 318, 324, 308, 415, 310, 311, 312, 13, 82, 81, 80, 191]
EYE_LEFT = [33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246]
EYE_RIGHT = [362, 382, 381, 380, 374, 373, 390, 249, 263, 466, 388, 387, 386, 385, 384, 398]
BROW_LEFT = [70, 63, 105, 66, 107, 55, 65, 52, 53, 46]
BROW_RIGHT = [300, 293, 334, 296, 336, 285, 295, 282, 283, 276]
CHIN_IDX = 152
NOSE_TIP_IDX = 1


def _poly(lms: list[Any], indices: list[int]) -> list[list[float]]:
    return [[round(float(lms[i].x), 5), round(float(lms[i].y), 5)] for i in indices]


def _center(poly: list[list[float]]) -> list[float]:
    arr = np.array(poly, dtype=np.float32)
    return [round(float(arr[:, 0].mean()), 5), round(float(arr[:, 1].mean()), 5)]


def _span(poly: list[list[float]]) -> tuple[float, float]:
    arr = np.array(poly, dtype=np.float32)
    return round(float(arr[:, 0].max() - arr[:, 0].min()), 5), round(
        float(arr[:, 1].max() - arr[:, 1].min()), 5
    )


def extract_for_teacher(folder: Path, extra_meta: dict[str, Any] | None = None) -> dict[str, Any]:
    import mediapipe as mp
    from mediapipe.tasks import python as mp_python
    from mediapipe.tasks.python import vision

    src = folder / "original.jpg"
    if not src.is_file():
        src = folder / "original.png"
    if not src.is_file():
        raise FileNotFoundError(f"No original portrait found in {folder}")

    # Standardize processed studio portrait as explaining.png (max 768x1024, RGB PNG)
    with Image.open(src) as pil:
        rgb = pil.convert("RGB")
        rgb.thumbnail((960, 1280), Image.Resampling.LANCZOS)
        out_png = folder / "explaining.png"
        rgb.save(out_png, format="PNG", optimize=True)
        arr = np.asarray(rgb, dtype=np.uint8)

    base_opts = mp_python.BaseOptions(model_asset_path=str(MODEL_PATH))
    opts = vision.FaceLandmarkerOptions(
        base_options=base_opts,
        output_face_blendshapes=False,
        num_faces=1,
    )
    with vision.FaceLandmarker.create_from_options(opts) as detector:
        mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=arr)
        result = detector.detect(mp_img)

    if not result.face_landmarks:
        raise RuntimeError(f"No face detected in {out_png}")
    lms = result.face_landmarks[0]

    outer_lip = _poly(lms, OUTER_LIP)
    inner_lip = _poly(lms, INNER_LIP)
    eye_left_p = _poly(lms, EYE_LEFT)
    eye_right_p = _poly(lms, EYE_RIGHT)
    brow_left_p = _poly(lms, BROW_LEFT)
    brow_right_p = _poly(lms, BROW_RIGHT)

    ew_l, eh_l = _span(eye_left_p)
    ew_r, eh_r = _span(eye_right_p)
    mw, mh = _span(outer_lip)
    chin_y = round(float(lms[CHIN_IDX].y), 5)

    meta: dict[str, Any] = {
        **(extra_meta or {}),
        "source_image": src.name,
        "processed_image": out_png.name,
        "processed_size": [int(arr.shape[1]), int(arr.shape[0])],
        "landmark_model": "MediaPipe Face Landmarker (Apache-2.0)",
        "face_center": [round(float(lms[NOSE_TIP_IDX].x), 5), round(float(lms[NOSE_TIP_IDX].y), 5)],
        "eye_left": _center(eye_left_p),
        "eye_right": _center(eye_right_p),
        "eye_width": round((ew_l + ew_r) * 0.5, 5),
        "eye_height": round((eh_l + eh_r) * 0.5, 5),
        "mouth_center": _center(outer_lip),
        "mouth_width": mw,
        "mouth_height": mh,
        "chin_y": chin_y,
        "shoulder_line_y": round(min(0.75, chin_y + 0.14), 5),
        "outer_lip_poly": outer_lip,
        "inner_lip_poly": inner_lip,
        "eye_left_poly": eye_left_p,
        "eye_right_poly": eye_right_p,
        "brow_left_poly": brow_left_p,
        "brow_right_poly": brow_right_p,
        "animation_config": {
            "engine": "photoreal_25d",
            "viseme_count": 8,
            "blink_cadence_sec": [2.1, 5.7, 9.9, 13.1, 17.3],
            "eyebrow_motion": True,
            "head_motion": True,
            "hand_gesture_sway": True,
        },
    }
    meta_path = folder / "meta.json"
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


def main() -> int:
    targets = sys.argv[1:] or [
        p.name for p in sorted(PRESENTERS_ROOT.iterdir()) if p.is_dir()
    ]
    for name in targets:
        folder = PRESENTERS_ROOT / name
        if not ((folder / "original.jpg").is_file() or (folder / "original.png").is_file()):
            continue
        meta_file = folder / "meta.json"
        existing = json.loads(meta_file.read_text(encoding="utf-8-sig")) if meta_file.is_file() else {}
        res = extract_for_teacher(folder, extra_meta=existing)
        print(f"OK {name}: eyes={res['eye_left']}/{res['eye_right']} mouth={res['mouth_center']} chin={res['chin_y']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
