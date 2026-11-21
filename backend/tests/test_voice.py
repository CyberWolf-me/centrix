"""Centrix's voice: VoiceLab behind a cache, against a fake VoiceLab (no network, no real key)."""

from __future__ import annotations

import io
import json
import wave

import httpx
import pytest
from fastapi.testclient import TestClient

from app import db, voice
from app.api import voice as voice_api
from app.config import get_settings
from app.main import create_app

KEY = "vlk_test_secret_4f9a2c"


def wav(seconds: float = 0.2) -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(24_000)
        file.writeframes(b"\x00\x00" * int(24_000 * seconds))
    return out.getvalue()


class FakeVoiceLab:
    """Answers like api.voicelab.uz; `mode` picks 200 audio, 202 then polling, or an error."""

    def __init__(self, mode: str = "ok"):
        self.mode = mode
        self.calls: list[httpx.Request] = []
        self.polls = 0
        # Speech to text: what the recording says, and the language VoiceLab detects.
        self.transcript = ""
        self.spoken = "en"
        self.stt_polls = 0

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request)
        path = request.url.path
        if request.url.host == "cdn.example":
            assert "authorization" not in request.headers  # the signed URL goes without the key
            return httpx.Response(200, content=wav(), headers={"content-type": "audio/wav"})
        assert request.headers["authorization"] == f"Bearer {KEY}"
        if path == "/v1/tts/languages":
            return httpx.Response(
                200,
                json={
                    "provider": "Lison-VoiceLab",
                    "sample_rate": 24000,
                    "data": [{"code": c, "name": c} for c in ("en", "uz", "ru", "ja")],
                    "models": [
                        {"id": "lison", "languages": ["en", "uz", "ru", "ja"]},
                        {
                            "id": "lison-v2",
                            "languages": ["en", "uz", "ru", "ja"],
                            "speech_tags": ["happy", "excited", "calm", "sad", "sigh"],
                        },
                    ],
                },
            )
        if path == "/v1/voices":
            lang = request.url.params["language"]
            return httpx.Response(200, json={"data": [{"id": f"voice_first_{lang}"}, {"id": "x"}]})
        if path == "/v1/tts" and request.method == "POST":
            body = json.loads(request.content)
            assert 8 <= len(request.headers["idempotency-key"]) <= 128
            assert body["model_id"] in ("lison", "lison-v2")
            assert body["voice_id"].startswith("voice_")
            if self.mode == "error":
                return httpx.Response(
                    402, json={"message": "no credits", "error": {"code": "insufficient_credits"}}
                )
            if self.mode == "accepted":
                return httpx.Response(
                    202, json={"id": "gen_1", "status_url": "/v1/tts/generations/gen_1"}
                )
            return httpx.Response(200, content=wav(), headers={"content-type": "audio/wav"})
        if path == "/v1/tts/generations/gen_1":
            self.polls += 1
            if self.polls < 3:
                return httpx.Response(200, json={"id": "gen_1", "status": "processing"})
            return httpx.Response(
                200,
                json={
                    "id": "gen_1",
                    "status": "completed",
                    "audio_url": "https://cdn.example/gen_1.wav?sig=1",
                },
            )
        if path == "/v1/stt" and request.method == "POST":
            key = request.headers["idempotency-key"]
            assert len(key) == 36 and key.count("-") == 4  # a UUID
            assert b'name="audio"' in request.content
            if self.mode == "error":
                return httpx.Response(402, json={"error": {"code": "insufficient_credits"}})
            return httpx.Response(202, json={"id": "stt_1", "status": "queued"})
        if path == "/v1/stt/transcriptions/stt_1":
            self.stt_polls += 1
            if self.stt_polls < 2:
                return httpx.Response(200, json={"id": "stt_1", "status": "processing"})
            return httpx.Response(
                200,
                json={
                    "id": "stt_1",
                    "status": "completed",
                    "transcript": self.transcript,
                    "language": self.spoken,
                },
            )
        return httpx.Response(404, json={"error": {"code": "not_found"}})

    def tts_calls(self) -> int:
        return sum(1 for r in self.calls if r.url.path == "/v1/tts")


