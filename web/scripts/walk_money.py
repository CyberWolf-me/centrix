"""Walk through the personal or the business path in a real browser, the way the demo goes.

Landing -> Personal (salary) or Business (how it works) -> the sample -> "Start the review" -> the agent's desk to the end ->
hold to approve the first waiting proposal (the practice bank must change by exactly what the
receipt says; a deposit lowers the card by exactly its amount) -> Undo (the action is undone
and the bank is back as it was) -> "Open my workspace" -> each view by its own address (its heading shows, nothing
scrolls sideways, no raw placeholder or locale key is on screen, no words of another language)
-> ask Centrix a question ->
the ledger: an expense typed in words is read, confirmed and written down. Button and field
names are read from the locale files, so the walk follows the copy. Saves a screenshot of each
step to web/.shots/money-<persona>-<lang>-<width>-*.png and reports every problem it met.

Usage (from backend/):
    uv run python ../web/scripts/walk_money.py [base-url] [--lang uz|ru|en]
        [--persona sardor|shirin|aziza] [--width 1440|390] [--live] [--voice]
    uv run python ../web/scripts/walk_money.py [base-url] --file <statement> --who
        personal|self_employed|yatt|llc [--salary 9200000] [--lang ...] [--width ...]

--file uploads a statement of your own through the landing's upload button instead of taking
the sample (the files in demo-statements/ are made for this): the review is then a live one.

--live asks for a fresh review instead of the recorded one (slower; needs the keys).
--voice turns Centrix's voice on with the speech answered by the walk itself (a moment of
silence, so no speech credit is spent): every line Centrix would say is checked to be in the
screen's language.
Exit code 0 when there were no problems.
"""

import io
import json
import re
import sys
import wave
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from langcheck import foreign, on_screen

sys.stdout.reconfigure(encoding="utf-8")


def arg(name: str, default: str) -> str:
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


base = next((a for a in sys.argv[1:] if a.startswith("http")), "http://localhost:5173").rstrip("/")
lang = arg("--lang", "uz")
persona = arg("--persona", "sardor")
width = int(arg("--width", "1440"))
live = "--live" in sys.argv
voiced = "--voice" in sys.argv
upload = arg("--file", "")
who = arg("--who", "")
salary = arg("--salary", "14500000")
if upload:
    if who not in ("personal", "self_employed", "yatt", "llc") or not Path(upload).is_file():
        sys.exit("usage: --file <statement> --who personal|self_employed|yatt|llc")
    persona = Path(upload).stem
elif lang not in ("uz", "ru", "en") or persona not in ("sardor", "shirin", "aziza"):
    sys.exit("usage: --lang uz|ru|en --persona sardor|shirin|aziza")
business = who != "personal" if upload else persona in ("shirin", "aziza")
height = 900 if width >= 700 else 844
web = Path(__file__).resolve().parent.parent
shots = web / ".shots"
shots.mkdir(exist_ok=True)
problems: list[str] = []
LANGS = ("uz", "ru", "en")
VIEWS = (
    ("overview", "cashflow", "ledger", "taxes", "loans", "actions")
    if business
    else ("overview", "spending", "savings", "loans", "taxes", "ledger", "actions")
)
QUESTION = {
    "uz": "Bir oyda qancha sarflayman?",
    "ru": "Сколько я трачу в месяц?",
    "en": "How much do I spend a month?",
}[lang]
ENTRY = {
    "uz": "Bugun bozorda 900 ming so'm naqd sarfladim",
    "ru": "Сегодня потратил на базаре 900 тысяч сум наличными",
    "en": "Today I spent 900 thousand soums in cash at the bazaar",
}[lang]
# What must never reach the screen: an unfilled placeholder or a locale key instead of its text.
RAW = re.compile(
    r"\{\{?[a-z_]+\}?\}|\b(?:ws|money|home|run|start|report)\.[a-z_]+(?:\.[a-z_0-9]+)+\b"
)


def label(key: str) -> str:
    """The text of a locale key in this language, read from web/src/locales/*.ts."""
    pattern = re.compile(
        r"'"
        + re.escape(key)
        + r"':\s*\[\s*'((?:[^'\\]|\\.)*)',\s*'((?:[^'\\]|\\.)*)',\s*'((?:[^'\\]|\\.)*)'"
    )
    for file in sorted((web / "src" / "locales").glob("*.ts")):
        match = pattern.search(file.read_text(encoding="utf-8"))
        if match:
            return match.group(LANGS.index(lang) + 1).replace("\\'", "'")
    sys.exit(f"no locale key {key}")


