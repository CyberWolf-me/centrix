"""Words of another language on a screen that is in Uzbek, Russian or English.

`foreign(text, lang)` returns the lines of `text` that hold words of one of the other two
languages, with the words found. It looks for each language's everyday words (and, for the
alphabet, any Cyrillic word outside Russian), so a company's or a product's name in Latin
letters passes everywhere. Used by the walks (walk_money.py, walk.py) and by check_locales.py.
"""

import re

CYRILLIC = re.compile(r"[Ѐ-ӿ]{2,}")
NAMED = re.compile(r"[«“][^«»“”]{1,80}[»”]")
SITE = re.compile(r"[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.(?:uz|ru|com|org|net|media|app|io)[^\s,;)]*")
WORD = re.compile(r"[A-Za-zЀ-ӿ][A-Za-zЀ-ӿ'‘’ʻ`-]*")

# Everyday words that belong to one language only (none of them is a word of the other two).
ENGLISH = set(
    [
        "the",
        "and",
        "your",
        "you",
        "for",
        "with",
        "from",
        "this",
        "that",
        "these",
        "those",
        "are",
        "was",
        "were",
        "have",
        "has",
        "not",
        "but",
        "all",
        "any",
        "can",
        "will",
        "would",
        "should",
        "what",
        "when",
        "where",
        "which",
        "who",
        "how",
        "than",
        "then",
        "them",
        "they",
        "their",
        "there",
        "here",
        "been",
        "being",
        "into",
        "over",
        "under",
        "about",
        "after",
        "before",
        "between",
        "during",
        "each",
        "every",
        "more",
        "most",
        "other",
        "some",
        "such",
        "only",
        "own",
        "same",
        "too",
        "very",
        "just",
        "now",
        "new",
        "open",
        "close",
        "closed",
        "add",
        "save",
        "cancel",
        "next",
        "back",
        "done",
        "yes",
        "month",
        "months",
        "year",
        "years",
        "day",
        "days",
        "week",
        "today",
        "tomorrow",
        "yesterday",
        "money",
        "income",
        "spending",
        "spent",
        "paid",
        "pay",
        "payment",
        "payments",
        "balance",
        "total",
        "amount",
        "rate",
        "tax",
        "taxes",
        "loan",
        "loans",
        "deposit",
        "deposits",
        "card",
        "bank",
        "account",
        "statement",
        "review",
        "proposal",
        "proposals",
        "suggestion",
        "suggestions",
        "source",
        "sources",
        "search",
        "read",
        "reading",
        "sorted",
        "sort",
        "count",
        "counted",
        "free",
        "ready",
        "waiting",
        "failed",
        "loading",
        "error",
        "left",
        "per",
        "first",
        "last",
        "best",
        "highest",
        "lowest",
        "could",
        "look",
        "looked",
        "found",
        "nothing",
        "something",
        "business",
        "personal",
        "salary",
        "rent",
        "profit",
        "loss",
        "cash",
        "debt",
        "debts",
        "owed",
        "remind",
        "reminder",
        "due",
        "overdue",
        "ask",
        "asked",
        "answer",
        "question",
        "show",
        "hide",
        "all",
        "see",
        "view",
        "details",
        "edit",
        "delete",
        "remove",
        "change",
        "changed",
        "keep",
        "kept",
        "put",
        "take",
        "taken",
        "my",
        "our",
        "its",
        "his",
        "her",
        "out",
        "off",
        "on",
        "in",
        "of",
        "to",
        "is",
        "it",
        "as",
        "at",
        "by",
        "or",
        "if",
        "up",
        "do",
        "does",
        "did",
        "got",
        "get",
    ]
)
UZBEK = set(
    [
        "va",
        "yoki",
        "uchun",
        "bilan",
        "ham",
        "emas",
        "bu",
        "shu",
        "men",
        "siz",
        "sizning",
        "mening",
        "biz",
        "ular",
        "qanday",
        "qancha",
        "nima",
        "nega",
        "qachon",
        "qayerda",
        "kerak",
        "mumkin",
        "bor",
        "yoq",
        "yo'q",
        "ha",
        "oy",
        "oyiga",
        "oylik",
        "yil",
        "yillik",
        "kun",
        "kunlik",
        "hafta",
        "bugun",
        "ertaga",
        "kecha",
        "pul",
        "daromad",
        "xarajat",
        "sarf",
        "sarflandi",
        "to'lov",
        "to'lash",
        "qoldiq",
        "jami",
        "summa",
        "stavka",
        "soliq",
        "soliqlar",
        "kredit",
        "kreditlar",
        "omonat",
        "omonatlar",
        "karta",
        "hisob",
        "ko'chirma",
        "tahlil",
        "taklif",
        "takliflar",
        "manba",
        "manbalar",
        "qidiruv",
        "o'qish",
        "saralash",
        "hisoblash",
        "tayyor",
        "kutilmoqda",
        "xato",
        "qoldi",
        "birinchi",
        "oxirgi",
        "eng",
        "yuqori",
        "past",
        "topildi",
        "hech",
        "narsa",
        "biznes",
        "shaxsiy",
        "foyda",
        "zarar",
        "naqd",
        "qarz",
        "qarzlar",
        "eslatma",
        "muddat",
        "so'rash",
        "savol",
        "javob",
        "ko'rsatish",
        "yashirish",
        "hammasi",
        "tahrirlash",
        "o'chirish",
        "o'zgartirish",
        "saqlash",
        "bekor",
        "qilish",
        "orqaga",
        "keyingi",
        "tugadi",
        "yangi",
        "ochish",
        "yopish",
        "qo'shish",
        "dan",
        "ga",
        "ni",
        "ning",
        "da",
        "ta",
        "bo'yicha",
        "haqida",
        "kabi",
        "yana",
        "faqat",
        "juda",
        "endi",
        "hozir",
        "keyin",
        "oldin",
        "har",
        "bir",
        "ikki",
        "uch",
    ]
)
# Words the lists share with names and codes that appear in every language.
EVERYWHERE = {
    "ok",
    "id",
    "pdf",
    "uzs",
    "usd",
    "ai",
    "sms",
    "pin",
    "qr",
    "vat",
    "ta",
    "da",
    "ha",
    "bor",
    "kun",
    "oy",
    "pul",
    "bank",
    "biznes",
}
APOSTROPHES = str.maketrans({"‘": "'", "’": "'", "ʻ": "'", "`": "'"})