@pytest.fixture
def lab(monkeypatch, tmp_path):
    fake = FakeVoiceLab()
    monkeypatch.setenv("VOICELAB_API_KEY", KEY)
    monkeypatch.setenv("VOICELAB_FAKE", "false")
    monkeypatch.setenv("VOICELAB_MODEL", "lison-v2")
    monkeypatch.setenv("VOICELAB_SPEED", "1")
    monkeypatch.setenv("APP_VOICE_CACHE_DIR", str(tmp_path / "voice"))
    for lang in ("UZ", "RU", "EN"):
        monkeypatch.setenv(f"VOICELAB_VOICE_{lang}", "")
    monkeypatch.setattr(voice, "transport", httpx.MockTransport(fake))
    monkeypatch.setattr(voice, "sleep", lambda seconds: None)
    monkeypatch.setattr(voice_api, "_recent", type(voice_api._recent)())
    get_settings.cache_clear()
    voice.reset()
    yield fake
    get_settings.cache_clear()
    voice.reset()


@pytest.fixture
def client(lab):
    db.init_engine("sqlite://")
    with TestClient(create_app()) as c:
        yield c


def test_meta_lists_our_languages(client, lab):
    meta = client.get("/api/meta/voice")
    assert meta.status_code == 200
    assert meta.json() == {"available": True, "languages": ["uz", "ru", "en"]}
    assert KEY not in meta.text


def test_a_line_is_generated_once_then_served_from_the_cache(client, lab):
    first = client.post(
        "/api/voice", json={"text": "Salom!  Avval   xaritaga qarayman.", "lang": "uz"}
    )
    assert first.status_code == 200
    assert first.headers["content-type"] == "audio/wav"
    assert first.content.startswith(b"RIFF")
    assert "max-age" in first.headers["cache-control"]
    # The same line with other spacing is the same line.
    again = client.post(
        "/api/voice", json={"text": "Salom! Avval xaritaga qarayman.", "lang": "uz"}
    )
    assert again.status_code == 200 and again.content == first.content
    assert lab.tts_calls() == 1
    body = json.loads(next(r for r in lab.calls if r.url.path == "/v1/tts").content)
    assert body["text"] == "Salom! Avval xaritaga qarayman." and body["language"] == "uz"
    assert body["voice_id"] == voice.DEFAULT_VOICES["uz"]
    assert KEY not in first.text and KEY not in str(dict(first.headers))


def test_without_a_chosen_voice_the_first_listed_one_speaks(client, lab, monkeypatch):
    monkeypatch.setattr(voice, "DEFAULT_VOICES", {})
    assert client.post("/api/voice", json={"text": "Hello", "lang": "en"}).status_code == 200
    body = json.loads(next(r for r in lab.calls if r.url.path == "/v1/tts").content)
    assert body["voice_id"] == "voice_first_en"


def test_a_202_is_polled_until_the_audio_is_ready(client, lab):
    lab.mode = "accepted"
    response = client.post("/api/voice", json={"text": "Читаю stat.uz.", "lang": "ru"})
    assert response.status_code == 200 and response.content.startswith(b"RIFF")
    assert lab.polls == 3
    assert any(r.url.host == "cdn.example" for r in lab.calls)


def test_an_upstream_error_is_a_503_without_the_key(client, lab):
    lab.mode = "error"
    response = client.post("/api/voice", json={"text": "Writing the plan.", "lang": "en"})
    assert response.status_code == 503
    assert KEY not in response.text
    with pytest.raises(voice.VoiceUnavailable) as info:
        voice.speak("Writing the plan.", "en")
    assert KEY not in str(info.value)


