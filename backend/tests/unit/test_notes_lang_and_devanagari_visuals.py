"""Unit tests for Notes language enforcement (HI/MR/EN/Hinglish) & Devanagari visual rendering."""
from __future__ import annotations

from uuid import uuid4

from app.ai.teaching.lesson_generator import is_lesson_in_expected_language
from app.ai.teaching.lesson_planner import (
    LessonConcept,
    StructuredLesson,
    build_lesson_prompts,
)
from app.ai.teaching.teaching_context import LANGUAGE_NAMES, TeachingContext
from app.ai.visuals.visual_generator import _split_script_runs, render_visual_panel


def _sample_lesson(title: str, intro: str, summary: str) -> StructuredLesson:
    return StructuredLesson(
        lesson_title=title,
        learning_objectives=[intro[:80]],
        introduction=intro,
        simple_explanation=intro,
        main_concepts=[LessonConcept(title=title, explanation=intro)],
        summary=[summary],
        suggested_next_topic=summary[:40],
    )


def test_language_names_include_marathi_without_english_fallback():
    for code in ("en", "hi", "mr", "hinglish"):
        assert code in LANGUAGE_NAMES
    assert "Marathi" in LANGUAGE_NAMES["mr"]
    assert "Devanagari" in LANGUAGE_NAMES["mr"]
    assert "Hindi" in LANGUAGE_NAMES["hi"]
    assert "Devanagari" in LANGUAGE_NAMES["hi"]
    assert "dual script" in LANGUAGE_NAMES["hinglish"].lower()


def test_build_lesson_prompts_embed_strict_language_in_system_and_user():
    ctx = TeachingContext(user_id=uuid4(), education_level="class_8", board="STATE_BOARD", board_region="MH", language="mr")
    sys_p, user_p = build_lesson_prompts("Photosynthesis", "basic_overview", ctx)
    assert "Marathi" in sys_p
    assert "Never fall back to English" in sys_p
    assert "REQUIRED OUTPUT LANGUAGE:" in user_p
    assert "Marathi" in user_p


def test_lesson_language_validation_rejects_english_fallback_for_hi_mr_hinglish():
    english_notes = _sample_lesson(
        "Photosynthesis",
        "Photosynthesis is the process by which green plants make their own food using sunlight, water, and carbon dioxide.",
        "Plants convert solar energy into chemical energy.",
    )
    hindi_notes = _sample_lesson(
        "प्रकाश संश्लेषण क्या है?",
        "प्रकाश संश्लेषण वह प्रक्रिया है जिसके द्वारा हरे पौधे सूर्यप्रकाश, पानी और कार्बन डाइऑक्साइड से अपना भोजन बनाते हैं।",
        "पौधे सौर ऊर्जा को रासायनिक ऊर्जा में बदलते हैं।",
    )
    marathi_notes = _sample_lesson(
        "प्रकाशसंश्लेषण म्हणजे काय?",
        "प्रकाशसंश्लेषण म्हणजे हिरव्या वनस्पती सूर्यप्रकाश, पाणी आणि कार्बन डायऑक्साइडच्या मदतीने अन्न तयार करण्याची प्रक्रिया आहे.",
        "वनस्पती सौर ऊर्जेचे रूपांतर रासायनिक ऊर्जेत करतात.",
    )
    hinglish_notes = _sample_lesson(
        "Photosynthesis का process",
        "अब हम समझते हैं कि photosynthesis कैसे काम करता है और पौधे sunlight से भोजन कैसे बनाते हैं।",
        "Plants energy को food में बदलते हैं।",
    )

    assert is_lesson_in_expected_language(english_notes, "en") is True
    assert is_lesson_in_expected_language(english_notes, "hi") is False
    assert is_lesson_in_expected_language(english_notes, "mr") is False
    assert is_lesson_in_expected_language(english_notes, "hinglish") is False

    assert is_lesson_in_expected_language(hindi_notes, "hi") is True
    assert is_lesson_in_expected_language(marathi_notes, "mr") is True
    assert is_lesson_in_expected_language(hinglish_notes, "hinglish") is True


def test_visual_script_run_splitting_and_multilingual_panel_render():
    runs = _split_script_runs("प्रकाश संश्लेषण (Photosynthesis) = CO₂ + H₂O")
    assert any(is_deva and "प्रकाश संश्लेषण" in s for s, is_deva in runs)
    assert any(not is_deva and "Photosynthesis" in s for s, is_deva in runs)

    for lang, title in (
        ("hi", "प्रकाश संश्लेषण क्या है?"),
        ("mr", "प्रकाशसंश्लेषण म्हणजे काय?"),
        ("en", "What is Photosynthesis?"),
    ):
        for vtype in ("title_slide", "photosynthesis_diagram", "summary_board"):
            img = render_visual_panel(
                840,
                600,
                vtype,
                title,
                {
                    "subtitle": title,
                    "items": [f"{title} — CO₂ + H₂O"],
                    "next_topic": title,
                },
                subject_tag="Photosynthesis",
                anim_progress=1.0,
                language=lang,
            )
            assert img.size == (840, 600)
