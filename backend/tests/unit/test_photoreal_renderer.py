"""Unit tests for the Realistic Human 2.5D Presenter Engine & 5-Teacher Registry."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

from app.ai.avatar.avatar_registry import (
    DEFAULT_AVATAR_PRESETS,
    get_avatar_preset,
    select_teacher_for_lesson,
)
from app.ai.avatar.photoreal_renderer import (
    _blink_amount_at_time,
    find_presenter_pose,
    list_installed_presenters,
    photoreal_avatar_status,
    render_photoreal_frame,
)
from app.core.config import settings


def test_photoreal_renderer_animates_lips_blink_and_poses(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(settings, "LOCAL_STORAGE_ROOT", str(tmp_path))
    pdir = tmp_path / "avatars" / "presenters" / "female_teacher_01"
    pdir.mkdir(parents=True)

    # Create synthetic skin-toned studio portrait files for explaining & pointing
    base = np.full((600, 400, 3), (18, 26, 38), dtype=np.uint8)
    base[120:280, 120:280] = (205, 160, 132)  # face patch
    Image.fromarray(base).save(pdir / "explaining.png")

    pt_left = base.copy()
    pt_left[320:360, 40:120] = (212, 175, 55)
    Image.fromarray(pt_left).save(pdir / "pointing_left.png")

    # Legacy alias 'ananya_2d' must resolve to female_teacher_01 cleanly
    status = photoreal_avatar_status("ananya_2d")
    assert status["ready"] is True
    assert status["resolved_folder"] == "female_teacher_01"
    assert status["engine"] == "photoreal_25d"
    assert find_presenter_pose("ananya_2d", gesture="pointing", point_dir=-1) == pdir / "pointing_left.png"

    # Silent frame vs speaking vowel 'A' frame must differ (cv2.remap lip-sync active)
    f_sil = render_photoreal_frame(320, 480, t_sec=0.5, viseme="SIL", energy=0.0, avatar_id="female_teacher_01")
    f_speak = render_photoreal_frame(320, 480, t_sec=0.5, viseme="A", energy=0.9, avatar_id="female_teacher_01")
    assert f_sil is not None and f_speak is not None
    assert not np.array_equal(np.asarray(f_sil), np.asarray(f_speak))

    # Varied blink schedule peak (~2.19s) vs open eyes (1.0s) must differ
    assert _blink_amount_at_time(2.19) > 0.9
    assert _blink_amount_at_time(1.0) == 0.0
    f_open = render_photoreal_frame(320, 480, t_sec=1.0, viseme="SIL", energy=0.0, avatar_id="female_teacher_01")
    f_blink = render_photoreal_frame(320, 480, t_sec=2.19, viseme="SIL", energy=0.0, avatar_id="female_teacher_01")
    assert f_open is not None and f_blink is not None
    assert not np.array_equal(np.asarray(f_open), np.asarray(f_blink))


def test_photoreal_status_reports_missing_honestly_when_no_assets(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(settings, "LOCAL_STORAGE_ROOT", str(tmp_path))
    status = photoreal_avatar_status("male_teacher_01")
    assert status["ready"] is False
    assert status["engine"] == "missing_licensed_assets"
    assert render_photoreal_frame(320, 480, t_sec=0.0, avatar_id="male_teacher_01") is None


def test_five_teacher_registry_and_subject_selection(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(settings, "LOCAL_STORAGE_ROOT", str(tmp_path))
    assert len(DEFAULT_AVATAR_PRESETS) == 5
    assert get_avatar_preset("arjun_2d").id == "male_teacher_01"
    assert get_avatar_preset("ananya_2d").id == "female_teacher_01"

    for key in ("male_teacher_01", "female_teacher_01", "female_teacher_02"):
        d = tmp_path / "avatars" / "presenters" / key
        d.mkdir(parents=True)
        Image.fromarray(np.full((200, 150, 3), (20, 28, 40), dtype=np.uint8)).save(d / "original.jpg")

    installed = list_installed_presenters()
    assert len(installed) == 3

    assert select_teacher_for_lesson(subject="Mathematics", topic="Probability").id == "male_teacher_01"
    assert select_teacher_for_lesson(subject="History", topic="Industrial Revolution").id == "female_teacher_02"
    assert select_teacher_for_lesson(subject="Biology", topic="Photosynthesis").id == "female_teacher_01"
