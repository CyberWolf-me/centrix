"""What the owner said, as intake fields: one model call, then strict checks here.

`extract_intake(text, lang)` turns a transcript ("I want to open a café in Chilanzar, I have
150 million of my own and need a 200 million loan, rent is about 12 million") into the start
form's fields: the business type, region and district codes, own money, loan, average check,
customers a day and monthly rent. The model (the same provider chain as the planner:
compat.providers(), so DeepSeek, then the VoiceLab backups) only reads; this module decides:

- a type or place that is not in our lists is dropped;
- every value must come with `heard`, words copied from the transcript, and those words must
  really be in it; a value without them was not said and is dropped;
- numbers must be positive and plausible for what they are (so'm, customers a day).

Turning spoken words into digits ("bir yuz ellik million" -> 150000000) is reading, not
calculating; nothing is added up or estimated. The confirmation Centrix says (`say`) is built
here from templates, listing only what was filled, in the screen's language.
"""

from __future__ import annotations

import json
import logging
import re
import time

import httpx

from app.agent import compat
from app.market import list_places
from app.rules import load_benchmarks

log = logging.getLogger(__name__)

FIELDS = (
    "type",
    "custom_text",
    "region",
    "district",
    "own",
    "loan",
    "check",
    "customers",
    "rent",
    "startup_cost",
    "no_loan",
)
# Plausible ranges, as said: so'm for money, people for customers.
RANGES = {
    "own": (1_000_000, 100_000_000_000),
    "startup_cost": (1_000_000, 100_000_000_000),
    "loan": (1_000_000, 100_000_000_000),
    "check": (500, 50_000_000),
    "customers": (1, 20_000),
    "rent": (100_000, 10_000_000_000),
}
TIMEOUT_SECONDS = 45.0
MAX_CUSTOM = 80  # characters of a kind of business named in the owner's own words


class ExtractUnavailable(Exception):
    """No model could read the transcript."""


# ---------------------------------------------------------------- the lists the model chooses from


def _types() -> dict[str, dict[str, str]]:
    return {key: dict(t.names) for key, t in load_benchmarks().types.items()}


def _places() -> list[dict]:
    return list_places()


def _districts() -> dict[str, tuple[str, dict]]:
    """district code -> (region code, district)."""
    return {d["code"]: (r["code"], d) for r in _places() for d in r["districts"]}


def _prompt() -> str:
    types = "\n".join(f"{key}: {' / '.join(names.values())}" for key, names in _types().items())
    places = []
    for region in _places():
        names = " / ".join(region[f"name_{lang}"] for lang in ("uz", "ru", "en"))
        places.append(f"region {region['code']}: {names}")
        for d in region["districts"]:
            names = " / ".join(d[f"name_{lang}"] for lang in ("uz", "ru", "en"))
            places.append(f"  district {d['code']}: {names}")
    return (
        "You turn what a small-business owner in Uzbekistan said into form fields. They may "
        "speak Uzbek, Russian or English, or mix them; the transcript may have small errors.\n"
        "Reply with ONE JSON object and nothing else:\n"
        '{"type": F, "custom_text": F, "region": F, "district": F, "own": F, "loan": F, '
        '"check": F, '
        '"customers": F, "rent": F, "startup_cost": F, "no_loan": F}\n'
        'where each F is null or {"value": <value>, "heard": "<the words of the transcript '
        'it is based on, copied exactly>"}.\n'
        "- type: the key from TYPES of the business they want to open.\n"
        "- custom_text: only when the business they want to open is NOT one of TYPES: the "
        "words naming it, as they said them ('private clinic', 'tikuvchilik ustaxonasi', "
        "'свадебный зал'); then type is null.\n"
        "- region, district: codes from PLACES. Tashkent's districts are under region 1726. "
        "If they name a district, give its region too.\n"
        "- own: their own money for the start, in so'm, a whole number.\n"
        "- loan: the loan they want, in so'm.\n"
        "- check: the average purchase of one customer, in so'm.\n"
        "- customers: customers a day.\n"
        "- rent: rent a month, in so'm.\n"
        "- startup_cost: what they say it costs in total to open or start the business, in "
        "so'm ('I need about 300 million to open'). Not their own money, not the loan.\n"
        "- no_loan: value true only when they say they do not want a loan ('I don't want a "
        "loan', 'without a loan', 'kreditsiz', 'kredit olmayman', 'без кредита', 'кредит не "
        "нужен').\n"
        "Rules: only what they actually said. Never guess, estimate, add up or default a value "
        "they did not say; leave it null. Spoken numbers become digits: '150 million', "
        "'150 mln', 'bir yuz ellik million', 'сто пятьдесят миллионов' -> 150000000; "
        "'12 ming' -> 12000. Amounts are in so'm: speech to text often puts a '$' before "
        "English numbers ('$150 million') that the owner never said, so ignore a '$' sign. "
        "Only when they say a currency word (dollars, USD, доллар, euro) is the sum null. "
        "'heard' must be copied word for word from the transcript.\n\n"
        f"TYPES:\n{types}\n\nPLACES:\n" + "\n".join(places)
    )


