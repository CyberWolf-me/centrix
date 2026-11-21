"""Centrix's voice: VoiceLab text to speech (docs.voicelab.uz), cached on disk.

`speak(text, lang, mood)` returns a WAV file (mono, 24 kHz, 16-bit) of Centrix saying `text`
in the tone of its mood. A line is generated once: the file is kept under `voice_cache_dir`,
named by a hash of the language, voice, model, speed and the exact text sent (with its tag),
and every later request for the same line is that file.

Tone: Lison v2 ("Expressive") reads speech tags in square brackets at the start of the text,
`[happy] Got it!` (the catalog lists them under `models[].speech_tags`; the docs do not show
the syntax, it was found by experiment: `[long pause]` adds ~2 s of silence, `[laugh]` a laugh,
and no tag appears in a speech-to-text transcript of the audio). Each mood sets a tag and a
speed; the tag goes only to VoiceLab, never into the text on screen. A model without speech
tags gets the speed only.

VoiceLab's `POST /v1/tts` answers 200 with the audio, or 202 with a generation to poll
(`GET /v1/tts/generations/{id}` until `completed`, then download its signed `audio_url`
without the key). The `Idempotency-Key` is the cache key, so a retry of the same line never
pays twice. Anything that goes wrong raises `VoiceUnavailable`; the screen then stays silent.

The key is sent only in the Authorization header to VoiceLab. It is never logged, never put
in an error, and never reaches the browser.

`VOICELAB_FAKE=1` (development only) answers every line with a short generated tone, so the
voice can be seen on screen without a key.
"""

from __future__ import annotations

import hashlib
import io
import logging
import math
import os
import threading
import time
import uuid
import wave
from pathlib import Path
from urllib.parse import urlparse

import httpx

from app.config import get_settings

log = logging.getLogger(__name__)

# Our language codes and VoiceLab's. They are the same (ISO 639-1) in VoiceLab's catalog
# (GET /v1/tts/languages); the map is here so a different spelling is one line to change.
LANG_CODES = {"uz": "uz", "ru": "ru", "en": "en"}
# The voice Centrix uses per language when VOICELAB_VOICE_<LANG> is not set (chosen by ear
# from the account's catalog). An id that is gone falls back to the first listed voice.
DEFAULT_VOICES: dict[str, str] = {
    "uz": "voice_fa56cecf-9b0b-45ba-9ec3-494efb5b301f",  # Javohir, bright presenter
    "ru": "voice_e8c31d6c-06c9-40d5-9a9c-5ce6962b2be0",  # Maksim, reflective narrator
    "en": "voice_ba626fc6-18c5-408f-8376-d49b95047bd7",  # Theo, upbeat explainer
}
# Centrix's moods (web/src/components/brand/centrix.tsx) as a voice: the speech tags said at the
# start of the line (Lison v2), and the speed. "idle" is the greeting at the start of a run;
# "listen" reads a chat answer.
MOOD_STYLE: dict[str, tuple[tuple[str, ...], float]] = {
    "idle": (("excited",), 1.05),
    "listen": ((), 1.0),
    "search": ((), 1.0),
    "read": (("calm",), 0.95),
    "think": (("calm", "short pause"), 0.95),
    "count": ((), 1.0),
    "write": (("calm",), 1.0),
    "happy": (("happy",), 1.05),
    "celebrate": (("excited",), 1.1),
    "sleep": (("sad", "sigh"), 0.9),
}
MOODS = tuple(MOOD_STYLE)
POLL_SECONDS = 30.0  # the longest a 202 generation is waited for
CATALOG_TTL = 3600.0  # how long the languages and voices lists are kept
RETRY_AFTER_FAILURE = 60.0  # a failed catalog request is not repeated sooner than this
MAX_TEXT = 5000  # VoiceLab's limit per request

# Tests replace these: an httpx.MockTransport, and a sleep that does not wait.
transport: httpx.BaseTransport | None = None
sleep = time.sleep