WHO = label("home.who.business" if business else "home.who.personal")
REGIME = label(
    f"home.regime.{who if upload and business else 'self_employed' if persona == 'aziza' else 'yatt'}"
)
SKIP = label("money.skip.run")
NEXT = label("home.next")
GO = label("home.go.review")
START = label("money.idle.start")
OPEN = label("money.end.open")
HOLD = label("money.card.hold")
UNDO = label("money.card.undo")
ASK = label("ws.ask.placeholder")
ASK_OPEN = label("ws.ask.open")
READ = label("ws.ledger.send")
FIELD = label("ws.ledger.placeholder.business" if business else "ws.ledger.placeholder.personal")
CONFIRM = label("ws.ledger.confirm")
SAVED = label("ws.ledger.saved")
LIVE = label("money.replay.live")


def launch(p):
    for channel in ("chrome", "msedge", "chromium"):
        try:
            return p.chromium.launch(channel=channel)
        except Exception:  # noqa: BLE001 - try the next installed browser
            continue
    sys.exit("no browser available")


def problem(text: str) -> None:
    problems.append(text)
    print("  PROBLEM:", text, flush=True)


def shot(page, name: str) -> None:
    page.screenshot(path=str(shots / f"money-{persona}-{lang}-{width}-{name}.png"))


def workspace(page, wid: str) -> dict:
    return page.request.get(f"{base}/api/workspaces/{wid}?lang={lang}").json()


def bank(data: dict) -> dict:
    return {
        f"{a['kind']}:{a['name']}": a["balance"] for a in data["accounts"] if a["status"] == "open"
    }


mixed: set[str] = set()


def one_language(page, where: str) -> None:
    """Every line on screen is in the screen's language (names and quoted pages aside). A line
    is reported once."""
    for line, hits in on_screen(page, lang):
        if line in mixed or QUESTION in line or ENTRY in line:
            continue
        mixed.add(line)
        problem(f"{where}: another language ({', '.join(hits[:5])}): {line[:140]}")


spoken: list[tuple[str, str]] = []


def silence() -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(24000)
        wav.writeframes(b"\x00\x00" * 4800)
    return out.getvalue()


def voice_on(page) -> None:
    """Centrix's voice, answered here: the line it would say is kept and checked, nothing is
    sent to the speech service."""
    quiet = silence()

    def say(route) -> None:
        body = json.loads(route.request.post_data or "{}")
        line, said_in = str(body.get("text", "")), str(body.get("lang", ""))
        if (line, said_in) not in spoken:
            spoken.append((line, said_in))
            if said_in != lang:
                problem(f"voice: a line said in {said_in} on a {lang} screen: {line[:120]}")
            for _, hits in foreign(line, lang):
                problem(f"voice: another language ({', '.join(hits[:5])}): {line[:140]}")
        route.fulfill(status=200, content_type="audio/wav", body=quiet)

    page.route(
        "**/api/meta/voice",
        lambda route: route.fulfill(json={"available": True, "languages": list(LANGS)}),
    )
    page.route("**/api/voice", say)


def look(page, where: str) -> None:
    """Nothing scrolls sideways, no raw placeholder or key is on screen, one language."""
    wide = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    if wide > 1:
        problem(f"{where}: the page is {wide} px wider than the screen")
    one_language(page, where)
    text = page.inner_text("body")
    for found in sorted({m.group(0) for m in RAW.finditer(text)}):
        if "." in found and re.search(r"\.(uz|ru|com|org|net)\b", found):
            continue  # a site's name, not a locale key
        problem(f"{where}: raw text on screen: {found}")


def hold(page, button) -> None:
    button.scroll_into_view_if_needed()
    box = button.bounding_box()
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.mouse.down()
    page.wait_for_timeout(2600)
    page.mouse.up()


def wait_for(page, check, seconds: float, step: int = 500):
    waited = 0.0
    while waited < seconds:
        value = check()
        if value:
            return value
        page.wait_for_timeout(step)
        waited += step / 1000
    return None


