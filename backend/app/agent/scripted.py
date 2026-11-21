"""The example runner: fills the plan with no AI.

It goes through the same tools as the AI (get_plan, save_section) and so through
the same number checker, but the sentences are fixed templates filled with
calculator results. It exists so the product works before an API key is set,
and as a fallback if the AI service is unreachable during a demo.
"""

from __future__ import annotations

import logging
import time

from app.agent import narrate
from app.agent.runs import RunLog
from app.agent.tools import ToolContext, call_tool
from app.config import get_settings
from app.lang import pick
from app.plan import fmt
from app.plan.i18n import tr
from app.rules.profile import profile_of
from app.services import businesses
from app.services.site import site_analysis

log_ = logging.getLogger(__name__)

# (uz, ru, en) sentence templates per section.
_TEXT = {
    "summary.loan": (
        (
            "{type} loyihasi uchun jami {startup} kerak: shundan {own} — o'z mablag'i, {loan} — bank "
            "krediti ({term} oyga, yillik {rate}). Kutilgan holatda biznes oyiga {profit} foyda "
            "keltiradi, oylik kredit to'lovi esa {payment}."
        ),
        (
            "На проект «{type}» требуется {startup}: из них {own} — собственные средства, {loan} — "
            "банковский кредит (на {term} мес., {rate} годовых). В ожидаемом сценарии бизнес приносит "
            "{profit} прибыли в месяц при ежемесячном платеже по кредиту {payment}."
        ),
        (
            "The {type} project needs {startup} in total: {own} of the owner's own money and a "
            "bank loan of {loan} ({term} months at {rate} a year). In the expected scenario the "
            "business makes {profit} of profit a month, and the monthly loan payment is {payment}."
        ),
    ),
    "summary.no_loan": (
        (
            "{type} loyihasi kredit jalb qilmasdan rejalashtirilgan. Kutilgan holatda biznes oyiga "
            "{profit} foyda keltiradi."
        ),
        (
            "Проект «{type}» запланирован без кредита. В ожидаемом сценарии бизнес приносит {profit} "
            "прибыли в месяц."
        ),
        (
            "The {type} project is planned without a loan. In the expected scenario the business "
            "makes {profit} of profit a month."
        ),
    ),
    "business": (
        (
            "Biznes {form} shaklida yuritiladi. Hisob-kitoblar o'rtacha chek {check} va oyiga {days} "
            "ish kuni asosida qilingan."
        ),
        (
            "Форма ведения бизнеса — {form}. Расчёты основаны на среднем чеке {check} и {days} "
            "рабочих днях в месяц."
        ),
        (
            "Legal form: {form}. The calculations assume an average bill of {check} and {days} "
            "working days a month."
        ),
    ),
    "market": (
        (
            "Bozor bo'yicha hozircha faqat taxminiy ko'rsatkichlar bor: Toshkentda shu turdagi "
            "biznesga kuniga {low}–{high} mijoz keladi. Aniq xulosa uchun o'z tumaningizdagi "
            "raqobatchilarni sanab chiqing."
        ),
        (
            "По рынку пока есть только ориентировочные показатели: в такой бизнес в Ташкенте "
            "приходит {low}–{high} клиентов в день. Для точного вывода посчитайте конкурентов в "
            "своём районе."
        ),
        (
            "For the market there are only rough benchmarks so far: a business of this kind in "
            "Tashkent gets {low}–{high} customers a day. For a firm conclusion, count the "
            "competitors in your own district."
        ),
    ),
    "market.rough": (
        (
            "Bu turdagi biznes uchun o'lchangan ko'rsatkichlar yo'q: Centrix biladigan o'xshash "
            "bizneslarning taxminiy o'rtachasi — kuniga {low}–{high} mijoz. Aniq xulosa uchun "
            "o'z raqamlaringiz va tumaningizdagi raqobatchilarni tekshiring."
        ),
        (
            "Измеренных показателей для такого бизнеса нет: грубая оценка — среднее по похожим "
            "видам бизнеса, которые знает Centrix, — {low}–{high} клиентов в день. Для точного "
            "вывода проверьте свои цифры и конкурентов в своём районе."
        ),
        (
            "There are no measured figures for this kind of business: a rough average of "
            "similar businesses Centrix knows is {low}–{high} customers a day. For a firm "
            "conclusion, check your own figures and the competitors in your district."
        ),
    ),
    "sales": (
        (
            "Kutilgan holatda kuniga {n} mijoz keladi va oylik tushum {sales} bo'ladi. Yomon holatda "
            "oylik tushum {bad}, yaxshi holatda {good}."
        ),
        (
            "В ожидаемом сценарии приходит {n} клиентов в день, выручка — {sales} в месяц. В плохом "
            "сценарии выручка {bad} в месяц, в хорошем — {good}."
        ),
        (
            "In the expected scenario {n} customers come a day and monthly sales are {sales}. In "
            "the bad scenario monthly sales are {bad}, in the good one {good}."
        ),
    ),
    "operations": (
        (
            "Har oylik doimiy xarajatlar: ijara {rent} va boshqa xarajatlar {other}. Mahsulot "
            "tannarxi tushumning {cogs} qismini tashkil qiladi."
        ),
        (
            "Постоянные расходы в месяц: аренда {rent} и прочие расходы {other}. Себестоимость "
            "составляет {cogs} выручки."
        ),
        (
            "Fixed costs each month: rent of {rent} and other costs of {other}. The cost of goods "
            "is {cogs} of sales."
        ),
    ),
    "staff": (
        "Biznesda {n} nafar xodim ishlaydi, oylik ish haqi fondi {payroll}.",
        "В бизнесе работает сотрудников: {n}; фонд оплаты труда — {payroll} в месяц.",
        "Employees: {n}; the monthly payroll is {payroll}.",
    ),
    "startup": (
        (
            "Boshlang'ich xarajatlar {total}. Shundan {own} o'z mablag'i hisobidan, {loan} kredit "
            "hisobidan qoplanadi."
        ),
        (
            "Стартовые затраты — {total}. Из них {own} покрываются собственными средствами, {loan} — "
            "кредитом."
        ),
        (
            "Start-up costs are {total}. Of this, {own} comes from the owner's own money and "
            "{loan} from the loan."
        ),
    ),
    "startup.gap": (
        (
            "Boshlash uchun {total} kerak. O'z mablag'i {own}, shuning uchun {gap} yetishmaydi. "
            "Bu summani qarzga olish mumkin: {banks}. Rejadagi foyda kreditsiz hisoblangan."
        ),
        (
            "Для старта нужно {total}. Собственных средств {own}, поэтому не хватает {gap}. "
            "Эту сумму можно взять в кредит: {banks}. Прибыль в плане посчитана без кредита."
        ),
        (
            "Starting needs {total}. The owner has {own}, so {gap} is missing. That amount can be "
            "borrowed: {banks}. The profit in this plan is without a loan."
        ),
    ),
    "startup.gap_no_banks": (
        ("Boshlash uchun {total} kerak. O'z mablag'i {own}, shuning uchun {gap} yetishmaydi."),
        ("Для старта нужно {total}. Собственных средств {own}, поэтому не хватает {gap}."),
        ("Starting needs {total}. The owner has {own}, so {gap} is missing."),
    ),
    "startup.enough": (
        "Boshlash uchun {total} kerak, o'z mablag'i {own}: kredit kerak emas.",
        "Для старта нужно {total}, собственных средств {own}: кредит не нужен.",
        "Starting needs {total} and the owner has {own}: no loan is needed.",
    ),
    "loan.gap": (
        (
            "Kredit rejalashtirilmagan. Yetishmayotgan {gap}ni {banks} berishi mumkin; bu "
            "tadbirkorning tanlovi."
        ),
        ("Кредит не планируется. Недостающие {gap} могут дать {banks}; это выбор владельца."),
        (
            "No loan is planned. The missing {gap} could come from {banks}; that is the owner's "
            "choice."
        ),
    ),
    "finance.loan": (
        "Zararsizlik nuqtasi — kuniga {be} mijoz, kredit to'lovi bilan birga {be_loan}. {after}",
        (
            "Точка безубыточности — {be} клиентов в день, с учётом платежа по кредиту — {be_loan}. "
            "{after}"
        ),
        "The break-even point is {be} customers a day, or {be_loan} with the loan payment. {after}",
    ),
    "finance.no_loan": (
        "Zararsizlik nuqtasi — kuniga {be} mijoz. Kutilgan holatda oylik foyda {profit}.",
        (
            "Точка безубыточности — {be} клиентов в день. В ожидаемом сценарии прибыль — {profit} "
            "в месяц."
        ),
        (
            "The break-even point is {be} customers a day. In the expected scenario the monthly "
            "profit is {profit}."
        ),
    ),
    "left": (
        "Kutilgan holatda kredit to'lovidan keyin oyiga {amount} qoladi.",
        "В ожидаемом сценарии после платежа по кредиту остаётся {amount} в месяц.",
        "In the expected scenario {amount} a month is left after the loan payment.",
    ),
    "short": (
        "Kutilgan holatda kredit to'lovi uchun oyiga {amount} yetishmaydi.",
        "В ожидаемом сценарии на платёж по кредиту не хватает {amount} в месяц.",
        "In the expected scenario the business is {amount} a month short of the loan payment.",
    ),
    "taxes": (
        "{form} uchun eng arzon soliq rejimi — {regime}: yiliga {total}.",
        "Для формы «{form}» самый дешёвый налоговый режим — «{regime}»: {total} в год.",
        "The cheapest tax regime for {form} is {regime}: {total} a year.",
    ),
    "loan": (
        (
            "Kredit {amount}, {term} oyga, yillik {rate}. Oylik to'lov {payment}, butun muddat uchun "
            "foiz to'lovi {interest}."
        ),
        (
            "Кредит {amount} на {term} мес. под {rate} годовых. Ежемесячный платёж — {payment}, "
            "проценты за весь срок — {interest}."
        ),
        (
            "A loan of {amount} for {term} months at {rate} a year. The monthly payment is "
            "{payment}; the interest over the whole term is {interest}."
        ),
    ),
    "risks.left": (
        (
            "Asosiy xatar — mijozlar kutilganidan kam bo'lishi. Yomon holatda (kuniga {n} mijoz) "
            "kredit to'lovidan keyin oyiga {amount} qoladi."
        ),
        (
            "Главный риск — клиентов окажется меньше, чем ожидается. В плохом сценарии ({n} клиентов "
            "в день) после платежа по кредиту остаётся {amount} в месяц."
        ),
        (
            "The main risk is fewer customers than expected. In the bad scenario ({n} customers a "
            "day) {amount} a month is left after the loan payment."
        ),
    ),
    "risks.short": (
        (
            "Asosiy xatar — mijozlar kutilganidan kam bo'lishi. Yomon holatda (kuniga {n} mijoz) "
            "oyiga {amount} yetishmaydi."
        ),
        (
            "Главный риск — клиентов окажется меньше, чем ожидается. В плохом сценарии ({n} клиентов "
            "в день) не хватает {amount} в месяц."
        ),
        (
            "The main risk is fewer customers than expected. In the bad scenario ({n} customers a "
            "day) the business is {amount} a month short."
        ),
    ),
    "market.stats": (
        "Statistika agentligining rasmiy ma'lumotlari (stat.uz), {place}:",
        "Официальные данные Агентства статистики (stat.uz), {place}:",
        "Official data of the Statistics Agency (stat.uz), {place}:",
    ),
    "note.market": (
        "Tuman statistikasi va shu turdagi bizneslarning odatiy ko'rsatkichlariga tayanaman.",
        "Опираюсь на статистику района и типичные показатели такого бизнеса.",
        "I'm working from the district's statistics and typical figures for this kind of business.",
    ),
    "note.read": (
        "Hisob-kitob natijalari o'qildi.",
        "Результаты расчётов прочитаны.",
        "I've read the results of the calculations.",
    ),
    "site.ok": (
        "Joyingiz atrofini xaritada ko'ryapman. {headline}.",
        "Смотрю на карте, что вокруг вашего места. {headline}.",
        "I'm looking at the map around your spot. {headline}.",
    ),
    "site.no_point": (
        "Aniq joyingiz xaritada hali belgilanmagan: tuman ma'lumotlaridan foydalanaman.",
        "Точное место на карте ещё не отмечено: беру данные по району.",
        "Your exact spot isn't marked on the map yet: I'll use the district's figures.",
    ),
    "note.saved": (
        "«{title}» bo'limi yozildi.",
        "Раздел «{title}» написан.",
        "Wrote the “{title}” section.",
    ),
    "note.checked": (
        "{n} ta raqam hisob-kitoblar bilan solishtirildi.",
        "С расчётами сверено цифр: {n}.",
        "Checked {n} figures against the calculations.",
    ),
    "done": (
        "Reja tayyor: har bir raqam hisob-kitoblardan olingan.",
        "План готов: каждая цифра взята из расчётов.",
        "The plan is ready: every figure comes from the calculations.",
    ),
}