_catalog: dict[str, tuple[float, object]] = {}
_catalog_lock = threading.Lock()
_line_locks: dict[str, threading.Lock] = {}
_line_locks_lock = threading.Lock()


class VoiceUnavailable(Exception):
    """The line could not be spoken (no key, VoiceLab refused or did not answer)."""


def reset() -> None:
    """Forget the cached catalog (tests, or after the settings change)."""
    with _catalog_lock:
        _catalog.clear()


def available() -> bool:
    """Whether a voice is configured at all (a key, or the development tone), and not
    switched off (APP_VOICE_OFF: no speech and no dictation, so no VoiceLab credit is spent)."""
    settings = get_settings()
    if settings.voice_off:
        return False
    return bool(settings.voicelab_fake or settings.voicelab_api_key)


# Uzbek Latin's o', g' and the tutuq belgisi, however the screen typed them, as one apostrophe.
_APOSTROPHES = str.maketrans(dict.fromkeys("\u2018\u2019\u02bb\u02bc", "'"))


def normal_text(text: str, lang: str = "") -> str:
    """One line as it is spoken and cached: whitespace (no-break spaces too) made single."""
    text = " ".join(str(text).split())
    return text.translate(_APOSTROPHES) if lang == "uz" else text


# ---------------------------------------------------------------- VoiceLab


def _client(auth: bool = True) -> httpx.Client:
    settings = get_settings()
    headers = {"Accept": "application/json, audio/wav"}
    if auth:
        if not settings.voicelab_api_key:
            raise VoiceUnavailable("no VoiceLab key")
        headers["Authorization"] = f"Bearer {settings.voicelab_api_key}"
    return httpx.Client(
        base_url=settings.voicelab_base_url.rstrip("/"),
        headers=headers,
        timeout=settings.voicelab_timeout_seconds,
        transport=transport,
        follow_redirects=False,
    )


def _error(response: httpx.Response) -> str:
    """A short reason from a VoiceLab error body ({message, error: {code}}), never a header."""
    try:
        body = response.json()
    except ValueError:
        return f"HTTP {response.status_code}"
    code = body.get("error", {}).get("code") if isinstance(body.get("error"), dict) else None
    return f"HTTP {response.status_code} {code or ''}".strip()


def _get_json(path: str, params: dict | None = None) -> object:
    try:
        with _client() as http:
            response = http.get(path, params=params)
    except httpx.HTTPError as exc:
        raise VoiceUnavailable(f"VoiceLab did not answer ({type(exc).__name__})") from None
    if response.status_code != 200:
        raise VoiceUnavailable(f"VoiceLab refused {path}: {_error(response)}")
    try:
        return response.json()
    except ValueError:
        raise VoiceUnavailable(f"VoiceLab sent no JSON for {path}") from None


def _cached(name: str, fetch):
    now = time.monotonic()
    with _catalog_lock:
        hit = _catalog.get(name)
    if hit and hit[0] > now:
        if isinstance(hit[1], VoiceUnavailable):
            raise hit[1]
        return hit[1]
    try:
        value = fetch()
    except VoiceUnavailable as exc:
        with _catalog_lock:
            _catalog[name] = (now + RETRY_AFTER_FAILURE, exc)
        raise
    with _catalog_lock:
        _catalog[name] = (now + CATALOG_TTL, value)
    return value


def _items(body: object, *names: str) -> list:
    """The list in a response, whether it is the body itself or under `data` (or `voices`)."""
    if isinstance(body, list):
        return body
    if isinstance(body, dict):
        for name in ("data", *names):
            if isinstance(body.get(name), list):
                return body[name]
    return []


