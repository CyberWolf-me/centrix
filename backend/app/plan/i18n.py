"""Wording of the business plan in Uzbek (Latin), Russian and English.

Each entry is (uz, ru, en). Placeholders in braces are filled by the plan builder.
"""

from __future__ import annotations

from app.lang import Lang, pick

__all__ = ["MONTHS", "STRINGS", "Lang", "has", "tr"]

STRINGS: dict[str, tuple[str, str, str]] = {
    # ---- section titles
    "sec.summary": (
        "Xulosa va kredit so'rovi",
        "Резюме и запрос на кредит",
        "Summary and loan request",
    ),
    "sec.business": (
        "Biznes va mahsulot tavsifi",
        "Описание бизнеса и продукта",
        "The business and its product",
    ),
    "sec.market": ("Bozor va raqobatchilar", "Рынок и конкуренты", "Market and competitors"),
    "sec.sales": ("Sotuv rejasi", "План продаж", "Sales plan"),
    "sec.operations": ("Faoliyatni tashkil etish", "Организация деятельности", "Operations"),
    "sec.staff": ("Xodimlar", "Персонал", "Staff"),
    "sec.startup": (
        "Boshlang'ich xarajatlar va moliyalashtirish manbalari",
        "Стартовые затраты и источники финансирования",
        "Start-up costs and sources of funding",
    ),
    "sec.finance": ("Moliyaviy prognoz", "Финансовый прогноз", "Financial forecast"),
    "sec.taxes": ("Soliqlar", "Налоги", "Taxes"),
    "sec.loan": ("Kredit", "Кредит", "Loan"),
    "sec.risks": (
        "Xatarlar va ularni kamaytirish",
        "Риски и меры по их снижению",
        "Risks and how to reduce them",
    ),
    "sec.appendix": (
        "Ilova: taxminlar va manbalar",
        "Приложение: допущения и источники",
        "Appendix: assumptions and sources",
    ),
    # ---- units and small words
    "unit.uzs": ("so'm", "сум", "UZS"),
    "unit.mln": ("mln so'm", "млн сум", "mln UZS"),
    "unit.month": ("oy", "мес.", "months"),
    "unit.per_day": ("kuniga", "в день", "a day"),
    "unit.per_month": ("oyiga", "в месяц", "a month"),
    "unit.per_year": ("yiliga", "в год", "a year"),
    "unit.people": ("kishi", "чел.", "people"),
    "unit.times": ("baravar", "раза", "times"),
    "yes": ("ha", "да", "yes"),
    "no": ("yo'q", "нет", "no"),
    "none": ("—", "—", "—"),
    "not_given": ("ko'rsatilmagan", "не указано", "not given"),
    # ---- names
    "form.yatt": (
        "YaTT (yakka tartibdagi tadbirkor)",
        "ИП (ЯТТ)",
        "Sole trader (YaTT)",
    ),
    "form.mchj": ("MChJ", "ООО (МЧЖ)", "LLC (MChJ)"),
    "stage.new": ("yangi ochilayotgan biznes", "новый бизнес", "new business"),
    "stage.existing": ("faoliyat yuritayotgan biznes", "действующий бизнес", "operating business"),
    "scenario.bad": ("Yomon holat", "Плохой сценарий", "Bad case"),
    "scenario.expected": ("Kutilgan holat", "Ожидаемый сценарий", "Expected case"),
    "scenario.good": ("Yaxshi holat", "Хороший сценарий", "Good case"),
    "regime.turnover_tax": ("Aylanmadan olinadigan soliq", "Налог с оборота", "Turnover tax"),
    "regime.simplified_vat": (
        "Soddalashtirilgan QQS (6%)",
        "Упрощённый НДС (6%)",
        "Simplified VAT (6%)",
    ),
    "regime.general": (
        "Umumiy rejim (QQS 12% + foyda solig'i 15%)",
        "Общий режим (НДС 12% + налог на прибыль 15%)",
        "General regime (VAT 12% + profit tax 15%)",
    ),
    "taxline.turnover_tax": ("Aylanmadan olinadigan soliq", "Налог с оборота", "Turnover tax"),
    "taxline.simplified_vat": ("Soddalashtirilgan QQS", "Упрощённый НДС", "Simplified VAT"),
    "taxline.vat": ("QQS", "НДС", "VAT"),
    "taxline.profit_tax": ("Foyda solig'i", "Налог на прибыль", "Profit tax"),
    "taxline.social_tax_payroll": (
        "Ijtimoiy soliq (ish haqi fondidan)",
        "Социальный налог (с фонда оплаты труда)",
        "Social tax (on the wage bill)",
    ),
    "taxline.social_tax_own": (
        "Ijtimoiy soliq (tadbirkorning o'zi uchun)",
        "Социальный налог (за самого предпринимателя)",
        "Social tax (for the owner)",
    ),
    "taxline.social_tax_employees": (
        "Ijtimoiy soliq (xodimlar uchun)",
        "Социальный налог (за работников)",
        "Social tax (for employees)",
    ),
    "purpose.fixed_assets": ("asosiy vositalar", "основные средства", "fixed assets"),
    "purpose.working_capital": ("aylanma mablag'lar", "оборотные средства", "working capital"),
    "method.annuity": (
        "teng to'lovlar (annuitet)",
        "равные платежи (аннуитет)",
        "equal payments (annuity)",
    ),
    "method.differentiated": (
        "kamayib boruvchi to'lovlar",
        "убывающие платежи",
        "decreasing payments (equal principal)",
    ),
    # ---- summary
    "summary.type": ("Faoliyat turi", "Вид деятельности", "Type of business"),
    "summary.form": ("Tashkiliy-huquqiy shakl", "Организационно-правовая форма", "Legal form"),
    "summary.stage": ("Holati", "Статус", "Stage"),
    "summary.location": ("Joylashuv", "Местоположение", "Location"),
    "summary.startup": ("Loyiha qiymati", "Стоимость проекта", "Project cost"),
    "summary.own": ("O'z mablag'i", "Собственные средства", "Own funds"),
    "summary.own_share": (
        "O'z mablag'ining ulushi",
        "Доля собственных средств",
        "Share of own funds",
    ),
    "summary.loan": ("So'ralayotgan kredit", "Запрашиваемый кредит", "Loan requested"),
    "summary.loan_terms": ("Kredit shartlari", "Условия кредита", "Loan terms"),
    "summary.loan_terms_value": (
        "{term} oy, yillik {rate}",
        "{term} мес., {rate} годовых",
        "{term} months, {rate} a year",
    ),
    "summary.collateral": ("Taklif etilayotgan garov", "Предлагаемый залог", "Collateral offered"),
    "summary.sales": (
        "Kutilayotgan oylik tushum",
        "Ожидаемая выручка в месяц",
        "Expected monthly revenue",
    ),
    "summary.profit": (
        "Kutilayotgan oylik foyda (kredit to'lovigacha)",
        "Ожидаемая прибыль в месяц (до платежа по кредиту)",
        "Expected monthly profit (before the loan payment)",
    ),
    "summary.break_even": (
        "Zararsizlik nuqtasi (kuniga mijozlar)",
        "Точка безубыточности (клиентов в день)",
        "Break-even point (customers a day)",
    ),
    "summary.payment": (
        "Oylik kredit to'lovi",
        "Ежемесячный платёж по кредиту",
        "Monthly loan payment",
    ),
    "summary.no_loan": ("Kredit so'ralmagan", "Кредит не запрашивается", "No loan requested"),
    # ---- business
    "business.description": (
        "Tadbirkor tavsifi",
        "Описание предпринимателя",
        "In the owner's words",
    ),
    "business.no_description": (
        "Tadbirkor hali tavsif kiritmagan.",
        "Предприниматель пока не добавил описание.",
        "The owner has not added a description yet.",
    ),
    # ---- market
    "market.benchmark_title": (
        "Shu turdagi biznes uchun taxminiy ko'rsatkichlar (Toshkent)",
        "Ориентировочные показатели для такого бизнеса (Ташкент)",
        "Typical figures for this kind of business (Tashkent)",
    ),
    "market.customers_range": ("Kuniga mijozlar soni", "Клиентов в день", "Customers a day"),
    "market.check_range": ("O'rtacha chek", "Средний чек", "Average bill"),
    "market.startup_range": ("Boshlang'ich xarajatlar", "Стартовые затраты", "Start-up costs"),
    "market.range": ("{low} – {high}", "{low} – {high}", "{low} – {high}"),
    "market.benchmark_note": (
        (
            "Bu jamoa bahosi, o'lchangan ma'lumot emas. Ishonchlilik darajasi past: "
            "o'z raqamlaringizni kiriting."
        ),
        ("Это оценка команды, а не измеренные данные. Надёжность низкая: введите свои цифры."),
        (
            "This is the team's estimate, not measured data. Confidence is low: "
            "enter your own figures."
        ),
    ),
    "market.no_data": (
        "Bu joy uchun bozor ma'lumotlari hali yig'ilmagan.",
        "Рыночные данные по этой локации ещё не собраны.",
        "No market data has been gathered for this place yet.",
    ),
    # ---- market: a kind of business the owner named (not one of the twelve)
    "market.sources_title": (
        "Asosiy raqamlar qayerdan olingan",
        "Откуда взяты основные цифры",
        "Where the main figures come from",
    ),
    "market.figure.avg_check": ("O'rtacha chek", "Средний чек", "Average bill"),
    "market.figure.customers_per_day": ("Kuniga mijozlar", "Клиентов в день", "Customers a day"),
    "market.figure.startup_cost": (
        "Boshlang'ich xarajatlar",
        "Стартовые затраты",
        "Start-up cost",
    ),
    "market.from_owner": ("tadbirkorning o'zi", "со слов владельца", "from the owner"),
    "market.from_research": (
        "izlanishdan: {source}",
        "из исследования: {source}",
        "from research: {source}",
    ),
    "market.from_rough": (
        "taxminiy: Centrix biladigan o'xshash bizneslarning o'rtachasi",
        "грубая оценка: среднее по похожим видам бизнеса, которые знает Centrix",
        "rough: average of similar businesses Centrix knows",
    ),
    "market.rough_note": (
        (
            "Taxminiy raqamlar shu biznes haqida emas: o'z raqamlaringizni kiritsangiz, reja aniqroq "
            "bo'ladi."
        ),
        ("Грубые оценки не относятся именно к этому бизнесу: со своими цифрами план будет точнее."),
        (
            "Rough figures are not about this business itself: with your own figures the plan is "
            "more accurate."
        ),
    ),
    "market.good_to_know": (
        "Bilish foydali (tekshirib ko'ring)",
        "Полезно знать (проверьте)",
        "Good to know (please check)",
    ),
    "market.site_competitors_none": (
        "Bu turdagi biznes uchun ochiq xaritada raqobatchilarni sanab bo'lmaydi",
        "Для такого бизнеса конкурентов на открытой карте не посчитать",
        "Competitors of this kind can't be counted on the open map",
    ),
    "market.site_title": (
        "Tanlangan joy atrofida, {radius} m radiusda",
        "Вокруг выбранного места, в радиусе {radius} м",
        "Around the chosen spot, within {radius} m",
    ),
    "market.site_competitors": (
        "Raqobatchilar ({kinds})",
        "Конкуренты ({kinds})",
        "Competitors ({kinds})",
    ),
    "market.site_complements": (
        "Mijoz olib keladigan joylar",
        "Места, которые приводят клиентов",
        "Places that bring customers",
    ),
    "market.site_residents": ("Shu yerda yashovchilar", "Живут рядом", "People living nearby"),
    "market.site_at_least": ("kamida {n} ta", "не меньше {n}", "at least {n}"),
    "market.site_about": ("taxminan {n} kishi", "около {n} чел.", "about {n} people"),
    "market.site_nearest": (
        "Eng yaqin raqobatchilar",
        "Ближайшие конкуренты",
        "Nearest competitors",
    ),
    "market.site_name": ("Nomi", "Название", "Name"),
    "market.site_kind": ("Turi", "Вид", "Kind"),
    "market.site_distance": ("Masofa", "Расстояние", "Distance"),
    "market.site_unnamed": ("nomi xaritada yo'q", "без названия на карте", "no name on the map"),
    "market.site_metres": ("{n} m", "{n} м", "{n} m"),
    "market.site_note": (
        (
            "Joylar ochiq xaritalardan (OpenStreetMap, Overture Maps, Foursquare, {date} holatiga): "
            "xaritaga tushmaganlar ham bor, shuning uchun sonlar eng kamida. Aholi soni WorldPop "
            "bahosi, tumanlar bo'yicha statistika agentligi raqamiga ({pop_date}) moslashtirilgan. "
            "Bu joyga baho emas, faqat atrofda nima borligi."
        ),
        (
            "Места взяты из открытых карт (OpenStreetMap, Overture Maps, Foursquare, на {date}): "
            "часть точек на карты не попала, поэтому числа — минимум. Число жителей — оценка "
            "WorldPop, подогнанная по районам к данным Агентства статистики ({pop_date}). "
            "Это не оценка места, а только то, что есть вокруг."
        ),
        (
            "Places come from open maps (OpenStreetMap, Overture Maps, Foursquare, as of {date}): "
            "some are missing from the maps, so the counts are minimums. Residents are a WorldPop "
            "estimate, matched by district to the Statistics Agency's figures ({pop_date}). "
            "This is not a rating of the spot, only what is around it."
        ),
    ),
    # ---- sales
    "sales.metric": ("Ko'rsatkich", "Показатель", "Measure"),
    "sales.customers": ("Kuniga mijozlar", "Клиентов в день", "Customers a day"),
    "sales.check": ("O'rtacha chek", "Средний чек", "Average bill"),
    "sales.days": ("Oyda ish kunlari", "Рабочих дней в месяце", "Working days a month"),
    "sales.month": ("Oylik tushum", "Выручка в месяц", "Monthly revenue"),
    "sales.year": ("Yillik tushum", "Выручка в год", "Yearly revenue"),
    # ---- operations
    "ops.rent": ("Ijara (oyiga)", "Аренда (в месяц)", "Rent (a month)"),
    "ops.other": (
        "Boshqa doimiy xarajatlar (oyiga)",
        "Прочие постоянные расходы (в месяц)",
        "Other fixed costs (a month)",
    ),
    "ops.cogs": (
        "Mahsulot tannarxi (tushumdan ulush)",
        "Себестоимость товаров (доля от выручки)",
        "Cost of goods (share of revenue)",
    ),
    "ops.days": ("Oyda ish kunlari", "Рабочих дней в месяце", "Working days a month"),
    # ---- staff
    "staff.count": ("Xodimlar soni", "Число работников", "Number of employees"),
    "staff.payroll": ("Oylik ish haqi fondi", "Фонд оплаты труда в месяц", "Monthly wage bill"),
    "staff.avg_wage": (
        "O'rtacha oylik ish haqi",
        "Средняя зарплата в месяц",
        "Average monthly wage",
    ),
    "staff.social": ("Ijtimoiy soliq (yiliga)", "Социальный налог (в год)", "Social tax (a year)"),
    "staff.pit": (
        "Ish haqidan ushlanadigan daromad solig'i (yiliga)",
        "НДФЛ, удерживаемый из зарплаты (в год)",
        "Income tax withheld from wages (a year)",
    ),
    "staff.pit_note": (
        "Daromad solig'i xodimning ish haqidan ushlanadi, bu biznes uchun qo'shimcha xarajat emas.",
        "НДФЛ удерживается из зарплаты работника и не является дополнительным расходом бизнеса.",
        "Income tax is withheld from the employee's wage; it is not an extra cost to the business.",
    ),
    # ---- startup
    "startup.item": ("Xarajat moddasi", "Статья затрат", "Cost item"),
    "startup.amount": ("Summa", "Сумма", "Amount"),
    "startup.item.startup_total": (
        "Boshlang'ich xarajatlar (jami, taxminiy)",
        "Стартовые затраты (всего, оценка)",
        "Start-up costs (total, estimate)",
    ),
    "startup.total": ("Jami", "Итого", "Total"),
    "startup.source": ("Manba", "Источник", "Source"),
    "startup.own": ("O'z mablag'i", "Собственные средства", "Own funds"),
    "startup.loan": ("Kredit", "Кредит", "Loan"),
    "startup.gap": ("Yetishmayotgan mablag'", "Недостающие средства", "Funding gap"),
    "startup.gap_note": (
        (
            "O'z mablag'i boshlash uchun yetmaydi: {gap} yetishmaydi. Agar uni qarzga olishga "
            "qaror qilsangiz, quyidagi banklar shu summani beradi. Rejadagi foyda kreditsiz "
            "hisoblangan."
        ),
        (
            "Собственных средств на старт не хватает: недостаёт {gap}. Если решите взять их в "
            "кредит, эту сумму дают банки ниже. Прибыль в плане посчитана без кредита."
        ),
        (
            "Own funds do not cover the start: {gap} is missing. If you decide to borrow it, "
            "the banks below lend that amount. The profit in this plan is without a loan."
        ),
    ),
    "startup.gap_banks": (
        "Yetishmayotgan {gap} uchun kredit beradigan banklar",
        "Банки, которые дают недостающие {gap}",
        "Banks that lend the missing {gap}",
    ),
    "startup.enough": (
        "O'z mablag'i boshlang'ich xarajatlarni qoplaydi: kredit kerak emas.",
        "Собственных средств хватает на стартовые затраты: кредит не нужен.",
        "Own funds cover the start-up costs: no loan is needed.",
    ),
    "startup.none": (
        "Boshlang'ich xarajatlar hali kiritilmagan.",
        "Стартовые затраты ещё не указаны.",
        "Start-up costs have not been entered yet.",
    ),
    # ---- finance
    "fin.sales": ("Tushum", "Выручка", "Revenue"),
    "fin.cogs": ("Mahsulot tannarxi", "Себестоимость товаров", "Cost of goods"),
    "fin.payroll": ("Ish haqi", "Оплата труда", "Wages"),
    "fin.rent_other": (
        "Ijara va boshqa xarajatlar",
        "Аренда и прочие расходы",
        "Rent and other costs",
    ),
    "fin.taxes": ("Soliqlar", "Налоги", "Taxes"),
    "fin.profit_before": (
        "Foyda (kredit to'lovigacha)",
        "Прибыль (до платежа по кредиту)",
        "Profit (before the loan payment)",
    ),
    "fin.payment": ("Kredit to'lovi", "Платёж по кредиту", "Loan payment"),
    "fin.profit_after": (
        "Foyda (kredit to'lovidan keyin)",
        "Прибыль (после платежа по кредиту)",
        "Profit (after the loan payment)",
    ),
    "fin.cover": (
        "Foyda kredit to'lovidan necha baravar ko'p",
        "Во сколько раз прибыль больше платежа",
        "How many times profit covers the payment",
    ),
    "fin.monthly_caption": ("Oylik ko'rsatkichlar", "Показатели за месяц", "Monthly figures"),
    "fin.break_even": (
        "Zararsizlik nuqtasi: kuniga {n} mijoz",
        "Точка безубыточности: {n} клиентов в день",
        "Break-even point: {n} customers a day",
    ),
    "fin.break_even_loan": (
        "Kredit to'lovi bilan: kuniga {n} mijoz",
        "С учётом платежа по кредиту: {n} клиентов в день",
        "With the loan payment: {n} customers a day",
    ),
    "fin.payback": (
        "Boshlang'ich xarajatlarning qoplanish muddati: {n} oy (kutilgan holatda)",
        "Срок окупаемости стартовых затрат: {n} мес. (ожидаемый сценарий)",
        "Payback of start-up costs: {n} months (expected case)",
    ),
    "fin.no_payback": (
        "Kutilgan holatda foyda yo'q, xarajatlar qoplanmaydi.",
        "В ожидаемом сценарии прибыли нет, затраты не окупаются.",
        "There is no profit in the expected case, so the costs are not paid back.",
    ),
    # ---- taxes
    "tax.regime": ("Soliq rejimi", "Налоговый режим", "Tax regime"),
    "tax.per_year": ("yiliga, jami", "в год, всего", "Tax a year, total"),
    "tax.unavailable": ("qo'llab bo'lmaydi", "недоступен", "not available"),
    "tax.chosen": (
        "Rejada qo'llanilgan rejim",
        "Режим, применённый в плане",
        "Regime used in the plan",
    ),
    "tax.cheapest": ("Eng arzon rejim", "Самый дешёвый режим", "Cheapest regime"),
    "tax.annual": ("Yillik soliq yuki", "Налоговая нагрузка в год", "Tax for the year"),
    "tax.breakdown": ("Soliq tarkibi (yiliga)", "Состав налогов (в год)", "Tax breakdown (a year)"),
    "tax.line": ("Soliq", "Налог", "Tax"),
    "tax.deadlines": ("To'lov muddatlari", "Сроки уплаты", "Payment deadlines"),
    "tax.deadline.turnover_tax": (
        "Aylanmadan olinadigan soliq: har oy 15-sanagacha; yillik hisobot 15-fevralgacha.",
        "Налог с оборота: ежемесячно до 15-го числа; годовой отчёт до 15 февраля.",
        "Turnover tax: monthly by the 15th; yearly return by 15 February.",
    ),
    "tax.deadline.simplified_vat": (
        "QQS: har oy 20-sanagacha.",
        "НДС: ежемесячно до 20-го числа.",
        "VAT: monthly by the 20th.",
    ),
    "tax.deadline.general": (
        (
            "QQS: har oy 20-sanagacha. Foyda solig'i: har chorakda 20-sanagacha; "
            "yillik hisobot 1-martgacha."
        ),
        (
            "НДС: ежемесячно до 20-го числа. Налог на прибыль: ежеквартально до 20-го числа; "
            "годовой отчёт до 1 марта."
        ),
        ("VAT: monthly by the 20th. Profit tax: quarterly by the 20th; yearly return by 1 March."),
    ),
    "tax.deadline.social": (
        "Ijtimoiy soliq: har oy 15-sanagacha.",
        "Социальный налог: ежемесячно до 15-го числа.",
        "Social tax: monthly by the 15th.",
    ),
    "tax.compare_note": (
        "Solishtirish kutilgan holatdagi yillik tushum ({sales}) uchun hisoblangan.",
        "Сравнение рассчитано для годовой выручки в ожидаемом сценарии ({sales}).",
        "The comparison is for yearly revenue in the expected case ({sales}).",
    ),
    # ---- loan
    "loan.amount": ("Kredit summasi", "Сумма кредита", "Loan amount"),
    "loan.rate": ("Yillik foiz stavkasi", "Годовая процентная ставка", "Annual interest rate"),
    "loan.term": ("Muddat", "Срок", "Term"),
    "loan.grace": ("Imtiyozli davr", "Льготный период", "Grace period"),
    "loan.method": ("To'lov usuli", "Способ погашения", "Repayment method"),
    "loan.purpose": ("Maqsad", "Цель", "Purpose"),
    "loan.payment": ("Oylik to'lov", "Ежемесячный платёж", "Monthly payment"),
    "loan.grace_payment": (
        "Imtiyozli davrdagi to'lov",
        "Платёж в льготный период",
        "Payment during the grace period",
    ),
    "loan.interest": ("Jami foiz to'lovi", "Всего процентов", "Total interest"),
    "loan.total": ("Jami qaytariladigan summa", "Всего к возврату", "Total to repay"),
    "loan.ear": ("Samarali yillik stavka", "Эффективная годовая ставка", "Effective annual rate"),
    "loan.typical_collateral": (
        "Banklar odatda so'raydigan garov (kreditning 125%)",
        "Залог, который обычно требуют банки (125% кредита)",
        "Collateral banks usually ask for (125% of the loan)",
    ),
    "loan.products": ("Kredit mahsulotlari", "Кредитные продукты", "Loan products"),
    "loan.bank": ("Bank", "Банк", "Bank"),
    "loan.product": ("Mahsulot", "Продукт", "Product"),
    "loan.product_rate": ("Stavka", "Ставка", "Rate"),
    "loan.product_payment": ("Oylik to'lov", "Платёж в месяц", "Monthly payment"),
    "loan.status": ("Holat", "Статус", "Fit"),
    "loan.ok": ("mos keladi", "подходит", "fits"),
    "loan.ok_unknown": (
        "mos kelishi mumkin; bank e'lon qilmagan: {items}",
        "может подойти; банк не публикует: {items}",
        "may fit; the bank does not publish: {items}",
    ),
    "loan.fail": ("mos kelmaydi: {items}", "не подходит: {items}", "does not fit: {items}"),
    "loan.for_gap": (
        (
            "Kredit so'ralmagan. Boshlash uchun {gap} yetishmaydi; uni beradigan banklar "
            "boshlang'ich xarajatlar bo'limida."
        ),
        (
            "Кредит не запрашивается. На старт не хватает {gap}; банки, которые дают эту "
            "сумму, указаны в разделе о стартовых затратах."
        ),
        (
            "No loan requested. The start is {gap} short; banks that lend it are listed under "
            "start-up costs."
        ),
    ),
    "loan.state": (" (davlat dasturi)", " (госпрограмма)", " (state programme)"),
    "loan.schedule": (
        "To'lov jadvali (yillar bo'yicha)",
        "График платежей (по годам)",
        "Repayment schedule (by year)",
    ),
    "loan.year": ("Yil", "Год", "Year"),
    "loan.paid": ("To'langan", "Выплачено", "Paid"),
    "loan.of_interest": ("shundan foiz", "в т.ч. проценты", "of which interest"),
    "loan.of_principal": ("shundan asosiy qarz", "в т.ч. основной долг", "of which principal"),
    "loan.balance": ("Yil oxiridagi qoldiq", "Остаток на конец года", "Balance at year end"),
    "loan.indicative": (
        (
            "Shartlar banklarning ochiq sahifalaridan olingan ({date} holatiga) va taxminiy. "
            "Yakuniy shartlarni bank belgilaydi."
        ),
        (
            "Условия взяты с открытых страниц банков (на {date}) и ориентировочны. "
            "Окончательные условия определяет банк."
        ),
        (
            "Terms are taken from the banks' public pages (as of {date}) and are indicative. "
            "The bank sets the final terms."
        ),
    ),
    "loan.dscr_note": (
        (
            "O'zbekistonda biznes kreditlari uchun foyda va to'lov nisbatining rasmiy minimumi yo'q. "
            "Biz 1,2–1,3 baravarni xavfsiz chegara deb olamiz."
        ),
        (
            "В Узбекистане нет официального минимума отношения прибыли к платежу по "
            "бизнес-кредитам. Мы считаем безопасным уровень 1,2–1,3 раза."
        ),
        (
            "Uzbekistan has no official minimum ratio of profit to payment for business loans. "
            "We take 1.2–1.3 times as a safe level."
        ),
    ),
    "check.amount_min": ("summa juda kichik", "сумма слишком мала", "amount too small"),
    "check.amount_max": (
        "summa mahsulot chegarasidan katta",
        "сумма больше лимита продукта",
        "amount above the product's limit",
    ),
    "check.term_max": ("muddat juda uzun", "срок слишком длинный", "term too long"),
    "check.grace_max": (
        "imtiyozli davr juda uzun",
        "льготный период слишком длинный",
        "grace period too long",
    ),
    "check.business_age": (
        "faoliyat muddati yetarli emas",
        "недостаточный срок деятельности",
        "business not old enough",
    ),
    "check.legal_form": (
        "tashkiliy shakl mos emas",
        "не подходит форма бизнеса",
        "wrong business form",
    ),
    "check.audience": (
        "maxsus toifa uchun",
        "только для особой категории",
        "only for a special group",
    ),
    "check.collateral": ("garov yetarli emas", "недостаточный залог", "not enough collateral"),
    "check.own_share": (
        "o'z mablag'i ulushi kam",
        "мала доля собственных средств",
        "share of own funds too low",
    ),
    # The same checks named neutrally, for conditions the bank has not published.
    "checkname.amount_min": ("eng kichik summa", "минимальная сумма", "minimum amount"),
    "checkname.amount_max": ("eng katta summa", "максимальная сумма", "maximum amount"),
    "checkname.term_max": ("eng uzun muddat", "максимальный срок", "maximum term"),
    "checkname.grace_max": ("imtiyozli davr", "льготный период", "grace period"),
    "checkname.business_age": (
        "faoliyat muddati talabi",
        "требование к сроку деятельности",
        "how long the business must have run",
    ),
    "checkname.legal_form": ("tashkiliy shakl", "форма бизнеса", "business form"),
    "checkname.audience": ("kimlar uchun mo'ljallangani", "для кого предназначен", "who it is for"),
    "checkname.collateral": ("garov talabi", "требование к залогу", "collateral required"),
    "checkname.own_share": (
        "o'z mablag'i ulushi talabi",
        "требование к доле собственных средств",
        "share of own funds required",
    ),
    # ---- risks
    "risk.bad_scenario_cannot_cover_loan": (
        "Yomon holatda oylik foyda ({profit}) kredit to'lovini ({payment}) qoplamaydi.",
        "В плохом сценарии месячная прибыль ({profit}) не покрывает платёж по кредиту ({payment}).",
        "In the bad case, monthly profit ({profit}) does not cover the loan payment ({payment}).",
    ),
    "risk.funding_gap": (
        "Boshlang'ich xarajatlar uchun {gap} yetishmaydi.",
        "На стартовые затраты не хватает {gap}.",
        "The start-up costs are {gap} short.",
    ),
    "risk.safety_margin": (
        (
            "Kutilgan mijozlar soni (kuniga {expected}) zararsizlik nuqtasidan (kuniga {need}) "
            "{margin} yuqori."
        ),
        (
            "Ожидаемое число клиентов ({expected} в день) выше точки безубыточности "
            "({need} в день) на {margin}."
        ),
        (
            "Expected customers ({expected} a day) are {margin} above the break-even point "
            "({need} a day)."
        ),
    ),
    "risk.below_break_even": (
        "Kutilgan mijozlar soni (kuniga {expected}) zararsizlik nuqtasidan (kuniga {need}) past.",
        "Ожидаемое число клиентов ({expected} в день) ниже точки безубыточности ({need} в день).",
        "Expected customers ({expected} a day) are below the break-even point ({need} a day).",
    ),
    "risk.no_eligible_loans": (
        "Hozirgi shartlarda birorta ham kredit mahsulotiga to'liq mos kelmaysiz.",
        "При текущих условиях вы не проходите ни по одному кредитному продукту.",
        "On the current terms you fully fit none of the loan products.",
    ),
    "risk.near_turnover_ceiling": (
        (
            "Yillik tushum aylanmadan olinadigan soliq chegarasining ({ceiling}) {share} qismiga "
            "yetgan. Chegaradan oshsangiz, QQS va foyda solig'iga o'tasiz."
        ),
        (
            "Годовая выручка достигла {share} порога налога с оборота ({ceiling}). "
            "При превышении вы перейдёте на НДС и налог на прибыль."
        ),
        (
            "Yearly revenue has reached {share} of the turnover tax limit ({ceiling}). "
            "Above the limit you move to VAT and profit tax."
        ),
    ),
    "risk.turnover_ceiling_readings_differ": (
        (
            "Soliq kodeksida chegara hali {ceiling_b} deb yozilgan, 2026-yil 26-maydagi farmonda esa "
            "{ceiling_a}. Biz farmonni asos qildik. Kodeks bo'yicha chegaraga taxminan {date} kuni "
            "yetasiz: soliq organidan aniqlab oling."
        ),
        (
            "В Налоговом кодексе порог всё ещё указан как {ceiling_b}, а в указе от 26 мая 2026 года — "
            "{ceiling_a}. Мы исходили из указа. По кодексу вы достигнете порога примерно {date}: "
            "уточните в налоговом органе."
        ),
        (
            "The Tax Code still sets the limit at {ceiling_b}, while the decree of 26 May 2026 sets "
            "{ceiling_a}. We went by the decree. Under the Code you would reach the limit around "
            "{date}: check with the tax office."
        ),
    ),
    "risk.sole_trader_too_many_employees": (
        "YaTT ko'pi bilan {max} nafar xodim yollashi mumkin, sizda esa {employees}.",
        "ИП может нанять не более {max} работников, а у вас {employees}.",
        "A sole trader may hire at most {max} employees, and you have {employees}.",
    ),
    "risk.chosen_regime_unavailable": (
        "Tanlangan soliq rejimi ayrim holatlarda qo'llanilmaydi; u yerda boshqa rejim hisoblangan.",
        "Выбранный налоговый режим в некоторых сценариях недоступен; там рассчитан другой режим.",
        "The chosen tax regime is not available in some cases; another regime is used there.",
    ),
    "risk.none": (
        "Hisob-kitoblarda jiddiy ogohlantirish topilmadi.",
        "Расчёты не выявили серьёзных предупреждений.",
        "The calculations found no serious warnings.",
    ),
    # ---- appendix
    "app.assumptions": (
        "Hisob-kitob uchun taxminlar",
        "Допущения для расчётов",
        "Assumptions behind the calculations",
    ),
    "app.assumption": ("Taxmin", "Допущение", "Assumption"),
    "app.value": ("Qiymat", "Значение", "Value"),
    "app.on_date": ("Hisob-kitob sanasi", "Дата расчёта", "Calculation date"),
    "app.business_age": ("Faoliyat muddati", "Срок деятельности", "Time in business"),
    "app.vat_share": (
        "QQS to'lovchilardan xaridlar ulushi",
        "Доля закупок у плательщиков НДС",
        "Share of purchases from VAT payers",
    ),
    "app.sources": ("Manbalar", "Источники", "Sources"),
    "app.source": ("Manba", "Источник", "Source"),
    "app.detail": ("Tafsilot", "Детали", "Details"),
    "app.tax_rules": ("Soliq qoidalari", "Налоговые правила", "Tax rules"),
    "app.tax_rules_value": (
        (
            "Soliq kodeksi (lex.uz/ru/docs/4674893), 26.05.2026 dagi PF-100 farmoni "
            "(lex.uz/docs/8237115); {date} holatiga tekshirilgan"
        ),
        (
            "Налоговый кодекс (lex.uz/ru/docs/4674893), указ УП-100 от 26.05.2026 "
            "(lex.uz/docs/8237115); проверено на {date}"
        ),
        (
            "Tax Code (lex.uz/ru/docs/4674893), decree PF-100 of 26.05.2026 "
            "(lex.uz/docs/8237115); checked on {date}"
        ),
    ),
    "app.bhm": (
        "BHM (bazaviy hisoblash miqdori)",
        "БРВ (базовая расчётная величина)",
        "BHM (base calculation amount)",
    ),
    "app.loan_rules": ("Kredit mahsulotlari", "Кредитные продукты", "Loan products"),
    "app.loan_rules_value": (
        "banklarning ochiq sahifalari; {date} holatiga tekshirilgan",
        "открытые страницы банков; проверено на {date}",
        "banks' public pages; checked on {date}",
    ),
    "app.benchmarks": ("Boshlang'ich taxminlar", "Исходные допущения", "Starting assumptions"),
    "app.benchmarks_value": (
        "jamoa bahosi (Toshkent), o'lchanmagan; ishonchlilik past",
        "оценка команды (Ташкент), не измерено; надёжность низкая",
        "team estimate (Tashkent), not measured; low confidence",
    ),
    "app.benchmarks_custom": (
        (
            "tadbirkor raqamlari, izlanish manbalari yoki taxminiy: Centrix biladigan o'xshash "
            "bizneslarning o'rtachasi"
        ),
        (
            "цифры владельца, источники исследования или грубая оценка: среднее по похожим видам "
            "бизнеса, которые знает Centrix"
        ),
        (
            "the owner's figures, research sources, or rough: average of similar businesses Centrix "
            "knows"
        ),
    ),
    "app.disclaimers": ("Muhim eslatmalar", "Важные оговорки", "Important notes"),
    "disclaimer.tax": (
        "Soliqlar Soliq kodeksining {date} holatidagi tahriri bo'yicha taxmin; soliq.uz orqali tekshiring.",
        "Налоги посчитаны по Налоговому кодексу на {date}; проверьте на soliq.uz.",
        "Taxes follow the Tax Code as of {date}; check them on soliq.uz.",
    ),
    "disclaimer.loan": (
        "Kredit shartlarini yakunida bank belgilaydi.",
        "Окончательные условия кредита определяет банк.",
        "The bank sets the final loan terms.",
    ),
    "disclaimer.ai": (
        "Ochiq ma'lumotlarga asoslangan baholar, moliyaviy maslahat emas.",
        "Оценки по открытым данным, не финансовая консультация.",
        "Estimates from public data, not financial advice.",
    ),
    # ---- document chrome
    "doc.title": ("Biznes-reja", "Бизнес-план", "Business plan"),
    "doc.generated": ("Tuzilgan sana: {date}", "Дата составления: {date}", "Prepared on: {date}"),
    "doc.narrative_stale": (
        "Quyidagi matn raqamlar o'zgarishidan oldin yozilgan va yangilanishi kerak.",
        "Текст ниже написан до изменения цифр и требует обновления.",
        "The text below was written before the figures changed and needs updating.",
    ),
    "doc.text_writing": (
        "Centrix bu reja matnini hali yozmoqda: bir daqiqadan so'ng qayta yuklab oling.",
        "Centrix ещё пишет текст этого плана: скачайте его снова через минуту.",
        "Centrix is still writing the text of this plan: download it again in a minute.",
    ),
    "doc.text_other_lang": (
        "Centrix bu reja matnini {where} yozgan. Matni bilan yuklab olish uchun hisobotni {where} oching.",
        "Centrix написал текст этого плана {where}. Чтобы скачать его с текстом, откройте отчёт {where}.",
        "Centrix wrote the text of this plan {where}. To download it with the text, open the report {where}.",
    ),
    "doc.in_uz": ("o'zbek tilida", "на узбекском", "in Uzbek"),
    "doc.in_ru": ("rus tilida", "на русском", "in Russian"),
    "doc.in_en": ("ingliz tilida", "на английском", "in English"),
    # Words of the printed document's frame (cover, contents, callouts, charts).
    "doc.contents": ("Mundarija", "Содержание", "Contents"),
    "doc.prepared": (
        "Centrix yordamida tayyorlangan",
        "Подготовлено в Centrix",
        "Prepared with Centrix",
    ),
    "doc.place": ("Joylashuv", "Местоположение", "Location"),
    "doc.date": ("Sana", "Дата", "Date"),
    "doc.cover_cost": ("Loyiha qiymati", "Стоимость проекта", "Project cost"),
    "doc.cover_loan": ("So'ralayotgan kredit", "Запрашиваемый кредит", "Loan requested"),
    "doc.cover_no_loan": ("so'ralmaydi", "не нужен", "none needed"),
    "doc.cover_profit": ("Oylik foyda", "Прибыль в месяц", "Monthly profit"),
    "doc.cover_loss": ("Oylik zarar", "Убыток в месяц", "Monthly loss"),
    "doc.cover_after_loan": (
        "kutilgan holatda, kredit to'lovidan keyin",
        "ожидаемо, после платежа по кредиту",
        "expected case, after the loan payment",
    ),
    "doc.cover_expected": ("kutilgan holatda", "при ожидаемом сценарии", "expected case"),
    "doc.checked": (
        (
            "Hujjatdagi barcha raqamlarni hisob-kitob dasturi chiqargan; matndagi har bir raqam "
            "hisob-kitob bilan solishtirib chiqilgan."
        ),
        ("Все цифры в документе выдал калькулятор; каждое число в тексте сверено с расчётом."),
        (
            "Every figure in this document comes from the calculator; each number in the text "
            "has been checked against the calculations."
        ),
    ),
    "doc.attention": ("Diqqat", "Внимание", "Note"),
    "doc.note": ("Eslatma", "Примечание", "Note"),
    "doc.chart_profit": (
        "Oylik foyda: uch holat",
        "Прибыль в месяц: три сценария",
        "Monthly profit: three cases",
    ),
    "doc.chart_balance": (
        "Qarz qoldig'i yil oxirida",
        "Остаток долга на конец года",
        "Loan balance at year end",
    ),
    "doc.chart_start": ("boshida", "начало", "start"),
    "doc.chart_year": ("{n}-yil", "{n}-й год", "year {n}"),
    "doc.sources_title": ("Raqamlar manbalari", "Источники цифр", "Where the figures come from"),
    "doc.sources_lead": (
        "Matnda keltirilgan rasmiy raqamlar va ular olingan joy.",
        "Официальные цифры из текста и откуда они взяты.",
        "Official figures quoted in the text and where they were taken from.",
    ),
    "doc.end": ("Hujjat oxiri", "Конец документа", "End of document"),
}

MONTHS: dict[str, list[str]] = {
    "uz": [
        "yanvar", "fevral", "mart", "aprel", "may", "iyun",
        "iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr",
    ],
    "ru": [
        "января", "февраля", "марта", "апреля", "мая", "июня",
        "июля", "августа", "сентября", "октября", "ноября", "декабря",
    ],
    "en": [
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December",
    ],
}  # fmt: skip


def tr(lang: str | None, key: str, **params) -> str:
    """Text for `key` in `lang` ("uz", "ru" or "en"), with placeholders filled."""
    text = pick(lang, *STRINGS[key])
    return text.format(**params) if params else text


def has(key: str) -> bool:
    return key in STRINGS