# ---------------------------------------------------------------- the model


def _content(answer: dict) -> str:
    try:
        return str(answer["choices"][0]["message"].get("content") or "")
    except (KeyError, IndexError, TypeError, AttributeError):
        return ""


def _ask(text: str) -> dict:
    """The model's JSON for the transcript, from the first provider that answers."""
    return ask_json(_prompt(), text)


def ask_json(system: str, text: str, max_tokens: int = 900) -> dict:
    """One JSON object from the first provider of the chain that answers with one.

    Raises ExtractUnavailable when none does. Used for the transcript and for naming a kind
    of business (app.agent.classify).
    """
    messages = [{"role": "system", "content": system}, {"role": "user", "content": text}]
    deadline = time.monotonic() + TIMEOUT_SECONDS
    problems = []
    for provider in compat.providers():
        if not provider.base_url or not provider.api_key:
            continue
        remaining = deadline - time.monotonic()
        if remaining < 2:
            break
        payload = {
            "model": provider.model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": 0,
            **dict(provider.extra),
        }
        headers = {"Authorization": f"Bearer {provider.api_key}"}
        try:
            with compat._client(min(remaining, 30.0)) as http:
                response = http.post(
                    compat._endpoint(provider.base_url), json=payload, headers=headers
                )
        except httpx.HTTPError as exc:
            problems.append(f"{provider.model}: {type(exc).__name__}")
            continue
        if response.status_code != 200:
            problems.append(f"{provider.model}: HTTP {response.status_code}")
            continue
        try:
            found = parse_json(_content(response.json()))
        except ValueError:
            found = None
        if found is not None:
            return found
        problems.append(f"{provider.model}: no JSON")
    raise ExtractUnavailable(compat._scrub("; ".join(problems) or "no model is configured"))


def parse_json(text: str) -> dict | None:
    """The first JSON object in a model's answer (it may wrap it in a code fence)."""
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        value = json.loads(text[start : end + 1])
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


# ---------------------------------------------------------------- the checks


def _plain(text: str) -> str:
    """Lower case, letters and digits only, single spaces: to compare a quote with the text."""
    text = str(text).lower().replace("’", "'").replace("‘", "'").replace("ʻ", "'")
    return " ".join(re.sub(r"[^\w']+", " ", text).replace("'", "").split())


def _number(value) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        return float(value)
    if isinstance(value, str):
        digits = re.sub(r"[\s _,]", "", value)
        try:
            return float(digits)
        except ValueError:
            return None
    return None


def _match_district(value: str) -> str | None:
    """A district named rather than coded: 'Chilanzar', 'Чиланзар', 'Chilonzor tumani'."""
    wanted = _plain(value).split()
    if not wanted:
        return None
    hits = []
    for code, (_, d) in _districts().items():
        for lang in ("uz", "ru", "en", "uzc"):
            name = _plain(d.get(f"name_{lang}") or "").split()
            if name and len(wanted[0]) >= 4 and name[0].startswith(wanted[0][:5]):
                hits.append(code)
                break
    return hits[0] if len(set(hits)) == 1 else None


def check(raw: dict, transcript: str) -> tuple[dict, dict]:
    """The model's answer, kept only where it holds: (fields, heard)."""
    said = _plain(transcript)
    fields: dict = {}
    heard: dict = {}
    for name in FIELDS:
        item = raw.get(name)
        if not isinstance(item, dict):
            continue
        quote = " ".join(str(item.get("heard") or "").split())
        if not quote or not _plain(quote) or _plain(quote) not in said:
            continue  # not said, or not in these words
        value = item.get("value")
        if name == "type":
            value = value if value in _types() else None
        elif name == "custom_text":
            value = " ".join(str(value or "").split())[:MAX_CUSTOM] or None
        elif name == "no_loan":
            value = True if value is True else None
        elif name == "district":
            value = str(value) if value is not None else None
            if value not in _districts():
                value = _match_district(value or quote)
        elif name == "region":
            value = str(value) if value is not None else None
            if value not in {r["code"] for r in _places()}:
                value = None
        else:
            number = _number(value)
            low, high = RANGES[name]
            value = round(number) if number is not None and low <= number <= high else None
        if value is not None:
            fields[name] = value
            heard[name] = quote
    # One of our types wins over words naming another kind.
    if "type" in fields:
        fields.pop("custom_text", None)
        heard.pop("custom_text", None)
    # "No loan" is a loan of nothing, whatever sum the model may have read as one.
    if fields.get("no_loan"):
        fields["loan"] = 0
        heard["loan"] = heard["no_loan"]
    # A district brings its region; a region that disagrees with it gives way.
    if "district" in fields:
        region = _districts()[fields["district"]][0]
        if fields.get("region") != region:
            fields["region"] = region
            heard.setdefault("region", heard["district"])
    return fields, heard