def languages() -> list[str]:
    """Our language codes VoiceLab can speak with the configured model, in our order."""
    settings = get_settings()
    if settings.voicelab_fake:
        return list(LANG_CODES)
    if not settings.voicelab_api_key:
        return []

    def fetch() -> list[str]:
        body = _get_json("/v1/tts/languages")
        codes = {str(item.get("code")) for item in _items(body) if isinstance(item, dict)}
        model = _model_entry(body)
        if model and model.get("languages"):
            spoken = {str(code) for code in model["languages"]}
            codes = codes & spoken if codes else spoken
        return [ours for ours, theirs in LANG_CODES.items() if theirs in codes]

    try:
        return _cached("languages", fetch)
    except VoiceUnavailable as exc:
        log.warning("voice: no language list: %s", exc)
        return []


def _model_entry(body: object) -> dict | None:
    """The configured model in a /v1/tts/languages answer."""
    model = get_settings().voicelab_model
    aliases = {model, "lison", "lison-v1"} if model in ("lison", "lison-v1") else {model}
    models = body.get("models", []) if isinstance(body, dict) else []
    for item in models if isinstance(models, list) else []:
        if isinstance(item, dict) and item.get("id") in aliases:
            return item
    return None


def speech_tags() -> set[str]:
    """The speech tags the configured model reads ([happy] ...); empty for a model without."""
    settings = get_settings()
    if settings.voicelab_fake:
        return {tag for tags, _ in MOOD_STYLE.values() for tag in tags}

    def fetch() -> set[str]:
        model = _model_entry(_get_json("/v1/tts/languages")) or {}
        tags = model.get("speech_tags") or []
        return {str(tag) for tag in tags} if isinstance(tags, list) else set()

    try:
        return _cached("speech_tags", fetch)
    except VoiceUnavailable:
        return set()


def styled(text: str, mood: str) -> tuple[str, float]:
    """The text VoiceLab gets for a line in a mood (tags first), and the speed."""
    tags, speed = MOOD_STYLE.get(mood, ((), 1.0))
    known = speech_tags() if tags else set()
    lead = " ".join(f"[{tag}]" for tag in tags if tag in known)
    speed = round(speed * get_settings().voicelab_speed, 2)
    return (f"{lead} {text}" if lead else text), min(2.0, max(0.5, speed))


def voices(lang: str) -> list[dict]:
    """VoiceLab's voices for one of our languages and the configured model: [{id, name, ...}]."""
    if lang not in LANG_CODES:
        return []
    settings = get_settings()

    def fetch() -> list[dict]:
        params = {"language": LANG_CODES[lang], "model_id": settings.voicelab_model}
        body = _get_json("/v1/voices", params)
        return [v for v in _items(body, "voices") if isinstance(v, dict) and v.get("id")]

    return _cached(f"voices:{lang}", fetch)


def voice_for(lang: str) -> str:
    """The voice id Centrix speaks `lang` with."""
    settings = get_settings()
    chosen = getattr(settings, f"voicelab_voice_{lang}", None) or DEFAULT_VOICES.get(lang)
    if chosen:
        return chosen
    listed = voices(lang)
    if not listed:
        raise VoiceUnavailable(f"VoiceLab lists no voice for {lang}")
    return str(listed[0]["id"])