def words(text: str) -> list[str]:
    return [w.translate(APOSTROPHES).lower().strip("'-") for w in WORD.findall(text)]


def foreign_words(line: str, lang: str) -> list[str]:
    """The words in `line` that are not of `lang`."""
    found: list[str] = []
    if lang != "ru":
        found += CYRILLIC.findall(line)
    # A name in quotes is a name: its words are not read as a language (its alphabet is, above).
    # ... and so is a site's address (soliq.uz, review.uz).
    for word in words(SITE.sub(" ", NAMED.sub(" ", line))):
        if word in EVERYWHERE or len(word) < 2:
            continue
        if (
            lang != "en"
            and word in ENGLISH
            and word not in UZBEK
            or lang != "uz"
            and word in UZBEK
            and word not in ENGLISH
        ):
            found.append(word)
    return found


def foreign(text: str, lang: str, least: int = 1) -> list[tuple[str, list[str]]]:
    """(line, words) for each line of `text` with at least `least` words of another language."""
    out = []
    seen = set()
    for line in text.splitlines():
        line = line.strip()
        if not line or line in seen:
            continue
        seen.add(line)
        hits = foreign_words(line, lang)
        if len(hits) >= least:
            out.append((line, hits))
    return out


# What stays in its own words in every language, and is marked so in the page itself: a
# bank's page as the browser window shows it, a name (translate="no"), a passage in a named
# language (lang), and what the person typed.
QUOTED = '[data-window="browser"], [translate="no"], body [lang], input, textarea'
READ_SCREEN = """(sel) => {
  const els = [...document.querySelectorAll(sel)]
  const was = els.map((el) => el.style.display)
  els.forEach((el) => (el.style.display = 'none'))
  const text = document.body.innerText
  els.forEach((el, i) => (el.style.display = was[i]))
  return text
}"""


def on_screen(page, lang: str) -> list[tuple[str, list[str]]]:
    """(line, words) for each line now on the page that holds words of another language."""
    return foreign(page.evaluate(READ_SCREEN, QUOTED), lang)