def _t(lang: str, key: str, **params) -> str:
    return pick(lang, *_TEXT[key]).format(**params)


def _rates(product: dict, lang: str) -> str:
    """A bank product's yearly rate, or its range: "19%–23%"."""
    low, high = product["rate_min"], product["rate_max"]
    if high in (None, low):
        return fmt.rate(low, lang)
    return f"{fmt.rate(low, lang)}–{fmt.rate(high, lang)}"


def section_texts(view: dict, lang: str) -> dict[str, str]:
    """One or two plain sentences per section, built only from calculator results."""
    a = view["inputs"]["assumptions"]
    model = view["results"]["model"]
    scenarios = {s["name"]: s for s in model["scenarios"]}
    expected, bad, good = scenarios["expected"], scenarios["bad"], scenarios["good"]
    funding = model["funding"]
    loan = a["loan"]
    form = a["legal_form"]
    profile = profile_of(view["business"])
    key = view["business"]["business_type"]
    type_name = profile.names.get(lang, profile.names["uz"]) if profile else key
    if lang == "en":
        type_name = type_name[:1].lower() + type_name[1:]  # "The cafe project"

    def money(value: float) -> str:
        return fmt.money(abs(value), lang)

    def left_or_short(prefix: str, amount: float, **params) -> str:
        return _t(
            lang, f"{prefix}{'left' if amount >= 0 else 'short'}", amount=money(amount), **params
        )

    out: dict[str, str] = {}
    if loan:
        out["summary"] = _t(
            lang,
            "summary.loan",
            type=type_name,
            startup=money(funding["startup_total"]),
            own=money(funding["own_funds"]),
            loan=money(loan["amount"]),
            term=loan["term_months"],
            rate=fmt.rate(loan["annual_rate"], lang),
            profit=money(expected["profit_before_loan"]),
            payment=money(expected["loan_payment"]),
        )
    else:
        out["summary"] = _t(
            lang, "summary.no_loan", type=type_name, profit=money(expected["profit_before_loan"])
        )
    out["business"] = _t(
        lang,
        "business",
        form=tr(lang, f"form.{form}"),
        check=money(a["avg_check"]),
        days=a["open_days_per_month"],
    )
    bench = view["results"]["benchmark"]
    if bench:
        low, _, high = bench["customers_per_day"]
        # A kind the owner named: the range is the rough average of similar businesses.
        which = "market.rough" if bench.get("rough") else "market"
        out["market"] = _t(lang, which, low=fmt.count(low, lang), high=fmt.count(high, lang))
    out["sales"] = _t(
        lang,
        "sales",
        n=fmt.count(expected["customers_per_day"], lang),
        sales=money(expected["sales"]),
        bad=money(bad["sales"]),
        good=money(good["sales"]),
    )
    out["operations"] = _t(
        lang,
        "operations",
        rent=money(a["monthly_rent"]),
        other=money(a["monthly_other_costs"]),
        cogs=fmt.percent(a["cogs_share"], lang=lang),
    )
    out["staff"] = _t(lang, "staff", n=a["employees"], payroll=money(a["monthly_payroll"]))
    if funding["startup_total"] and loan:
        out["startup"] = _t(
            lang,
            "startup",
            total=money(funding["startup_total"]),
            own=money(funding["own_funds"]),
            loan=money(funding["loan_amount"]),
        )
    loans = view["results"].get("loans") or {}
    gap_banks = ""
    if loans.get("for_gap"):
        # The banks that would lend the missing part: options, not a decision.
        fits = [r for r in loans["results"] if r["eligible"]][:3]
        gap_banks = ", ".join(f"{r['bank']} ({_rates(r, lang)})" for r in fits)
        if funding["startup_total"]:
            out["startup"] = _t(
                lang,
                "startup.gap" if gap_banks else "startup.gap_no_banks",
                total=money(funding["startup_total"]),
                own=money(funding["own_funds"]),
                gap=money(loans["gap"]),
                banks=gap_banks,
            )
    elif funding["startup_total"] and not loan and funding["own_funds"] >= funding["startup_total"]:
        out["startup"] = _t(
            lang,
            "startup.enough",
            total=money(funding["startup_total"]),
            own=money(funding["own_funds"]),
        )
    be = model["break_even_customers_per_day"]
    be_loan = model["break_even_with_loan_customers_per_day"]
    if be is not None and loan and be_loan is not None:
        out["finance"] = _t(
            lang,
            "finance.loan",
            be=fmt.number(be, 1, lang),
            be_loan=fmt.number(be_loan, 1, lang),
            after=left_or_short("", expected["profit_after_loan"]),
        )
    elif be is not None:
        out["finance"] = _t(
            lang,
            "finance.no_loan",
            be=fmt.number(be, 1, lang),
            profit=money(expected["profit_before_loan"]),
        )
    tax = view["results"]["tax"][form]
    if tax["cheapest"]:
        cheapest = next(r for r in tax["regimes"] if r["regime"] == tax["cheapest"])
        out["taxes"] = _t(
            lang,
            "taxes",
            form=tr(lang, f"form.{form}"),
            regime=tr(lang, f"regime.{tax['cheapest']}"),
            total=money(cheapest["total"]),
        )
    if loan:
        schedule = model["loan_schedule"]
        out["loan"] = _t(
            lang,
            "loan",
            amount=money(loan["amount"]),
            term=loan["term_months"],
            rate=fmt.rate(loan["annual_rate"], lang),
            payment=money(schedule["max_payment"]),
            interest=money(schedule["total_interest"]),
        )
    elif gap_banks:
        out["loan"] = _t(lang, "loan.gap", gap=money(loans["gap"]), banks=gap_banks)
    out["risks"] = left_or_short(
        "risks.", bad["profit_after_loan"], n=fmt.count(bad["customers_per_day"], lang)
    )
    return out


