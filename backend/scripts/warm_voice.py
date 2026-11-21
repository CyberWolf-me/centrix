"""Speak every line Centrix says on the research screen of "See an example", ahead of time.

    uv run python scripts/warm_voice.py            # all three languages
    uv run python scripts/warm_voice.py en         # one language
    uv run python scripts/warm_voice.py --dry-run  # print the lines, call nothing
    uv run python scripts/warm_voice.py --voices   # list the account's voices per language

The research screen (web/src/pages/Run.tsx, `spoken`) says Centrix's lines aloud, and the
server caches each spoken line by its exact text (app/voice.py). So the lines
are worked out here exactly as the screen builds them:

1. the recorded run (app/agent/recordings/sample-cafe-<lang>.json) is replayed in this
   process, on an in-memory database, through the same pipeline as on the server (the same
   events, the same saved sections and number checks), with no pauses;
2. its events become beats as in web/src/components/run/model.ts (`beatsOf`, `beatType`);
3. each beat becomes the line Centrix says aloud as in Run.tsx's `spoken` (less than the
   bubble shows: no search query or web address is ever read out), with the words read from
   web/src/locales/run.ts, plus the fixed lines (start, thinking, final checks, done), each
   with Centrix's mood for that beat (Run.tsx's `mood`), which sets the tone.

Then each line goes through `voice.speak`, which generates it once (VoiceLab) and keeps the
WAV under data/voice. If Run.tsx's `spoken` changes, change `say_lines` below with it.
Without VOICELAB_API_KEY in backend/.env this prints a note and does nothing.
"""

from __future__ import annotations

import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlparse

BACKEND = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BACKEND), str(BACKEND / "scripts")]
os.chdir(BACKEND)  # backend/.env, as the server reads it

LANGS = ("uz", "ru", "en")
RUN_LOCALE = BACKEND.parent / "web" / "src" / "locales" / "run.ts"
MAX_CHARS = 400  # what the screen will ask for (app/api/voice.py)
WORKERS = 4  # lines generated at the same time


# ---------------------------------------------------------------- the screen's words


def words(lang: str) -> dict[str, str]:
    """run.ts's `'key': ['uz', 'ru', 'en']` entries, in one language."""
    source = RUN_LOCALE.read_text(encoding="utf-8")
    index = LANGS.index(lang)
    out = {}
    for key, body in re.findall(r"'(run\.[\w.]+)':\s*\[(.*?)\]", source, flags=re.DOTALL):
        texts = re.findall(r"'((?:[^'\\]|\\.)*)'", body)
        if len(texts) > index:
            out[key] = texts[index]
    return out


def fill(template: str, **values) -> str:
    """i18next with `{name}` placeholders and no escaping."""
    return re.sub(r"\{(\w+)\}", lambda m: str(values.get(m.group(1), m.group(0))), template)


def tidy(text: str) -> str:
    """web/src/lib/format.ts `tidy`, the Uzbek apostrophes (spoken text evens them out anyway)."""
    text = re.sub(r"([oOgG])'", "\\1\u2018", text)
    return re.sub(r"(?<=[^\W\d_])'(?=[^\W\d_])", "\u2019", text)


def host(url: str | None) -> str:
    """web/src/components/run/model.ts `host`."""
    if not url:
        return ""
    name = urlparse(url).hostname
    return re.sub(r"^www\.", "", name) if name else url


def beat_type(act: dict) -> str:
    """model.ts `beatType`."""
    if act.get("topic") == "site":
        return "site"
    if act.get("phase") == "failed":
        return "failed"
    kind = act.get("kind")
    if kind == "search":
        return "results" if act.get("phase") == "results" else "search"
    if kind == "read":
        name = host(act.get("url"))
        if act.get("source") == "stat" or name == "stat.uz" or name.endswith(".stat.uz"):
            return "stat"
        return "open" if act.get("phase") == "start" else "page"
    if kind == "calc":
        if (
            act.get("tool") == "record_fact"
            or act.get("fact")
            or (act.get("url") and not act.get("tool"))
        ):
            return "fact"
        return "calc"
    if kind == "write":
        return "write"
    return "note"


# Run.tsx's `mood` per beat type: the tone each line is spoken in.
MOOD_OF = {
    "site": "search",
    "search": "search",
    "results": "search",
    "open": "read",
    "page": "read",
    "stat": "read",
    "fact": "happy",
    "failed": "think",
    "calc": "count",
    "write": "write",
    "saved": "write",
    "note": "think",
}


_CYRILLIC = re.compile(r"[\u0400-\u04FF]")
_ADDRESS = re.compile(r"[a-z0-9-]+\.[a-z]{2,}", re.IGNORECASE)
# The lines Centrix says while the model thinks that carry no figure (run.wait.*).
WAIT_KEYS = (
    "page.1",
    "page.2",
    "results.1",
    "results.2",
    "think.1",
    "think.3",
    "draft.1",
    "draft.3",
)


def speakable(text: str, lang: str) -> bool:
    """web/src/lib/voice.ts `speakable`: the language's own alphabet, and no web address."""
    return not (lang != "ru" and _CYRILLIC.search(text)) and not _ADDRESS.search(text)


