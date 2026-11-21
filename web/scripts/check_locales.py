"""Check the copy itself: every locale key has its three languages, each in its own language.

Reads the texts from the running app (the i18n store, so what the screens really get) and
reports: a key missing a language, Cyrillic in Uzbek or English, no Cyrillic in a Russian
sentence, a text that is the same in two languages, and words of another language.

Usage (from backend/): uv run python ../web/scripts/check_locales.py [base-url]
"""

import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from langcheck import CYRILLIC, foreign_words

sys.stdout.reconfigure(encoding="utf-8")
base = next((a for a in sys.argv[1:] if a.startswith("http")), "http://127.0.0.1:5173").rstrip("/")
PLACEHOLDER = re.compile(r"\{\{?[A-Za-z0-9_]+\}?\}")
LETTERS = re.compile(r"[A-Za-zЀ-ӿ]{3,}")

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page()
    page.add_init_script("localStorage.setItem('centrix.voice', 'off')")
    page.goto(base + "/", wait_until="domcontentloaded")
    page.wait_for_timeout(1500)
    data = page.evaluate(
        """async () => {
            const mod = await import('/src/lib/i18n.ts')
            const store = mod.default.store.data
            return { uz: store.uz.translation, ru: store.ru.translation, en: store.en.translation }
        }"""
    )
    browser.close()

keys = sorted(set(data["uz"]) | set(data["ru"]) | set(data["en"]))
problems: list[str] = []
for key in keys:
    uz, ru, en = (data[lang].get(key) for lang in ("uz", "ru", "en"))
    # A placeholder is filled in later, in the screen's language: it is not a word.
    uz, ru, en = (PLACEHOLDER.sub("0", t) if t else t for t in (uz, ru, en))
    for lang, text in (("uz", uz), ("ru", ru), ("en", en)):
        if (text is None or (text == "" and any(t for t in (uz, ru, en)))) and not key.endswith(
            ".unit"
        ):
            problems.append(f"{key}: no {lang} text")
    for lang, text in (("uz", uz), ("en", en)):
        if text and CYRILLIC.search(text):
            problems.append(f"{key} [{lang}]: Cyrillic: {text[:90]}")
    if ru and LETTERS.search(ru) and not CYRILLIC.search(ru) and len(LETTERS.findall(ru)) >= 2:
        problems.append(f"{key} [ru]: no Russian in: {ru[:90]}")
    if uz and en and uz == en and len(LETTERS.findall(uz)) >= 2:
        problems.append(f"{key}: Uzbek and English are the same: {uz[:90]}")
    if ru and en and ru == en and len(LETTERS.findall(ru)) >= 2:
        problems.append(f"{key}: Russian and English are the same: {ru[:90]}")
    for lang, text in (("uz", uz), ("ru", ru), ("en", en)):
        hits = foreign_words(text or "", lang)
        hits = [h for h in hits if not CYRILLIC.fullmatch(h)]
        if len(hits) >= 2 or (hits and len((text or "").split()) <= 3):
            problems.append(f"{key} [{lang}]: {', '.join(hits[:6])}: {(text or '')[:90]}")

print(f"{len(keys)} keys")
for line in problems:
    print("  PROBLEM:", line)
print(f"{len(problems)} problems")
sys.exit(1 if problems else 0)