# ---------------------------------------------------------------- what Centrix says back

SAY = {
    "uz": {
        "intro": "Tushundim: {parts}. Biror narsani o‘zgartiramizmi?",
        "own": "o‘zingizda {money}",
        "loan": "{money} kredit",
        "no_loan": "kreditsiz",
        "startup_cost": "ochish uchun {money} kerak",
        "rent": "ijara oyiga {money}",
        "check": "o‘rtacha chek {n} so‘m",
        "customers": "kuniga {n} mijoz",
        "million": "{n} million",
        "none": "Kechirasiz, tushunmadim. Yana bir bor aytib ko‘rasizmi?",
    },
    "ru": {
        "intro": "Понял: {parts}. Что-нибудь поменять?",
        "own": "свои {money}",
        "loan": "кредит {money}",
        "no_loan": "без кредита",
        "startup_cost": "на открытие нужно {money}",
        "rent": "аренда {money} в месяц",
        "check": "средний чек {n} сум",
        "customers": "{n} {clients} в день",
        "million": "{n} {millions}",
        "none": "Простите, не расслышал. Попробуете ещё раз?",
    },
    "en": {
        "intro": "Got it: {parts}. Anything to change?",
        "own": "{money} of your own",
        "loan": "a {money} loan",
        "no_loan": "no loan",
        "startup_cost": "{money} to open",
        "rent": "rent of {money} a month",
        "check": "an average check of {n} so‘m",
        "customers": "{n} customers a day",
        "million": "{n} million",
        "none": "Sorry, I didn’t catch that. Try again?",
    },
}


def _ru_plural(n: float, one: str, few: str, many: str) -> str:
    if n != int(n):
        return few  # 12,5 миллиона
    n = int(n)
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many


def _grouped(n: int) -> str:
    return f"{n:,}".replace(",", "\u00a0")


def _millions(value: int, lang: str) -> str:
    n = value / 1e6
    shown = f"{n:.1f}".rstrip("0").rstrip(".") if n != int(n) else str(int(n))
    if lang != "en":
        shown = shown.replace(".", ",")
    words = SAY[lang]
    return words["million"].format(
        n=shown, millions=_ru_plural(n, "миллион", "миллиона", "миллионов")
    )


def _lower_first(name: str) -> str:
    return name[:1].lower() + name[1:] if len(name) > 1 and name[1:2].islower() else name


def say(fields: dict, lang: str) -> str:
    """Centrix's confirmation, from templates: only what was filled."""
    lang = lang if lang in SAY else "uz"
    words = SAY[lang]
    if not fields:
        return words["none"]
    parts = []
    if "type" in fields:
        parts.append(_lower_first(_types()[fields["type"]][lang]))
    elif "custom_text" in fields:
        parts.append(fields["custom_text"])
    if "district" in fields:
        parts.append(_districts()[fields["district"]][1][f"name_{lang}"])
    elif "region" in fields:
        region = next(r for r in _places() if r["code"] == fields["region"])
        parts.append(region[f"name_{lang}"])
    if "startup_cost" in fields:
        parts.append(words["startup_cost"].format(money=_millions(fields["startup_cost"], lang)))
    for name in ("own", "loan", "rent"):
        if name == "loan" and fields.get("no_loan"):
            parts.append(words["no_loan"])
        elif name in fields:
            parts.append(words[name].format(money=_millions(fields[name], lang)))
    if "check" in fields:
        parts.append(words["check"].format(n=_grouped(fields["check"])))
    if "customers" in fields:
        n = fields["customers"]
        clients = _ru_plural(n, "клиент", "клиента", "клиентов")
        parts.append(words["customers"].format(n=n, clients=clients))
    return words["intro"].format(parts=", ".join(parts))


def clean_transcript(text: str) -> str:
    """Single spaces, and no '$' before a number: English speech to text writes "$150 million"
    for "150 million", and sums here are so'm."""
    return " ".join(re.sub(r"\$\s?(?=\d)", "", str(text)).split())


def extract_intake(text: str, lang: str) -> dict:
    """{fields, heard, say} for a transcript. Raises ExtractUnavailable without a model."""
    text = clean_transcript(text)
    if not text:
        return {"fields": {}, "heard": {}, "say": say({}, lang)}
    fields, heard = check(_ask(text), text)
    log.info("intake by voice: %d chars heard, fields %s", len(text), sorted(fields))
    return {"fields": fields, "heard": heard, "say": say(fields, lang)}