def test_a_dead_network_is_a_503(client, lab, monkeypatch):
    def dead(request):
        raise httpx.ConnectError("down")

    monkeypatch.setattr(voice, "transport", httpx.MockTransport(dead))
    voice.reset()
    assert client.post("/api/voice", json={"text": "Hello", "lang": "en"}).status_code == 503
    assert client.get("/api/meta/voice").json() == {"available": False, "languages": []}


def test_text_must_be_there_and_short(client, lab):
    assert client.post("/api/voice", json={"text": "   ", "lang": "en"}).status_code == 400
    assert client.post("/api/voice", json={"text": "a" * 401, "lang": "en"}).status_code == 400
    assert client.post("/api/voice", json={"text": "a" * 400, "lang": "en"}).status_code == 200
    assert client.post("/api/voice", json={"text": "Hola", "lang": "es"}).status_code == 422
    assert lab.tts_calls() == 1


def test_no_key_means_no_voice(client, lab, monkeypatch):
    monkeypatch.setenv("VOICELAB_API_KEY", "")
    get_settings.cache_clear()
    voice.reset()
    assert client.get("/api/meta/voice").json() == {"available": False, "languages": []}
    assert client.post("/api/voice", json={"text": "Hello", "lang": "en"}).status_code == 503
    assert not voice.available()
    assert lab.calls == []


def test_the_development_tone_needs_no_key(client, lab, monkeypatch):
    monkeypatch.setenv("VOICELAB_API_KEY", "")
    monkeypatch.setenv("VOICELAB_FAKE", "1")
    get_settings.cache_clear()
    assert client.get("/api/meta/voice").json()["available"] is True
    response = client.post("/api/voice", json={"text": "Hello there", "lang": "en"})
    assert response.status_code == 200 and response.content.startswith(b"RIFF")
    assert lab.calls == []


def test_the_rate_guard(client, lab, monkeypatch):
    monkeypatch.setattr(voice_api, "RATE_LIMIT", 2)
    for _ in range(2):
        assert client.post("/api/voice", json={"text": "Hi", "lang": "en"}).status_code == 200
    assert client.post("/api/voice", json={"text": "Hi", "lang": "en"}).status_code == 429


def sent(lab) -> list[dict]:
    return [json.loads(r.content) for r in lab.calls if r.url.path == "/v1/tts"]


def test_the_mood_sets_the_tone_but_not_the_words(client, lab):
    happy = client.post("/api/voice", json={"text": "Got it! Rent.", "lang": "en", "mood": "happy"})
    assert happy.status_code == 200
    (body,) = sent(lab)
    assert body["text"] == "[happy] Got it! Rent." and body["speed"] == 1.05
    assert body["model_id"] == "lison-v2"
    # The same words in another mood are another recording; a tag the model lacks is left out.
    client.post("/api/voice", json={"text": "Got it! Rent.", "lang": "en", "mood": "think"})
    client.post("/api/voice", json={"text": "Got it! Rent.", "lang": "en", "mood": "sleep"})
    client.post("/api/voice", json={"text": "Got it! Rent.", "lang": "en", "mood": "happy"})
    texts = [(b["text"], b["speed"]) for b in sent(lab)]
    assert texts[1:] == [("[calm] Got it! Rent.", 0.95), ("[sad] [sigh] Got it! Rent.", 0.9)]
    assert (
        client.post("/api/voice", json={"text": "Hi", "lang": "en", "mood": "angry"}).status_code
        == 422
    )


def test_a_model_without_speech_tags_gets_only_the_speed(client, lab, monkeypatch):
    monkeypatch.setenv("VOICELAB_MODEL", "lison")
    get_settings.cache_clear()
    voice.reset()
    assert (
        client.post(
            "/api/voice", json={"text": "Done!", "lang": "en", "mood": "celebrate"}
        ).status_code
        == 200
    )
    (body,) = sent(lab)
    assert body == body | {"text": "Done!", "speed": 1.1, "model_id": "lison"}
