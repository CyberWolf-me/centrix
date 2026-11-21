"""What a review shows and proposes for a running business: the tax on its receipts, the cash
ahead, the money customers still owe. Used by both review runners (`app.agent.review_plain`).

Every figure comes from `app.money.view.overview`: the calculators, the ledger and the rules.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.agent.runs import RunLog
from app.agent.tools import ToolContext
from app.lang import pick
from app.money.models import Offer
from app.plan import fmt

if TYPE_CHECKING:
    from app.agent.review_plain import Analysis, Candidate


def _figure(label: str, value, unit: str, key: str | None = None) -> dict:
    out = {"label": label, "value": value, "unit": unit}
    if key:
        out["key"] = key
    return out


def _tax(analysis: Analysis) -> dict:
    tax = analysis.overview.get("tax") or {}
    return tax if tax.get("kind") == "business" and tax.get("turnover") else {}


def _gap(analysis: Analysis) -> dict | None:
    gaps = (analysis.overview.get("cashflow") or {}).get("gaps") or []
    return gaps[0] if gaps else None


def count(log: RunLog, ctx: ToolContext, analysis: Analysis, pause_for) -> None:
    """The business figures of the "calc" step: the tax, the regimes, the cash ahead."""
    lang = ctx.lang
    m = lambda value: fmt.money(value, lang)
    tax = _tax(analysis)
    if tax:
        monthly = tax["turnover_monthly"]
        rate = fmt.rate(tax["turnover"]["rate"] / 100, lang)
        figures = [
            _figure(
                pick(lang, "Oylik tushum", "Выручка в месяц", "Receipts a month"),
                monthly["base"],
                "som",
            ),
            _figure(
                pick(
                    lang,
                    f"Aylanma solig'i, {rate}",
                    f"Налог с оборота, {rate}",
                    f"Turnover tax, {rate}",
                ),
                monthly["tax"],
                "som",
            ),
        ]
        social = (tax.get("social_monthly") or {}).get("amount")
        if social:
            figures.append(
                _figure(
                    pick(lang, "Ijtimoiy soliq", "Социальный налог", "Social tax"), social, "som"
                )
            )
        log.activity(
            "calc",
            pick(
                lang,
                f"Soliq: oyiga taxminan {m(monthly['tax'])} ({tax['regime_label']}).",
                f"Налог: около {m(monthly['tax'])} в месяц ({tax['regime_label']}).",
                f"Tax: about {m(monthly['tax'])} a month ({tax['regime_label']}).",
            ),
            url=tax["turnover"]["rule"].get("source"),
            topic="calc",
            tool="tax_business.turnover",
            figures=figures,
        )
        pause_for(1)
        rows = [r for r in (tax.get("compare") or {}).get("rows") or [] if r.get("available")]
        if len(rows) > 1:
            log.activity(
                "calc",
                pick(
                    lang,
                    "Soliq rejimlarini bir yillik tushumingiz bo'yicha solishtirdim.",
                    "Сравнил налоговые режимы по вашей выручке за год.",
                    "I compared the tax regimes on a year of your receipts.",
                ),
                topic="calc",
                tool="tax_business.compare",
                figures=[_figure(r["label"], r["total"], "som") for r in rows],
            )
            pause_for(1)
    flow = analysis.overview.get("cashflow") or {}
    days = flow.get("days") or []
    if days:
        gap = _gap(analysis)
        low = min(days, key=lambda d: d["balance"])
        figures = [
            _figure(
                pick(lang, "Bugun", "Сегодня", "Today"),
                flow.get("start_balance", days[0]["balance"]),
                "som",
            ),
            _figure(
                pick(lang, "Eng past nuqta", "Нижняя точка", "Lowest point"), low["balance"], "som"
            ),
        ]
        if gap:
            figures.append(
                _figure(pick(lang, "Yetishmaydi", "Не хватит", "Short by"), gap["short_by"], "som")
            )
        log.activity(
            "calc",
            pick(
                lang,
                f"{fmt.short_date(gap['date'], lang)} kuni kassada {m(gap['short_by'])} yetmaydi."
                if gap
                else "Keyingi 30 kunda kassada uzilish kutilmayapti.",
                f"{fmt.short_date(gap['date'], lang)} в кассе не хватит {m(gap['short_by'])}."
                if gap
                else "В ближайшие 30 дней кассовых разрывов не ожидается.",
                f"On {fmt.short_date(gap['date'], lang)} the till runs short by {m(gap['short_by'])}."
                if gap
                else "No cash gap is expected in the next 30 days.",
            ),
            topic="calc",
            tool="cashflow.forecast",
            figures=figures,
        )
        pause_for(1)


def _reminders(ctx: ToolContext, analysis: Analysis) -> list[Candidate]:
    from app.agent.review_plain import Candidate

    lang = ctx.lang
    m = lambda value: fmt.money(value, lang)
    gap = _gap(analysis)
    out = []
    for item in analysis.overview.get("obligations") or []:
        late = item.get("overdue_days") or 0
        if item.get("kind") != "receivable" or item.get("status") != "open" or late <= 0:
            continue
        who, amount = item["counterparty"], item["amount"]
        due = fmt.short_date(item["due"], lang)
        if gap:
            when = fmt.short_date(gap["date"], lang)
            covers = amount >= gap["short_by"]
            understanding = pick(
                lang,
                f"{when} kuni {gap['cause']} to'langanda kassada {m(gap['short_by'])} yetmaydi. "
                + (
                    "Bu pul uzilishni to'liq yopadi."
                    if covers
                    else f"Bu pul uning {m(amount)} qismini yopadi."
                ),
                f"{when}, когда уйдёт платёж «{gap['cause']}», в кассе не хватит {m(gap['short_by'])}. "
                + (
                    "Эти деньги закрывают разрыв полностью."
                    if covers
                    else f"Эти деньги закрывают {m(amount)} из него."
                ),
                f"On {when}, when {gap['cause']} is paid, the till runs short by {m(gap['short_by'])}. "
                + (
                    "This money covers the gap in full."
                    if covers
                    else f"This money covers {m(amount)} of it."
                ),
            )
        else:
            understanding = pick(
                lang,
                "Bu sizning pulingiz: u kelmaguncha xomashyo va ish haqini o'z hisobingizdan yopasiz.",
                "Это ваши деньги: пока они не пришли, сырьё и зарплаты вы оплачиваете из своих.",
                "This is your money: until it arrives you cover supplies and wages yourself.",
            )
        out.append(
            Candidate(
                kind="overdue_receivable",
                action={"type": "send_reminder", "params": {"obligation_id": item["id"]}},
                title=pick(
                    lang,
                    f"{who}ga eslatma: {m(amount)} {late} kundan beri to'lanmagan",
                    f"Напомнить {who}: {m(amount)} просрочены на {late} дн.",
                    f"Remind {who}: {m(amount)} is {late} days overdue",
                ),
                steps={
                    "analysis": pick(
                        lang,
                        f"{who} sizga {m(amount)} to'lashi kerak edi. Muddat {due} edi: {late} kun o'tdi.",
                        f"{who} должен был заплатить вам {m(amount)}. Срок был {due}: прошло {late} дн.",
                        f"{who} owes you {m(amount)}. It was due on {due}: {late} days ago.",
                    ),
                    "understanding": understanding,
                    "decision": pick(
                        lang,
                        "Bugun muloyim eslatma yuboramiz: hisob-faktura, summa va muddat ko'rsatilgan.",
                        "Сегодня отправляем вежливое напоминание: со счётом, суммой и сроком.",
                        "Send a polite reminder today, naming the invoice, the amount and the date.",
                    ),
                    "action": pick(
                        lang,
                        "Ruxsatingiz bilan xabar matnini tayyorlayman. Uni o'zingiz yuborasiz: men mijozlaringizga hech qachon yozmayman.",
                        "С вашего разрешения подготовлю текст сообщения. Отправляете вы сами: я никогда не пишу вашим клиентам.",
                        "With your OK I draft the message. You send it yourself: I never write to your customers.",
                    ),
                },
                impact_label=pick(
                    lang,
                    f"{m(amount)} kassaga qaytadi",
                    f"{m(amount)} вернутся в кассу",
                    f"{m(amount)} back in the till",
                ),
                risks=[
                    pick(
                        lang,
                        "Eslatma munosabatga ta'sir qilishi mumkin; shuning uchun matn muloyim va aniq.",
                        "Напоминание может задеть отношения; поэтому текст вежливый и точный.",
                        "A reminder can strain a relationship, so the draft is polite and exact.",
                    )
                ],
                evidence={
                    "txn_ids": [],
                    "fact_ids": [],
                    "offer_ids": [],
                    "figures": [
                        _figure(pick(lang, "To'lanmagan", "Не оплачено", "Unpaid"), amount, "som"),
                        _figure(pick(lang, "Kechikish", "Просрочка", "Overdue"), late, "days"),
                    ],
                },
                facts={"obligation": item, "gap": gap},
            )
        )
    return out


def _setaside(ctx: ToolContext, analysis: Analysis) -> list[Candidate]:
    from app.agent.review_plain import Candidate, _undo

    lang = ctx.lang
    tax = _tax(analysis)
    if not tax or tax["turnover_monthly"]["tax"] <= 0:
        return []
    m = lambda value: fmt.money(value, lang)
    turnover, monthly = tax["turnover"], tax["turnover_monthly"]
    rate = fmt.rate(turnover["rate"] / 100, lang)
    social = (tax.get("social_monthly") or {}).get("amount") or 0
    pot = pick(lang, "Soliq uchun", "На налоги", "Taxes")
    analysis_text = pick(
        lang,
        f"Tushumingiz oyiga o'rtacha {m(monthly['base'])}. {tax['regime_label']} sifatida aylanmadan {rate} soliq to'laysiz: oyiga taxminan {m(monthly['tax'])}.",
        f"Ваша выручка в среднем {m(monthly['base'])} в месяц. Как {tax['regime_label']} вы платите {rate} с оборота: около {m(monthly['tax'])} в месяц.",
        f"Your receipts average {m(monthly['base'])} a month. As a {tax['regime_label'].lower()} you pay {rate} of turnover: about {m(monthly['tax'])} a month.",
    )
    if social:
        analysis_text += " " + pick(
            lang,
            f"Bundan tashqari har oy {m(social)} ijtimoiy soliq.",
            f"Плюс {m(social)} социального налога каждый месяц.",
            f"On top of that, {m(social)} of social tax every month.",
        )
    risks = [
        pick(
            lang,
            f"Kartada kundalik pul oyiga taxminan {m(monthly['tax'])} ga kamayadi.",
            f"На карте будет примерно на {m(monthly['tax'])} в месяц меньше свободных денег.",
            f"About {m(monthly['tax'])} a month less on the card for day-to-day spending.",
        )
    ]
    if not turnover.get("verified", True):
        risks.insert(
            0,
            pick(
                lang,
                f"2026-yil uchun {rate} stavka kasbiy nashrdan olingan, rasmiy manbada hali tasdiqlanmagan: hisobot topshirishdan oldin tekshiring.",
                f"Ставка {rate} на 2026 год взята из профессионального издания и ещё не подтверждена по официальному источнику: проверьте перед отчётом.",
                f"The {rate} rate for 2026 comes from a professional publication, not yet confirmed at the official source: check it before you file.",
            ),
        )
    return [
        Candidate(
            kind="tax_setaside",
            action={
                "type": "set_setaside",
                "params": {"percent": turnover["rate"], "pot": pot, "monthly": monthly["tax"]},
            },
            title=pick(
                lang,
                f"Har bir tushumning {rate} qismini soliq uchun ajratish",
                f"Откладывать {rate} с каждого поступления на налог",
                f"Set aside {rate} of every receipt for tax",
            ),
            steps={
                "analysis": analysis_text,
                "understanding": pick(
                    lang,
                    "Soliq keyinroq to'lanadi, pul esa bugun keladi va xomashyoga ketib qoladi. Alohida turgan pul sarflanmaydi.",
                    "Налог платится позже, а деньги приходят сегодня и уходят на сырьё. То, что лежит отдельно, не тратится.",
                    "The tax is paid later, but the money arrives today and goes on supplies. Money kept apart does not get spent.",
                ),
                "decision": pick(
                    lang,
                    f"Har bir kelgan to'lovning {rate} qismini alohida «{pot}» idishiga o'tkazamiz: muddat kelganda soliq puli tayyor turadi.",
                    f"Переводим {rate} с каждого поступления в отдельную копилку «{pot}»: к сроку деньги на налог уже лежат.",
                    f"Move {rate} of each incoming payment into a separate “{pot}” pot, so the tax is there when it is due.",
                ),
                "action": pick(
                    lang,
                    f"Mashq bankida «{pot}» idishini ochaman va qoidani o'rnataman. {_undo(lang)}",
                    f"Открою копилку «{pot}» в учебном банке и поставлю правило. {_undo(lang)}",
                    f"I open the “{pot}” pot in the practice bank and set the rule. {_undo(lang)}",
                ),
            },
            impact_label=pick(
                lang,
                f"oyiga {m(monthly['tax'])} soliq uchun tayyor",
                f"{m(monthly['tax'])} в месяц готовы к налогу",
                f"{m(monthly['tax'])} a month ready for tax",
            ),
            risks=risks,
            evidence={
                "txn_ids": [],
                "fact_ids": [],
                "offer_ids": [],
                "figures": [
                    _figure(
                        pick(lang, "Oylik tushum", "Выручка в месяц", "Receipts a month"),
                        monthly["base"],
                        "som",
                    ),
                    _figure(
                        pick(lang, "Oylik soliq", "Налог в месяц", "Tax a month"),
                        monthly["tax"],
                        "som",
                    ),
                ],
            },
            confidence="high" if turnover.get("verified", True) else "medium",
            facts={
                "tax": {
                    k: tax[k]
                    for k in ("regime", "turnover", "turnover_monthly", "social_monthly")
                    if k in tax
                }
            },
        )
    ]


def _report(ctx: ToolContext, analysis: Analysis) -> list[Candidate]:
    from app.agent.review_plain import Candidate

    lang = ctx.lang
    tax = _tax(analysis)
    pack = tax.get("pack") or {}
    income = pack.get("income") or []
    if not tax or not income or not analysis.txns:
        return []
    m = lambda value: fmt.money(value, lang)
    lines = sum(row["count"] for row in income)
    turnover = tax["turnover"]
    start = fmt.short_date(pack["period"]["from"], lang)
    end = fmt.short_date(pack["period"]["to"], lang)
    year = analysis.txns[-1].date.year
    sorted_share = fmt.percent(
        (analysis.overview.get("summary") or {}).get("sorted_share", 0), 0, lang
    )
    return [
        Candidate(
            kind="report_pack",
            action={"type": "prepare_declaration", "params": {"year": year, "kind": "turnover"}},
            title=pick(
                lang,
                "Aylanma solig'i hisoboti uchun ma'lumotlarni tayyorlash",
                "Подготовить данные для отчёта по налогу с оборота",
                "Prepare the data for your turnover tax report",
            ),
            steps={
                "analysis": pick(
                    lang,
                    f"{start} dan {end} gacha {lines} ta tushum bor: jami {m(turnover['base'])}. Xarajatlar ham turlari bo'yicha ajratilgan.",
                    f"С {start} по {end} у вас {lines} поступлений на {m(turnover['base'])}. Расходы тоже разложены по видам.",
                    f"From {start} to {end} there are {lines} receipts worth {m(turnover['base'])}. Your costs are sorted by kind too.",
                ),
                "understanding": pick(
                    lang,
                    f"Hisobotga oylar bo'yicha tushum kerak. Ko'chirmada bu bor va {sorted_share} qatorlar avtomatik saralangan.",
                    f"Для отчёта нужна выручка по месяцам. В выписке она есть, {sorted_share} строк разложены автоматически.",
                    f"The report needs receipts by month. The statement has them, and {sorted_share} of the lines are sorted automatically.",
                ),
                "decision": pick(
                    lang,
                    f"To'plam tuzamiz: oylar bo'yicha tushum, jami summa va soliqning oldindan hisobi {m(turnover['tax'])}.",
                    f"Собираем пакет: выручка по месяцам, итог и предварительный налог {m(turnover['tax'])}.",
                    f"Build the pack: receipts by month, the total, and the tax estimate of {m(turnover['tax'])}.",
                ),
                "action": pick(
                    lang,
                    "Ruxsatingiz bilan jadvalni yozaman. Hisobotni o'zingiz yoki buxgalteringiz topshiradi.",
                    "С вашего разрешения запишу таблицу. Отчёт подаёте вы или ваш бухгалтер.",
                    "With your OK I write the spreadsheet. You or your accountant file the report.",
                ),
            },
            impact_label=pick(
                lang,
                "Hisobot uchun tayyor ma'lumot",
                "Готовые данные для отчёта",
                "Data ready for the report",
            ),
            risks=[
                pick(
                    lang,
                    "Ovoz bilan aytilgan naqd savdo hisobga kirgan; hech qayerga yozilmagan naqd pul esa yo'q.",
                    "Наличные продажи, названные голосом, учтены; нигде не записанной наличности здесь нет.",
                    "Cash sales you told me by voice are in; cash that was never recorded is not.",
                )
            ],
            evidence={
                "txn_ids": [],
                "fact_ids": [],
                "offer_ids": [],
                "figures": [
                    _figure(pick(lang, "Tushum", "Выручка", "Receipts"), turnover["base"], "som"),
                    _figure(pick(lang, "Soliq", "Налог", "Tax"), turnover["tax"], "som"),
                ],
            },
            confidence="high" if turnover.get("verified", True) else "medium",
            facts={"period": pack["period"], "turnover": turnover, "lines": lines},
        )
    ]


def candidates(ctx: ToolContext, analysis: Analysis, offers: list[Offer]) -> list[Candidate]:
    return [*_reminders(ctx, analysis), *_setaside(ctx, analysis), *_report(ctx, analysis)]