def site_beat(log: RunLog, ctx: ToolContext) -> bool:
    """Say what the map shows around the owner's spot, as one line with topic "site".

    Used by both runners at the start of a plan run: the research screen opens on the map.
    Reads only (nothing is recorded) and never stops a run: without map data, outside the
    covered area or on any error it says nothing. Returns whether a line was logged.
    """
    try:
        result = site_analysis(ctx.db, ctx.business, lang=ctx.lang, record=False)
    except Exception:  # the map is a nice start, never a reason to fail
        log_.warning("site analysis failed for %s", ctx.business.id, exc_info=True)
        ctx.db.rollback()
        return False
    figures: list[dict] = []
    if result["status"] == "ok" and result["competitors"]:
        text = _t(ctx.lang, "site.ok", headline=result["competitors"]["headline"])
        figures = [
            {"key": "competitors", "value": result["competitors"]["count"], "unit": "places"},
            {"key": "residents", "value": result["residents"]["count"], "unit": "people"},
        ]
        if result.get("anchors"):
            figures.append(
                {"key": "anchors", "value": result["anchors"]["count"], "unit": "places"}
            )
    elif result["status"] == "no_point":
        text = _t(ctx.lang, "site.no_point")
    else:
        return False
    log.activity("note", text, topic="site", radius=result["radius"], figures=figures or None)
    return True


