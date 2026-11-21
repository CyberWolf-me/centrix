"""A kind of business the owner named in their own words ("private clinic"), as a profile.

`classify_business(text, lang)` makes ONE model call through the provider chain
(compat.providers(): DeepSeek, then the VoiceLab backups) and checks the answer here:

- names in Uzbek, Russian and English; an activity for the tax rules (catering, trade or
  services);
- map categories of competitors and of places that bring customers, only from the 39 the map
  data has (an empty list is fine: then no competitor can be counted);
- up to three short notes the owner should check (a licence, a permit), never a figure: a note
  with a digit is dropped;
- the closest of our twelve types, for nothing numeric, and `same` when it IS one of them.

The model never gives a figure here. Harmful or illegal businesses, and text that names no
business, are turned away with a friendly line. Answers are cached by the normalised text.
"""

from __future__ import annotations

import logging
import re
import threading
from collections import OrderedDict

from pydantic import ValidationError

from app.agent import extract
from app.lang import pick
from app.market.site import category_name
from app.rules import load_benchmarks
from app.rules.profile import CATEGORIES, CustomType

log = logging.getLogger(__name__)

MIN_CHARS, MAX_CHARS = 2, 120
CACHE_SIZE = 256
_cache: OrderedDict[str, dict] = OrderedDict()
_lock = threading.Lock()

# A backstop for what the model should already turn away.
_HARMFUL = re.compile(
    r"narko|наркот|cocaine|heroin|кокаин|героин|marijuana|cannabis|марихуан|"
    r"\bweapons?\b|\bguns?\b|оружи|\bqurol|casino|казино|kazino|qimor|\bgambling|"
    r"prostitu|проститу|fohish|escort|эскорт|\bporn|порн|counterfeit|контрафакт|"
    r"\bbomb|бомб|explosive|взрывч",
    re.IGNORECASE,
)

SAY = {
    "custom": (
        "{name} — tushundim. Atrofingizda raqobatchi deb sanayman: {kinds}.",
        "{name} — понял. Конкурентами посчитаю места рядом: {kinds}.",
        "{name}, got it. I'll count these nearby as competitors: {kinds}.",
    ),
    "custom_no_map": (
        (
            "{name} — tushundim. Bu turdagi biznes uchun ochiq xaritada raqobatchilarni sanab "
            "bo‘lmaydi: hududni va atrofdagi aholini ko‘rsataman."
        ),
        (
            "{name} — понял. Конкурентов для такого бизнеса на открытой карте не посчитать: покажу "
            "район и жителей вокруг."
        ),
        (
            "{name}, got it. I can't count competitors for this kind of business on the open map, "
            "so I'll show the area and the people living there."
        ),
    ),
    "note": ("Eslatma: {note}", "Важно: {note}", "Note: {note}"),
    "same": (
        "{name} — bu men biladigan turlardan biri, o‘shani tanladim.",
        "{name} — это один из видов, которые я знаю: выбрал его.",
        "{name} is one of the kinds I know: I've picked it.",
    ),
    "harmful": (
        "Bunday biznesni rejalashtirishda yordam bera olmayman. Boshqa g‘oyangiz bormi?",
        "С таким бизнесом я помочь не могу. Может, есть другая идея?",
        "I can't help plan that kind of business. Is there another one you have in mind?",
    ),
    "nonsense": (
        (
            "Qanday biznes ekanini tushunmadim. Bir-ikki so‘z bilan yozing, masalan, «xususiy "
            "klinika» yoki «tikuvchilik ustaxonasi»."
        ),
        (
            "Не совсем понял, что это за бизнес. Напишите парой слов, например «частная клиника» "
            "или «ателье»."
        ),
        (
            "I didn't quite get what business that is. Try a few words, like “private clinic” or "
            "“tailoring workshop”."
        ),
    ),
}


class ClassifyUnavailable(Exception):
    """No model could answer."""


def normal_text(text: str) -> str:
    """Lower case, single spaces, no punctuation at the ends: the cache key."""
    text = " ".join(str(text or "").split()).lower()
    return text.strip(" .,!?;:-—«»\"'“”")


