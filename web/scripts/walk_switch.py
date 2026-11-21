"""Switch the language where a review is already written, and in the middle of one.

A sample person's review is recorded, so it costs nothing to make again: after a switch the
workspace and the review screen must show it in the new language, with no line left in the old
one. Usage (from backend/): uv run python ../web/scripts/walk_switch.py [base-url] [--persona sardor|shirin]
"""

import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from langcheck import on_screen

sys.stdout.reconfigure(encoding="utf-8")
base = next((a for a in sys.argv[1:] if a.startswith("http")), "http://127.0.0.1:5173").rstrip("/")
persona = sys.argv[sys.argv.index("--persona") + 1] if "--persona" in sys.argv else "sardor"
kind = "business" if persona == "shirin" else "personal"
web = Path(__file__).resolve().parent.parent
shots = web / ".shots"
shots.mkdir(exist_ok=True)
problems: list[str] = []
SHORT = {"uz": "O‘z", "ru": "Ру", "en": "En"}
VIEWS = (
    ("", "savings", "loans", "taxes", "actions")
    if kind == "personal"
    else ("", "cashflow", "taxes", "loans", "actions")
)


def label(key: str, lang: str) -> str:
    pattern = re.compile(
        r"'"
        + re.escape(key)
        + r"':\s*\[\s*'((?:[^'\\]|\\.)*)',\s*'((?:[^'\\]|\\.)*)',\s*'((?:[^'\\]|\\.)*)'"
    )
    for file in sorted((web / "src" / "locales").glob("*.ts")):
        match = pattern.search(file.read_text(encoding="utf-8"))
        if match:
            return match.group(("uz", "ru", "en").index(lang) + 1).replace("\\'", "'")
    sys.exit(f"no locale key {key}")


def problem(text: str) -> None:
    problems.append(text)
    print("  PROBLEM:", text, flush=True)


seen: set[str] = set()


def one_language(page, lang: str, where: str) -> None:
    for line, hits in on_screen(page, lang):
        if (lang, line) not in seen:
            seen.add((lang, line))
            problem(f"{where} [{lang}]: another language ({', '.join(hits[:5])}): {line[:140]}")


def written(page, wid: str) -> str | None:
    run = page.request.get(f"{base}/api/workspaces/{wid}/runs/latest").json().get("run") or {}
    return run.get("language") if run.get("status") == "done" else None


def wait_written(page, wid: str, lang: str, seconds: float) -> bool:
    for _ in range(int(seconds / 0.5)):
        if written(page, wid) == lang:
            return True
        page.wait_for_timeout(500)
    return False


with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.on("pageerror", lambda e: problem(f"page error: {str(e)[:200]}"))
    page.on("console", lambda m: problem(f"console: {m.text[:200]}") if m.type == "error" else None)
    page.add_init_script(
        "if (!localStorage.getItem('lang')) localStorage.setItem('lang', 'en'); localStorage.setItem('centrix.voice', 'off')"
    )

    # A sample workspace with a finished review in English.
    made = page.request.post(
        f"{base}/api/workspaces?lang=en",
        data={"kind": kind, "language": "en", "persona": persona, "profile": {}},
    ).json()
    wid = str(made["id"])
    print(f"{persona}: workspace {wid}", flush=True)
    page.request.post(f"{base}/api/workspaces/{wid}/runs?lang=en", data={"lang": "en"})
    page.request.post(f"{base}/api/workspaces/{wid}/runs/latest/skip", data={})
    if not wait_written(page, wid, "en", 60):
        problem("the first review did not finish")

    # 1. The workspace, then the language switch on it: Russian, then Uzbek.
    page.goto(f"{base}/w/{wid}", wait_until="domcontentloaded")
    page.wait_for_timeout(2500)
    one_language(page, "en", "workspace")
    for lang in ("ru", "uz"):
        page.locator(f"button[lang={lang}], [role=tab][lang={lang}]").first.click()
        if not wait_written(page, wid, lang, 40):
            problem(
                f"after the switch to {lang} the review is still written in {written(page, wid)}"
            )
        page.wait_for_timeout(2500)
        for view in VIEWS:
            page.goto(f"{base}/w/{wid}/{view}".rstrip("/"), wait_until="domcontentloaded")
            page.wait_for_timeout(1800)
            one_language(page, lang, f"workspace/{view or 'overview'}")
        page.screenshot(path=str(shots / f"switch-{persona}-workspace-{lang}.png"))
        page.goto(f"{base}/w/{wid}", wait_until="domcontentloaded")
        page.wait_for_timeout(1500)

    # 2. The finished review on its own screen, then a switch there: it opens at its end in English.
    page.goto(f"{base}/w/{wid}/run", wait_until="domcontentloaded")
    page.wait_for_timeout(4000)
    one_language(page, "uz", "review, at its end")
    page.locator("button[lang=en]").first.click()
    if not wait_written(page, wid, "en", 40):
        problem(
            f"the finished review was not made again in English (written in {written(page, wid)})"
        )
    page.wait_for_timeout(5000)
    one_language(page, "en", "review, at its end, after the switch")
    page.screenshot(path=str(shots / f"switch-{persona}-end-en.png"))

    # 3. A switch in the middle of the show: it starts again in the new language.
    page.request.post(
        f"{base}/api/workspaces/{wid}/runs?lang=en", data={"lang": "en", "replay": True}
    )
    page.goto(f"{base}/w/{wid}/run", wait_until="domcontentloaded")
    page.wait_for_timeout(16000)
    one_language(page, "en", "review, running")
    page.locator("button[lang=ru]").first.click()
    for _ in range(40):
        page.wait_for_timeout(1500)
        one_language(page, "ru", "review, after a switch in the middle")
    page.screenshot(path=str(shots / f"switch-{persona}-middle-ru.png"))
    run = page.request.get(f"{base}/api/workspaces/{wid}/runs/latest").json().get("run") or {}
    if run.get("language") != "ru":
        problem(f"after the switch in the middle the review is written in {run.get('language')}")
    browser.close()

print(f"switch / {persona}: {len(problems)} problems", flush=True)
sys.exit(1 if problems else 0)