def say_lines(
    lang: str, acts: list[dict], saved: list[dict], titles: dict, place: str
) -> list[tuple[str, str]]:
    """Every (line, mood) Run.tsx's `spoken` and `mood` can give for this run, without repeats.

    Aloud Centrix says less than its bubble shows: a search and a page read get a plain line (no
    query, no address), search results, a page being opened and a saved section pass in
    silence, and a line that would not read well in this language is left out."""
    w = words(lang)
    fix = tidy if lang == "uz" else (lambda text: text)
    business_name = fix(place).split(",")[0]

    def nn(value, default):  # JavaScript's `??`
        return default if value is None else value

    lines: list[tuple[str, str]] = [(w["run.say.start"], "idle")]
    for act in acts:
        if act.get("kind") == "calc" and act.get("tool") == "market_snapshot":
            continue  # beatsOf leaves it out
        kind = beat_type(act)
        if kind in ("results", "open"):
            continue
        if kind == "search":
            line = w["run.voice.search"]
        elif kind == "page":
            line = w["run.voice.page"]
        elif kind == "fact":
            label = nn((act.get("fact") or {}).get("label"), act.get("text"))
            line = fill(w["run.say.fact"], label=fix(label))
            if not speakable(line, lang):
                line = w["run.voice.fact"]
        else:
            if kind in ("site", "note", "calc"):
                line = fix(act.get("text", ""))
            elif kind == "stat":
                figures = act.get("figures") or [{}]
                place_ = fix(nn(figures[0].get("place"), business_name))
                line = fill(w["run.say.stat"], place=place_)
            elif kind == "failed":
                line = w["run.say.failed"]
            else:  # write: the section's title as the plan gives it in this language
                title = titles.get(act.get("section")) or fix(
                    nn(act.get("title"), nn(act.get("section"), ""))
                )
                line = fill(w["run.say.write"], title=title) if title else w["run.say.finishing"]
            if not speakable(line, lang):
                continue
        lines.append((line, MOOD_OF[kind]))
    lines += [(w[f"run.wait.{key}"], "think") for key in WAIT_KEYS]
    lines += [
        (w["run.say.finishing"], "think"),
        (w["run.say.done"], "celebrate"),
        (w["run.say.stopped"], "sleep"),
    ]
    out: list[tuple[str, str]] = []
    for line in lines:
        if line[0] and line not in out:
            out.append(line)
    return out


# ---------------------------------------------------------------- the replay


def replay_lines(lang: str) -> list[tuple[str, str]] | None:
    """Replay the recorded example in `lang` in this process; the lines its screen shows."""
    from fastapi.testclient import TestClient
    from record_run import DRAFT, POINT  # the worked example, as "See an example" makes it

    from app import db
    from app.db import Event
    from app.main import create_app

    with TestClient(create_app()) as client:
        made = client.post("/api/businesses", json={**DRAFT, "language": lang}).json()
        bid = made["business"]["id"]
        client.put(f"/api/businesses/{bid}/site/point?lang={lang}&radius=500", json=POINT)
        client.post(f"/api/businesses/{bid}/runs", json={"lang": lang})
        run = client.get(f"/api/businesses/{bid}/runs/latest").json()["run"]
        if not run.get("replay"):
            print(f"  {lang}: the example no longer matches its recording; nothing to warm")
            return None
        titles = {
            s["id"]: (tidy(s["title"]) if lang == "uz" else s["title"])
            for s in client.get(f"/api/businesses/{bid}/plan?lang={lang}").json()["sections"]
        }
        place = made["business"]["place"].get(lang, "")
        with db.session() as session:
            events = [
                (e.type, e.payload)
                for e in session.query(Event).filter(Event.business_id == bid).order_by(Event.id)
                if e.payload.get("run_id") in (run["id"], None)
            ]
    acts = [p for t, p in events if t == "run.activity"]
    saved = [p for t, p in events if t == "plan.section_saved"]
    return say_lines(lang, acts, saved, titles, place)


def main(argv: list[str]) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # a Windows console may not be UTF-8
    os.environ["APP_RUN_IN_BACKGROUND"] = "false"
    from app import db, voice
    from app.agent import recording
    from app.config import get_settings

    get_settings.cache_clear()
    if "--voices" in argv:
        if not voice.available() or get_settings().voicelab_fake:
            print("No VOICELAB_API_KEY in backend/.env: add it to list the voices.")
            return 0
        for lang in LANGS:
            print(f"{lang}: Centrix uses {voice.voice_for(lang)}")
            for v in voice.voices(lang):
                print(f"  {v['id']}  {v.get('name', '')}  {v.get('gender') or ''}")
        return 0
    dry = "--dry-run" in argv
    if not dry and not voice.available():
        print("No VOICELAB_API_KEY in backend/.env: Centrix's voice is off, nothing to warm.")
        return 0
    langs = [a for a in argv if a in LANGS] or list(LANGS)
    recording._pause = lambda seconds: None
    db.init_engine("sqlite://")
    failed = 0

    def one(lang: str, line: str, mood: str) -> str:
        started = time.monotonic()
        try:
            path = voice.speak(line, lang, mood)
        except voice.VoiceUnavailable as exc:
            return f"  failed ({exc}): {line[:60]}"
        took = time.monotonic() - started
        return f"  {'new ' if took > 0.05 else 'have'} {path.name[:12]}  [{mood}] {line[:70]}"

    for lang in langs:
        lines = replay_lines(lang)
        if not lines:
            continue
        lines = [(t, m) for t, m in lines if len(voice.normal_text(t, lang)) <= MAX_CHARS]
        print(f"{lang}: {len(lines)} lines", flush=True)
        if dry:
            for line, mood in lines:
                print(f"  [{mood}] {line}")
            continue
        # A few lines at a time: VoiceLab takes some seconds per line.
        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            for report in pool.map(lambda item, lang=lang: one(lang, *item), lines):
                failed += report.startswith("  failed")
                print(report, flush=True)
    if failed:
        print(f"{failed} lines could not be spoken; run again to retry them.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
