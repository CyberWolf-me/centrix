"""Record a real AI run of the worked example, for "See an example" (app/agent/recording.py).

Start a server in AI mode on its own database, then run, for each language:

    APP_DATABASE_URL=sqlite:///D:/tmp/real.sqlite uv run uvicorn app.main:app --port 8040
    APP_DATABASE_URL=sqlite:///D:/tmp/real.sqlite uv run python scripts/record_run.py \
        http://127.0.0.1:8040 en

The worked example is created exactly as the web's "See an example" creates it, a fresh
plan run is started (replay off), and when it has finished the run is exported to
app/agent/recordings/sample-cafe-<lang>.json. Only what the screen showed and the tool
calls that saved the plan are kept: no keys, no personal data.
"""

from __future__ import annotations

import json
import re
import sys
import time

import httpx

from app import db
from app.agent import recording
from app.config import get_settings

# The same as SAMPLE_DRAFT and SAMPLE.point in web/src/components/start/sample.ts.
DRAFT = {
    "business_type": "cafe",
    "description": "Kafe, Chilonzor tumani",
    "region": "Toshkent shahri",
    "district": "Chilonzor tumani",
    "legal_form": "mchj",
    "own_funds": 150_000_000,
    "loan_amount": 200_000_000,
    "collateral_value": 250_000_000,
    "overrides": {
        "assumptions": {
            "tax_regime": "turnover_tax",
            "cogs_share": 0.35,
            "monthly_payroll": 30_000_000,
            "employees": 5,
            "monthly_rent": 24_000_000,
            "monthly_other_costs": 6_000_000,
            "loan": {"annual_rate": 0.24},
            "avg_check": 60_000,
            "customers_per_day": {"bad": 45, "expected": 80, "good": 110},
        }
    },
}
POINT = {"lat": 41.2756, "lon": 69.2034}
_SECRET = re.compile(r"(sk-|tvly-)[A-Za-z0-9_-]{6,}")


def main(base: str, lang: str) -> int:
    http = httpx.Client(base_url=base, timeout=60)
    business = http.post("/api/businesses", json={**DRAFT, "language": lang}).json()
    bid = business["business"]["id"]
    http.put(f"/api/businesses/{bid}/site/point?lang={lang}&radius=500", json=POINT)
    run = http.post(f"/api/businesses/{bid}/runs", json={"lang": lang, "replay": False}).json()
    print(f"business {bid}, run {run['id']} ({run['mode']})", flush=True)
    started = time.monotonic()
    while True:
        time.sleep(5)
        run = http.get(f"/api/businesses/{bid}/runs/latest").json()["run"]
        if run["status"] != "running":
            break
        print(f"  running {time.monotonic() - started:.0f} s", flush=True)
    print(f"finished: {run['status']} in {time.monotonic() - started:.0f} s", flush=True)
    print(_SECRET.sub(r"\1***", run["detail"])[:400], flush=True)
    if run["status"] != "done" or run["mode"] != "ai" or "fallback=" in run["detail"]:
        print("not recorded: the run must be a finished AI run the model wrote itself", flush=True)
        return 1
    db.init_engine(get_settings().database_url)
    with db.session() as session:
        made = recording.export(session, run["id"])
    text = json.dumps(made, ensure_ascii=False, indent=1)
    if _SECRET.search(text):
        print("not recorded: something that looks like a key is in the run", flush=True)
        return 1
    recording.RECORDINGS_DIR.mkdir(exist_ok=True)
    path = recording.RECORDINGS_DIR / f"sample-cafe-{lang}.json"
    path.write_text(text + "\n", encoding="utf-8")
    print(f"saved {path} ({len(made['timeline'])} items)", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