def run_plan(log: RunLog, ctx: ToolContext) -> None:
    lang = ctx.lang
    pause = get_settings().example_step_seconds

    log.step("read")
    # The research screen spends its first chapter on the map: give it the time.
    if site_beat(log, ctx):
        time.sleep(pause * 2)
    plan = call_tool(ctx, "get_plan", {})
    titles = {s["id"]: s["title"] for s in plan["sections"]}
    narrate.calc_done(log, lang, "get_plan", plan)
    time.sleep(pause)
    narrate.calc_done(log, lang, "get_benchmarks", call_tool(ctx, "get_benchmarks", {}))
    time.sleep(pause)

    log.step("market")
    log.activity("calc", narrate.line(lang, "market_snapshot"), tool="market_snapshot")
    stats = call_tool(ctx, "market_snapshot", {})
    stat_lines = []
    if stats.get("available"):
        for indicator in stats["indicators"]:
            value = fmt.number(indicator["value"], 1 if indicator["value"] < 1000 else 0, lang)
            line = f"{indicator['label']}: {value} {indicator['unit']} ({indicator['period']})"
            stat_lines.append(line)
            narrate.stat_reads(log, lang, {**stats, "indicators": [indicator]})
            time.sleep(pause)
    log.activity("note", _t(lang, "note.market"))
    time.sleep(pause)

    view = businesses.view(ctx.db, ctx.business)
    narrate.calc_done(log, lang, "compare_tax_regimes", call_tool(ctx, "compare_tax_regimes", {}))
    time.sleep(pause)
    if view["inputs"]["assumptions"]["loan"]:
        narrate.calc_done(log, lang, "what_if_loan", call_tool(ctx, "what_if_loan", {}))
        time.sleep(pause)

    log.step("write")
    checked = 0
    rejected = []
    texts = section_texts(view, lang)
    if stat_lines:
        place = (stats["district"] or stats["region"])["name"]
        bullets = "\n".join(f"- {line}" for line in stat_lines)
        texts["market"] += "\n\n" + _t(lang, "market.stats", place=place) + "\n\n" + bullets
    for section_id, text in texts.items():
        narrate.writing(log, lang, section_id, titles[section_id])
        time.sleep(pause / 2)
        result = call_tool(ctx, "save_section", {"section_id": section_id, "markdown": text})
        if result.get("saved"):
            checked += result["numbers_checked"]
        else:
            rejected.append(section_id)
        time.sleep(pause / 2)

    log.step("check")
    log.activity("calc", _t(lang, "note.checked", n=checked), tool="checker", checked=checked)
    time.sleep(pause)
    if rejected:
        log.finish("failed", "rejected sections: " + ", ".join(rejected))
    else:
        log.finish("done", _t(lang, "done"))