def _prompt() -> str:
    types = "\n".join(
        f"{key}: {' / '.join(t.names.values())} (activity {t.activity})"
        for key, t in load_benchmarks().types.items()
    )
    cats = "\n".join(
        f"{key}: {' / '.join(category_name(key, lang) for lang in ('en', 'ru', 'uz'))}"
        for key in sorted(CATEGORIES)
    )
    return (
        "A small-business owner in Uzbekistan typed what business they want to open, in "
        "Uzbek, Russian or English. Describe that kind of business for a planning tool. Reply "
        "with ONE JSON object and nothing else:\n"
        '{"reject": null, "same": null, "names": {"uz": "...", "ru": "...", "en": "..."}, '
        '"activity": "...", "competitors": [...], "complements": [...], '
        '"notes": [{"uz": "...", "ru": "...", "en": "..."}], "closest": null}\n'
        '- reject: "harmful" for anything illegal in Uzbekistan or harmful (drugs, weapons, '
        'gambling, sex work, fraud, counterfeit goods); "nonsense" when the text names no '
        "business; otherwise null. When reject is set, the other fields may be null.\n"
        "- same: the key from TYPES when the text means exactly one of those types; else null.\n"
        "- names: a short name of the business, as a person would say it, in Uzbek (Latin "
        "script), Russian and English, starting with a capital letter.\n"
        "- activity: catering (food and drink served), trade (selling goods) or services.\n"
        "- competitors: keys from CATEGORIES of places that sell the same thing or serve the "
        "same need, most similar first. Only real matches: an empty list is right when no "
        "category fits (a wedding hall has none).\n"
        "- complements: keys from CATEGORIES of places that bring this business its "
        "customers. Never the same key as a competitor. May be empty.\n"
        "- notes: 0 to 3 short facts an owner opening this business in Uzbekistan should "
        "check, such as a licence or permit it needs, each one sentence in all three "
        "languages. No numbers, prices, percentages or dates. Only what you are sure of.\n"
        "- closest: the key from TYPES most similar to this business, or null.\n\n"
        f"TYPES:\n{types}\n\nCATEGORIES:\n{cats}"
    )


def _say(key: str, lang: str, **params) -> str:
    return pick(lang, *SAY[key]).format(**params)


def _reject(reason: str) -> dict:
    return {
        "ok": False,
        "reason": reason,
        "say": {lang: _say(reason, lang) for lang in ("uz", "ru", "en")},
    }


def _kinds(keys: list[str], lang: str) -> str:
    return ", ".join(category_name(key, lang) for key in keys)


def _lower_first(text: str) -> str:
    """'A licence is...' -> 'a licence is...'; an acronym ('IT ...') stays."""
    return text[:1].lower() + text[1:] if text[1:2].islower() or text[1:2] == " " else text


def check(raw: dict, text: str) -> dict:
    """The model's answer as a profile, kept only where it holds."""
    reject = raw.get("reject")
    if reject in ("harmful", "illegal"):
        return _reject("harmful")
    if reject == "nonsense":
        return _reject("nonsense")
    types = load_benchmarks().types
    same = raw.get("same")
    if isinstance(same, str) and same in types:
        names = dict(types[same].names)
        return {
            "ok": True,
            "same": same,
            "say": {lang: _say("same", lang, name=names[lang]) for lang in ("uz", "ru", "en")},
        }
    closest = raw.get("closest") if raw.get("closest") in types else None
    activity = raw.get("activity")
    if activity not in ("catering", "trade", "services"):
        activity = types[closest].activity if closest else "services"
        if activity not in ("catering", "trade", "services"):
            activity = "services"
    names = raw.get("names") if isinstance(raw.get("names"), dict) else {}
    try:
        kind = CustomType.model_validate(
            {
                "text": " ".join(text.split())[:MAX_CHARS],
                "names": {k: v for k, v in names.items() if isinstance(v, str)} or {"uz": text},
                "activity": activity,
                "competitors": raw.get("competitors"),
                "complements": raw.get("complements"),
                "notes": raw.get("notes"),
                "closest": closest,
            }
        )
    except ValidationError:
        return _reject("nonsense")
    say = {}
    for lang in ("uz", "ru", "en"):
        name = kind.names[lang]
        line = (
            _say("custom", lang, name=name, kinds=_kinds(kind.competitors, lang))
            if kind.competitors
            else _say("custom_no_map", lang, name=name)
        )
        if kind.notes:
            line += " " + _say("note", lang, note=_lower_first(kind.notes[0][lang]))
        say[lang] = line
    return {"ok": True, "same": None, "profile": kind.model_dump(mode="json"), "say": say}


def classify_business(text: str, lang: str = "uz") -> dict:
    """{ok, profile | same | reason, say{uz,ru,en}}. Raises ClassifyUnavailable without a model."""
    key = normal_text(text)
    if len(key) < MIN_CHARS or len(key) > MAX_CHARS or not re.search(r"[^\W\d_]", key):
        return _reject("nonsense")
    if _HARMFUL.search(key):
        return _reject("harmful")
    with _lock:
        if key in _cache:
            _cache.move_to_end(key)
            return _cache[key]
    try:
        raw = extract.ask_json(_prompt(), text.strip(), max_tokens=700)
    except extract.ExtractUnavailable as error:
        raise ClassifyUnavailable(str(error)) from None
    out = check(raw, text.strip())
    log.info(
        "classified a business: ok=%s competitors=%s",
        out["ok"],
        (out.get("profile") or {}).get("competitors"),
    )
    with _lock:
        _cache[key] = out
        while len(_cache) > CACHE_SIZE:
            _cache.popitem(last=False)
    return out