def _poll(http: httpx.Client, accepted: httpx.Response) -> bytes:
    """Wait for a 202 generation, then download its audio (without the key)."""
    try:
        body = accepted.json()
    except ValueError:
        raise VoiceUnavailable("VoiceLab accepted the line but sent no status") from None
    status_url = body.get("status_url") or (
        f"/v1/tts/generations/{body['id']}" if body.get("id") else None
    )
    if not status_url:
        raise VoiceUnavailable("VoiceLab accepted the line but sent no status")
    base = urlparse(get_settings().voicelab_base_url)
    target = urlparse(status_url)
    if target.netloc and target.netloc != base.netloc:
        raise VoiceUnavailable("VoiceLab's status address is on another host")
    deadline = time.monotonic() + POLL_SECONDS
    wait = 0.5
    while True:
        sleep(wait)
        wait = min(wait * 1.6, 3.0)
        response = http.get(status_url)
        if response.status_code != 200:
            raise VoiceUnavailable(f"VoiceLab generation: {_error(response)}")
        job = response.json()
        status = job.get("status")
        if status == "completed" and job.get("audio_url"):
            # The signed audio address is fetched without the key, as the docs ask.
            with _client(auth=False) as plain:
                audio = plain.get(job["audio_url"])
            if audio.status_code != 200:
                raise VoiceUnavailable(f"VoiceLab audio: HTTP {audio.status_code}")
            return audio.content
        if status == "failed":
            code = job.get("error", {}).get("code") if isinstance(job.get("error"), dict) else ""
            raise VoiceUnavailable(f"VoiceLab generation failed {code or ''}".strip())
        if time.monotonic() > deadline:
            raise VoiceUnavailable("VoiceLab took too long")


def _generate(text: str, lang: str, voice: str, key: str, speed: float = 1.0) -> bytes:
    settings = get_settings()
    payload = {
        "text": text,
        "language": LANG_CODES[lang],
        "voice_id": voice,
        "model_id": settings.voicelab_model,
        "speed": speed,
    }
    try:
        with _client() as http:
            response = http.post("/v1/tts", json=payload, headers={"Idempotency-Key": key})
            if response.status_code == 202:
                audio = _poll(http, response)
            elif response.status_code == 200:
                audio = response.content
            else:
                raise VoiceUnavailable(f"VoiceLab refused the line: {_error(response)}")
    except httpx.HTTPError as exc:
        raise VoiceUnavailable(f"VoiceLab did not answer ({type(exc).__name__})") from None
    if not audio.startswith(b"RIFF"):
        raise VoiceUnavailable("VoiceLab sent something that is not a WAV file")
    return audio


# ---------------------------------------------------------------- the development tone


