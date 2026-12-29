"""Unit tests for dynamic language-based voice filtering and strict backend validation."""
from __future__ import annotations

import pytest
from fastapi import HTTPException

from app.ai.tts import voice_registry as vr
from app.ai.tts.voice_registry import (
    DEFAULT_VOICE_BY_LANGUAGE,
    VoiceProfile,
    get_default_voice_for_language,
    get_language_voice_config,
    get_voice,
    is_voice_compatible,
    list_voices,
    validate_voice_for_language,
)


def test_defaults_and_strict_compatibility_for_core_languages():
    assert DEFAULT_VOICE_BY_LANGUAGE["hi"] == "ahana"
    assert DEFAULT_VOICE_BY_LANGUAGE["hinglish"] == "charvi"
    assert DEFAULT_VOICE_BY_LANGUAGE["en"] == "charvi"
    assert DEFAULT_VOICE_BY_LANGUAGE["mr"] == "vaidehi"

    for lang, expected_default in (
        ("hi", "ahana"),
        ("hinglish", "charvi"),
        ("en", "charvi"),
        ("mr", "vaidehi"),
    ):
        voices = list_voices(lang)
        assert len(voices) == 10
        assert all(lang in v["recommended_languages"] for v in voices)
        assert voices[0]["voice_id"] == expected_default
        assert voices[0]["is_default_for_language"] is True
        assert get_default_voice_for_language(lang) == expected_default
        # Male voices preserved under every verified language
        assert any(v["gender_hint"] == "male" for v in voices)


def test_unsupported_language_returns_empty_not_other_language_voices():
    assert list_voices("fr") == []
    cfg = get_language_voice_config("fr")
    assert cfg["default_voice_id"] is None
    assert cfg["recommended_order"] == []


def test_validate_voice_for_language_rejects_unknown_and_incompatible(monkeypatch):
    # Blank/None resolves cleanly to language default
    assert validate_voice_for_language(None, "hi").voice_id == "ahana"
    assert validate_voice_for_language("", "mr").voice_id == "vaidehi"
    assert validate_voice_for_language(None, "en").voice_id == "charvi"

    # Unknown voice always rejected
    with pytest.raises(ValueError, match="not a valid"):
        validate_voice_for_language("nonexistent_voice", "hi")

    # Simulate a voice restricted to English only to verify strict incompatibility handling
    en_only = VoiceProfile(
        voice_id="en_only_test",
        display_name="English Only Test",
        tone="Clear",
        style_hint="Test",
        recommended_languages=("en",),
        gender_hint="female",
    )
    monkeypatch.setitem(vr._VOICE_MAP, "en_only_test", en_only)
    monkeypatch.setattr(vr, "VOICE_CATALOG", (*vr.VOICE_CATALOG, en_only))

    assert is_voice_compatible("en_only_test", "en") is True
    assert is_voice_compatible("en_only_test", "hi") is False
    assert is_voice_compatible("en_only_test", "mr") is False

    # Never appears in Marathi or Hindi lists
    assert all(v["voice_id"] != "en_only_test" for v in list_voices("mr"))
    assert all(v["voice_id"] != "en_only_test" for v in list_voices("hi"))
    assert any(v["voice_id"] == "en_only_test" for v in list_voices("en"))

    # Strict validation rejects incompatible explicit voice
    with pytest.raises(ValueError, match="not compatible"):
        validate_voice_for_language("en_only_test", "mr")

    # Safe fallback helper replaces incompatible voice with target language default
    assert get_voice("en_only_test", language="mr").voice_id == "vaidehi"
    assert get_voice("en_only_test", language="hi").voice_id == "ahana"


@pytest.mark.asyncio
async def test_media_route_rejects_incompatible_voice_with_400():
    from app.api.v1.media import preview_tts_voice
    from app.schemas.media import TTSPreviewRequest

    class _DummyUser:
        id = "00000000-0000-0000-0000-000000000001"

    req = TTSPreviewRequest(text="Hello", language="mr", voice_id="invalid_voice_xyz")
    with pytest.raises(HTTPException) as exc_info:
        await preview_tts_voice(payload=req, current_user=_DummyUser(), session=None)  # type: ignore[arg-type]
    assert exc_info.value.status_code == 400
    assert "not a valid" in str(exc_info.value.detail).lower()
