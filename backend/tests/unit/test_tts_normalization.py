"""Unit tests for Hindi/Hinglish/English TTS normalization and language voice routing."""
from __future__ import annotations

import pytest

from app.ai.tts.audio_cache import compute_tts_cache_key
from app.ai.tts.mithi_tts_provider import normalize_lang_for_mithi
from app.ai.tts.text_normalizer import (
    TTS_NORMALIZATION_VERSION,
    expand_math_and_units,
    normalize_text_for_tts,
    transliterate_hinglish_for_tts,
)
from app.ai.tts.voice_registry import (
    get_default_voice_for_language,
    get_language_voice_config,
    get_voice,
    list_voices,
)


def test_hinglish_transliterates_hindi_and_preserves_english_terms():
    raw = "Ab hum samajhte hain ki photosynthesis ka process kaise kaam karta hai."
    out = normalize_text_for_tts(raw, "hinglish")
    # Hindi grammar/content words become Devanagari
    for word in ("अब", "हम", "समझते", "हैं", "का", "कैसे", "काम", "करता", "है"):
        assert word in out, f"Expected {word!r} in {out!r}"
    # English scientific/academic terms stay untouched in Latin script
    assert "photosynthesis" in out
    assert "process" in out


@pytest.mark.parametrize(
    "term",
    [
        "Photosynthesis",
        "Probability",
        "Respiration",
        "Mathematics",
        "Acceleration",
        "Electricity",
        "Evaporation",
        "Fraction",
        "Multiplication",
        "Chemical reaction",
    ],
)
def test_all_ten_educational_terms_preserved_in_hinglish(term: str):
    sentence = f"Aaj hum {term} ke baare mein samjhenge."
    out = normalize_text_for_tts(sentence, "hinglish")
    assert term in out
    assert "आज" in out
    assert "हम" in out
    assert "समझेंगे" in out


def test_roman_hindi_detected_even_when_lang_is_hi():
    raw = "Ab hum samajhte hain ki paudhe apna bhojan kaise banate hain."
    out = normalize_text_for_tts(raw, "hi")
    assert "अब" in out
    assert "पौधे" in out
    assert "भोजन" in out


def test_pure_english_keeps_english_and_expands_units():
    raw = "Force F = m × a. If m = 5 kg and a = 2 m/s², then F = 10 N at 25°C (e.g., 50% efficiency)."
    out = normalize_text_for_tts(raw, "en")
    assert "equals" in out
    assert "times" in out
    assert "5 kilograms" in out
    assert "2 meters per second squared" in out
    assert "10 newtons" in out
    assert "25 degrees Celsius" in out
    assert "for example" in out
    assert "50 percent" in out
    # Standalone algebraic variables F, m, a must NOT expand to units
    assert "meters" in out and "F equals m times a" in out


def test_hindi_math_and_units_expansion():
    raw = "न्यूटन का दूसरा नियम है F = m × a। यदि m = 5 kg और a = 2 m/s² हो, तो F = 10 N होगा।"
    out = expand_math_and_units(raw, "hi")
    assert "बराबर" in out
    assert "गुणा" in out
    assert "5 किलोग्राम" in out
    assert "2 मीटर प्रति सेकंड वर्ग" in out
    assert "10 न्यूटन" in out
    assert "F बराबर m गुणा a" in out


def test_chemical_formulas_and_fractions_and_dates():
    hi_chem = normalize_text_for_tts("पौधे CO₂ और H₂O से O₂ बनाते हैं और ½ हिस्सा बचाते हैं।", "hi")
    assert "C O two" in hi_chem
    assert "H two O" in hi_chem
    assert "O two" in hi_chem
    assert "आधा" in hi_chem

    en_date = normalize_text_for_tts("Exam is on 12/05/2025 with 3/4 marks.", "en")
    assert "12/05/2025" in en_date
    assert "three fourths" in en_date


def test_ambiguous_short_words_respect_context():
    en_phrase = "Force is equal to mass times acceleration."
    out_en = transliterate_hinglish_for_tts(en_phrase)
    assert " is " in out_en
    assert " to " in out_en

    hi_phrase = "Agar m = 5 kg ho to F kitna hoga?"
    out_hi = transliterate_hinglish_for_tts(hi_phrase)
    assert "तो" in out_hi
    assert "अगर" in out_hi
    assert "कितना" in out_hi


def test_language_specific_voice_defaults_and_ordering():
    assert get_default_voice_for_language("hi") == "ahana"
    assert get_default_voice_for_language("hinglish") == "charvi"
    assert get_default_voice_for_language("en") == "charvi"
    assert get_default_voice_for_language("mr") == "vaidehi"

    assert get_voice(None, language="hi").voice_id == "ahana"
    assert get_voice("invalid_voice", language="hi").voice_id == "ahana"
    assert get_voice("satvik", language="hi").voice_id == "satvik"

    hi_voices = list_voices("hi")
    assert len(hi_voices) == 10
    assert hi_voices[0]["voice_id"] == "ahana"
    assert hi_voices[0]["is_default_for_language"] is True

    cfg = get_language_voice_config("hinglish")
    assert cfg["default_voice_id"] == "charvi"
    assert len(cfg["recommended_female"]) == 3
    assert len(cfg["recommended_male"]) == 3


def test_normalize_lang_for_mithi_maps_hinglish_to_hi():
    assert normalize_lang_for_mithi("hinglish") == "hi"
    assert normalize_lang_for_mithi("hi") == "hi"
    assert normalize_lang_for_mithi("en") == "en"


def test_cache_key_respects_norm_version():
    k_old = compute_tts_cache_key("hello", "hi", "charvi", "mithi-v1-edge")
    k_new = compute_tts_cache_key(
        "hello", "hi", "charvi", "mithi-v1-edge", norm_version=TTS_NORMALIZATION_VERSION
    )
    assert k_old != k_new