def fake_wav(text: str) -> bytes:
    """A short tone shaped like syllables, about as long as the line would take to say."""
    rate = 24_000
    seconds = min(4.0, 0.6 + 0.045 * len(text))
    frames = bytearray()
    for i in range(int(rate * seconds)):
        t = i / rate
        envelope = max(0.0, math.sin(2 * math.pi * 3.2 * t)) * (0.55 + 0.45 * math.sin(7 * t))
        value = 0.28 * envelope * math.sin(2 * math.pi * 220 * t)
        frames += int(value * 32767).to_bytes(2, "little", signed=True)
    out = io.BytesIO()
    with wave.open(out, "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(rate)
        file.writeframes(bytes(frames))
    return out.getvalue()


# ---------------------------------------------------------------- speaking


def cache_key(text: str, lang: str, voice: str, model: str, speed: float = 1.0) -> str:
    """`text` is what VoiceLab is sent, tags included."""
    return hashlib.sha256(f"{lang}|{voice}|{model}|{speed:g}|{text}".encode()).hexdigest()


def _lock(key: str) -> threading.Lock:
    with _line_locks_lock:
        return _line_locks.setdefault(key, threading.Lock())


def _save(path: Path, audio: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    temp.write_bytes(audio)
    try:
        os.replace(temp, path)
    except PermissionError:
        # Windows: another process made the same line and is reading it. Same text, same
        # voice, same audio: keep theirs.
        temp.unlink(missing_ok=True)
        if not path.exists():
            raise


def speak(text: str, lang: str, mood: str = "listen") -> Path:
    """The WAV file of Centrix saying `text` in `lang` in the tone of `mood`, made once."""
    settings = get_settings()
    text = normal_text(text, lang)
    if not text or len(text) > MAX_TEXT:
        raise VoiceUnavailable("nothing to say, or too much")
    if lang not in LANG_CODES:
        raise VoiceUnavailable(f"no voice for language {lang!r}")
    if not available():
        raise VoiceUnavailable("no VoiceLab key")
    if settings.voicelab_fake:
        voice, model = "fake", "tone"
    else:
        voice, model = voice_for(lang), settings.voicelab_model
    sent, speed = styled(text, mood)
    key = cache_key(sent, lang, voice, model, speed)
    path = Path(settings.voice_cache_dir) / f"{key}.wav"
    if path.is_file():
        return path
    with _lock(key):
        if path.is_file():
            return path
        audio = (
            fake_wav(text) if settings.voicelab_fake else _generate(sent, lang, voice, key, speed)
        )
        _save(path, audio)
    log.info("voice: new %s line (%s), %d chars, %d bytes", lang, mood, len(text), len(audio))
    return path


# ---------------------------------------------------------------- speech to text

STT_POLL_SECONDS = 60.0  # the longest a transcription is waited for
STT_LANGS = ("uz", "ru", "en", "auto")
# Audio VoiceLab accepts (it checks the container, not the name): the browser's recorder
# gives WebM/Opus or (Safari) MP4/AAC.
STT_TYPES = {
    "audio/webm": "webm",
    "audio/ogg": "ogg",
    "audio/mp4": "m4a",
    "audio/aac": "aac",
    "audio/mpeg": "mp3",
    "audio/wav": "wav",
    "audio/x-wav": "wav",
    "audio/flac": "flac",
}


def transcribe(audio: bytes, content_type: str, lang: str = "auto") -> dict:
    """What was said in a recording: {"text", "language"}. `lang`: uz, ru, en or auto.

    VoiceLab's POST /v1/stt takes the audio as multipart with a UUID Idempotency-Key and
    answers 202 with a job; GET /v1/stt/transcriptions/{id} is polled until `completed`.
    """
    if get_settings().voicelab_fake or not available():
        raise VoiceUnavailable("speech to text needs a VoiceLab key")
    kind = (content_type or "").split(";")[0].strip().lower()
    extension = STT_TYPES.get(kind)
    if not extension:
        raise VoiceUnavailable(f"audio type {kind or '?'} is not accepted")
    language = lang if lang in STT_LANGS else "auto"
    try:
        with _client() as http:
            response = http.post(
                "/v1/stt",
                files={"audio": (f"speech.{extension}", audio, kind)},
                data={"language": language},
                headers={"Idempotency-Key": str(uuid.uuid4())},
            )
            if response.status_code not in (200, 201, 202):
                raise VoiceUnavailable(f"VoiceLab refused the audio: {_error(response)}")
            job = response.json()
            deadline = time.monotonic() + STT_POLL_SECONDS
            wait = 0.6
            while job.get("status") not in ("completed", "failed"):
                if not job.get("id") or time.monotonic() > deadline:
                    raise VoiceUnavailable("VoiceLab took too long to transcribe")
                sleep(wait)
                wait = min(wait * 1.5, 3.0)
                polled = http.get(f"/v1/stt/transcriptions/{job['id']}")
                if polled.status_code != 200:
                    raise VoiceUnavailable(f"VoiceLab transcription: {_error(polled)}")
                job = polled.json()
    except httpx.HTTPError as exc:
        raise VoiceUnavailable(f"VoiceLab did not answer ({type(exc).__name__})") from None
    except ValueError:
        raise VoiceUnavailable("VoiceLab sent something that is not JSON") from None
    if job.get("status") != "completed":
        code = job.get("error", {}).get("code") if isinstance(job.get("error"), dict) else ""
        raise VoiceUnavailable(f"VoiceLab could not transcribe {code or ''}".strip())
    text = " ".join(str(job.get("transcript") or "").split())
    spoken = str(job.get("language") or "")
    ours = next((o for o, theirs in LANG_CODES.items() if theirs == spoken), None)
    log.info("voice: transcribed %d bytes into %d chars (%s)", len(audio), len(text), spoken)
    return {"text": text, "language": ours or (lang if lang in LANG_CODES else None)}