with sync_playwright() as p:
    browser = launch(p)
    page = browser.new_page(viewport={"width": width, "height": height})
    page.on("console", lambda m: problem(f"console: {m.text[:200]}") if m.type == "error" else None)
    page.on("pageerror", lambda e: problem(f"page error: {str(e)[:200]}"))
    page.on(
        "response",
        lambda r: (
            problem(f"{r.status} from {r.url.replace(base, '')[:120]}") if r.status >= 500 else None
        ),
    )
    page.add_init_script(f"localStorage.setItem('lang', '{lang}')")
    # The walk never spends speech credits: the voice stays off, or is answered by the walk.
    page.add_init_script(f"localStorage.setItem('centrix.voice', '{'on' if voiced else 'off'}')")
    if voiced:
        voice_on(page)

    # 1. The landing: the path's tab, the sample, start.
    print(f"{persona} / {lang} / {width} px", flush=True)
    page.goto(base + "/", wait_until="networkidle")
    page.get_by_role("tab", name=WHO).first.click()
    if business:  # how the business works picks the sample: self-employed is Aziza
        page.get_by_role("button", name=REGIME, exact=True).first.click()
    else:  # a person gives the salary; the sample keeps its own
        page.locator("input[inputmode=numeric]").fill(salary)
    page.get_by_role("button", name=NEXT, exact=True).click()
    if upload:  # the statement goes in through the upload button, as a person's own would
        page.locator("input[type=file]").set_input_files(upload)
        page.wait_for_timeout(400)
        if Path(upload).name not in page.inner_text("body"):
            problem("the chosen file's name is not shown on the landing")
    look(page, "landing")
    shot(page, "1-landing")
    page.get_by_role("button", name=GO).click()
    page.wait_for_url("**/w/*/run**", timeout=60000)
    wid = page.url.split("/w/")[1].split("/")[0]
    print("  workspace", wid, flush=True)

    # 2. The desk, to the end.
    page.get_by_role("button", name=START, exact=True).click()
    if live:
        page.get_by_role("button", name=LIVE).click(timeout=20000)
    # While it works, what it shows and says is read every second and a half.
    skipped = False
    for tick in range(280):
        if page.get_by_text(OPEN).count():
            break
        one_language(page, "desk")
        if upload and tick == 12:
            # A live review is long: after a look, Skip. The app opens only once the review
            # is over, with its suggestions in place.
            shot(page, "2-desk")
            page.get_by_role("button", name=SKIP).click()
            page.wait_for_url(re.compile(rf"/w/{wid}/?$"), timeout=150000)
            skipped = True
            break
        page.wait_for_timeout(1500)
    if not skipped:
        page.get_by_text(OPEN).first.wait_for(timeout=10000)
        page.wait_for_timeout(1500)
        look(page, "desk")
    shot(page, "2-desk-end")
    before = workspace(page, wid)
    waiting = [x for x in before["proposals"] if x["status"] == "proposed" and x["tier"] != "never"]
    if not before["proposals"]:
        problem("the review made no proposals")
    if (before.get("run") or {}).get("status") != "done":
        problem(f"the review did not finish: {before.get('run')}")

    # 3. Hold to approve, on the Actions view: every waiting proposal is listed there, one open
    # at a time (the first by default), so exactly one approve button is in sight.
    page.goto(f"{base}/w/{wid}/actions", wait_until="domcontentloaded")
    buttons = page.get_by_role("button", name=HOLD)
    buttons.first.wait_for(timeout=30000)
    listed = sum(page.locator(f"#p{x['id']}").count() for x in waiting)
    if listed != len(waiting):
        problem(f"{len(waiting)} proposals wait, {listed} are listed")
    if buttons.count() != 1:
        problem(f"{buttons.count()} approve buttons are shown, expected the open card's one")
    # A deposit when there is one (money moves, so the amounts can be checked), else the first.
    target = next(
        (x for x in waiting if (x.get("action") or {}).get("type") == "open_deposit"), waiting[0]
    )
    card = page.locator(f"#p{target['id']}")
    if card.get_by_role("button", name=HOLD).count() == 0:
        card.locator("button[aria-expanded]").first.click()
    hold(page, card.get_by_role("button", name=HOLD))
    done = wait_for(
        page,
        lambda: next(
            (
                a
                for a in workspace(page, wid)["actions"]
                if a["status"] == "done" and a["proposal_id"] == target["id"]
            ),
            None,
        ),
        30,
    )
    shot(page, "3-approved")
    after = workspace(page, wid)
    if done is None:
        problem("holding the button did not carry the action out")
    else:
        print("  approved:", done["type"], done.get("receipt", {}).get("reference"), flush=True)
        if done["type"] == "open_deposit":
            amount = done["params"]["amount"]
            card = next(k for k in bank(before) if k.startswith("card:"))
            moved = bank(before)[card] - bank(after)[card]
            if moved != amount:
                problem(f"the deposit is {amount}, the card fell by {moved}")
            if amount not in [v for k, v in bank(after).items() if k.startswith("deposit:")]:
                problem(f"no deposit of {amount} in the practice bank")
        # 4. Undo, where the action can be undone.
        if done.get("can_undo"):
            undo = page.get_by_role("button", name=UNDO, exact=True)
            undo.first.wait_for(timeout=15000)
            undo.first.click()
            undone = wait_for(
                page,
                lambda: any(
                    a["id"] == done["id"] and a["status"] == "undone"
                    for a in workspace(page, wid)["actions"]
                ),
                20,
            )
            if not undone:
                problem("Undo did not undo the action")
            elif bank(workspace(page, wid)) != bank(before):
                problem(
                    f"after Undo the bank is {bank(workspace(page, wid))}, before it was {bank(before)}"
                )
            shot(page, "4-undone")

    # 5. Each view by its own address.
    for view in VIEWS:
        page.goto(
            f"{base}/w/{wid}/{view}" if view != "overview" else f"{base}/w/{wid}",
            wait_until="domcontentloaded",
        )
        page.locator("main h1, main h2").first.wait_for(timeout=30000)
        page.wait_for_timeout(900)
        look(page, view)
        shot(page, f"5-{view}")

    # 6. A question for Centrix.
    page.goto(f"{base}/w/{wid}", wait_until="domcontentloaded")
    # On a phone the bar is one button above the tabs until it is asked for.
    opener = page.get_by_role("button", name=ASK_OPEN, exact=True)
    if width < 1024:
        opener.first.click(timeout=15000)
    box = page.get_by_placeholder(ASK)
    box.wait_for(timeout=30000)
    box.fill(QUESTION)
    box.press("Enter")
    answered = wait_for(
        page,
        lambda: (
            page.get_by_text("“" + QUESTION[:16]).count() or page.get_by_text(QUESTION).count() > 0
        ),
        60,
    )
    page.wait_for_timeout(1200)
    if not answered:
        problem("no answer to the question")
    look(page, "ask")
    shot(page, "6-ask")

    # 7. The ledger: words in, an entry out, written down.
    page.goto(f"{base}/w/{wid}/ledger", wait_until="domcontentloaded")
    rows_before = page.request.get(
        f"{base}/api/workspaces/{wid}/transactions?lang={lang}&limit=1"
    ).json()["total"]
    field = page.get_by_placeholder(FIELD)
    field.wait_for(timeout=30000)
    field.fill(ENTRY)
    page.get_by_role("button", name=READ).click()
    confirm = page.get_by_role("button", name=CONFIRM)
    try:
        confirm.wait_for(timeout=60000)
        shot(page, "7-heard")
        if "900" not in page.inner_text("main"):
            problem("the entry read from the words does not show 900 000")
        confirm.click()
        page.get_by_text(SAVED).first.wait_for(timeout=20000)
        rows_after = page.request.get(
            f"{base}/api/workspaces/{wid}/transactions?lang={lang}&limit=1"
        ).json()["total"]
        if rows_after != rows_before + 1:
            problem(f"the ledger had {rows_before} rows, now {rows_after}")
    except Exception as error:  # noqa: BLE001 - the walk goes on and reports it
        problem(f"the ledger entry was not read or saved: {str(error)[:120]}")
    look(page, "ledger")
    shot(page, "7-ledger")
    browser.close()

if voiced:
    print(f"  Centrix said {len(spoken)} lines", flush=True)
    (shots / f"money-{persona}-{lang}-{width}-said.txt").write_text(
        "\n".join(f"[{l}] {t}" for t, l in spoken), encoding="utf-8"
    )
print(f"{persona} / {lang} / {width}: {len(problems)} problems", flush=True)
sys.exit(1 if problems else 0)
