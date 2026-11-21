"""Record a real AI review of a sample persona (app/agent/review_replay.py).

With the AI and the web search set up in backend/.env:

    PYTHONPATH=. uv run python scripts/record_review.py sardor en
    PYTHONPATH=. uv run python scripts/record_review.py shirin ru

A workspace is filled with the persona in a database of its own, a fresh review is made
(replay off) and, when it is a finished AI review that read the banks' pages itself, it is
exported to app/agent/review_recordings/<persona>-<lang>.json. Only what the screen showed,
the offers and the words of the findings are kept: no keys, no personal data.
"""

from __future__ import annotations

import json
import re
import sys
import tempfile
from pathlib import Path

from app import db as database
from app.agent import review_replay, runs
from app.api.money import PERSONAS
from app.db import Business
from app.mandate import service as mandate
from app.money import personas

_SECRET = re.compile(r"(sk-|tvly-)[A-Za-z0-9_-]{6,}")
MIN_OFFERS = 3  # fewer than this read from the web is not worth replaying


def main(persona: str, lang: str) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    kind, business_type = PERSONAS[persona]
    folder = Path(tempfile.mkdtemp(prefix="review-recording-"))
    database.init_engine(f"sqlite:///{(folder / 'run.sqlite').as_posix()}")
    with database.session() as db:
        business = Business(kind=kind, business_type=business_type, language=lang)
        db.add(business)
        db.flush()
        personas.seed(db, business, persona)
        mandate.rules(db, business.id)
        db.commit()
        run = runs.start_review_run(db, business, lang, background=False, replay=False)
        print(f"run {run.id}: {run.mode}, {run.status}", flush=True)
        print(_SECRET.sub(r"\1***", run.detail or "")[:300], flush=True)
        if run.status != "done" or run.mode != "ai":
            print("not recorded: the review must be a finished AI review", flush=True)
            return 1
        made = review_replay.export(db, run.id)
    offers, words = len(made["offers"]), len(made["words"])
    print(f"offers read on the web: {offers}; findings worded by the model: {words}", flush=True)
    if offers < MIN_OFFERS or not words:
        print("not recorded: too little came from the web or the model this time", flush=True)
        return 1
    text = json.dumps(made, ensure_ascii=False, indent=1)
    if _SECRET.search(text):
        print("not recorded: something that looks like a key is in the review", flush=True)
        return 1
    review_replay.RECORDINGS_DIR.mkdir(exist_ok=True)
    path = review_replay.RECORDINGS_DIR / f"{persona}-{lang}.json"
    path.write_text(text + "\n", encoding="utf-8")
    print(f"saved {path} ({len(made['timeline'])} lines)", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
