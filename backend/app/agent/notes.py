"""What the AI runner and a replay say while they work, and which sections still lack a text.

The opening sentence of a plan run per language, the activity lines shown for each
tool call, and the completeness check that every runner applies before it finishes.
"""

from __future__ import annotations

from app.agent.tools import ToolContext
from app.lang import pick
from app.plan.skeleton import SECTION_IDS
from app.services import businesses, plans

_KICKOFF = {
    "uz": (
        "Bu biznes uchun biznes-rejaning matnini o'zbek tilida (lotin yozuvida) yozing.",
        "Uzbek (Latin script)",
    ),
    "ru": ("Напишите текст бизнес-плана для этого бизнеса на русском языке.", "Russian"),
    "en": (
        (
            "Write the text of the business plan for this business in English. Write figures "
            "the way the English tables of the plan do: thousands separated by spaces and a "
            "decimal point (7 846 571 UZS, 7.85 mln UZS, 5.28 bn UZS, 24.5%). Use UZS for the "
            "currency, never so'm or sum."
        ),
        "English",
    ),
}

_NOTES = {
    "search": ("Qidiryapman: {text}", "Ищу: {text}", "Searching: {text}"),
    "read": ("O'qiyapman: {text}", "Читаю: {text}", "Reading: {text}"),
    "get_plan": (
        "Hisob-kitob natijalarini o'qiyapman",
        "Читаю результаты расчётов",
        "Reading the results of the calculations",
    ),
    "get_benchmarks": (
        "Taxminiy ko'rsatkichlarni ko'ryapman",
        "Смотрю ориентировочные показатели",
        "Looking at typical figures for this kind of business",
    ),
    "update_assumptions": ("Qayta hisoblayapman", "Пересчитываю", "Recalculating"),
    "set_figure_from_fact": (
        "Topilgan raqamni hisob-kitobga qo'yyapman",
        "Ставлю найденную цифру в расчёт",
        "Putting the figure I found into the numbers",
    ),
    "compare_tax_regimes": (
        "Soliq rejimlarini solishtiryapman",
        "Сравниваю налоговые режимы",
        "Comparing the tax regimes",
    ),
    "what_if_loan": (
        "Kredit to'lovini hisoblayapman",
        "Считаю платёж по кредиту",
        "Working out the loan payment",
    ),
    "record_fact": (
        "Manbani yozib qo'ydim: {text}",
        "Записываю источник: {text}",
        "Noted the source: {text}",
    ),
    "save_section": (
        "Bo'limni saqlayapman: {text}",
        "Сохраняю раздел: {text}",
        "Saving a section: {text}",
    ),
    "rejected": (
        "Tekshiruv {n} ta raqamni qabul qilmadi, tuzatyapman",
        "Проверка отклонила цифр: {n}, исправляю",
        "The check did not accept some figures ({n}): fixing them",
    ),
    "review": (
        "Reja mustaqil tekshiruvdan o'tyapti",
        "План проходит независимую проверку",
        "The plan is going through an independent review",
    ),
    "revise": (
        "Tekshiruvchi izohlari bo'yicha tuzatyapman",
        "Исправляю по замечаниям проверяющего",
        "Fixing what the reviewer pointed out",
    ),
    "missing": (
        "Yozilmagan bo'limlarni to'ldiryapman",
        "Дописываю недостающие разделы",
        "Writing the sections that are still missing",
    ),
}


def _note(lang: str, key: str, **params) -> str:
    return pick(lang, *_NOTES[key]).format(**params)


def _missing_sections(ctx: ToolContext) -> list[str]:
    plan = plans.plan_view(ctx.db, ctx.business, ctx.lang)
    has_loan = businesses.view(ctx.db, ctx.business)["inputs"]["assumptions"]["loan"] is not None
    wanted = [s for s in SECTION_IDS if s != "appendix" and (s != "loan" or has_loan)]
    fresh = {s["id"] for s in plan["sections"] if s["narrative"] and not s["narrative"]["stale"]}
    return [s for s in wanted if s not in fresh]
