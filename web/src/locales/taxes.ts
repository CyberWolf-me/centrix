// The taxes page. Each entry is [Uzbek, Russian, English].
// Regime, tax line, deadline and warning wording comes from the server (regime.*, taxline.*,
// tax.*, risk.*); this file only holds what the page itself says around them.
const taxes: Record<string, [string, string, string]> = {
  'taxes.title': ['Soliqlar', 'Налоги', 'Taxes'],
  'taxes.lead': [
    'Qaysi shakl va qaysi soliq rejimi sizga eng arzon tushadi va yiliga qancha to‘laysiz.',
    'Какая форма бизнеса и какой налоговый режим обойдутся дешевле всего и сколько вы заплатите за год.',
    'Which business form and tax regime cost you least, and how much you pay a year.',
  ],

  'taxes.form.yatt': ['YaTT', 'ИП', 'Sole trader'],
  'taxes.form.mchj': ['MChJ', 'ООО', 'LLC'],
  'taxes.form.yatt.long': ['yakka tartibdagi tadbirkor', 'индивидуальный предприниматель', 'individual entrepreneur (YaTT)'],
  'taxes.form.mchj.long': [
    'mas’uliyati cheklangan jamiyat',
    'общество с ограниченной ответственностью',
    'limited liability company (MChJ)',
  ],
  'taxes.form.label': ['Tashkiliy shakl', 'Форма бизнеса', 'Business form'],

  'taxes.hero.label': ['Rejangiz bo‘yicha yillik soliq', 'Налоги за год по вашему плану', 'Tax for a year on your plan'],
  'taxes.hero.sentence': [
    '{form} sifatida «{regime}» bilan yiliga taxminan shuncha to‘laysiz.',
    'Как {form} с режимом «{regime}» вы заплатите за год примерно столько.',
    '{form} on “{regime}”: this is roughly what you pay a year.',
  ],
  'taxes.hero.share': ['Bu yillik tushumning {share} qismi.', 'Это {share} годовой выручки.', 'That’s {share} of your yearly revenue.'],
  'taxes.hero.cheaper': ['Arzonroq yo‘l bor', 'Есть вариант дешевле', 'There’s a cheaper way'],
  'taxes.hero.cheaperText': [
    '{form} va «{regime}» bilan yiliga shuncha kam to‘laysiz:',
    'Если стать {form} и перейти на «{regime}», в год выйдет меньше на',
    '{form} on “{regime}” saves you this much a year:',
  ],
  'taxes.hero.best': ['Siz eng arzon yo‘ldasiz', 'У вас уже самый дешёвый вариант', 'You’re already on the cheapest option'],
  'taxes.hero.bestText': [
    'Ikki shakl va uch rejim ichida hozirgi tanlovingiz eng kam soliq beradi.',
    'Из двух форм бизнеса и трёх режимов ваш нынешний выбор даёт наименьший налог.',
    'Of the two business forms and three regimes, your current choice pays the least tax.',
  ],
  'taxes.hero.other': [
    '{form} bo‘lsangiz, yiliga kamida {amount} to‘lardingiz.',
    'Как {form} вы платили бы не меньше {amount} в год.',
    '{form}: you would pay at least {amount} a year.',
  ],
  'taxes.hero.use': ['Shuni rejamga qo‘llash', 'Применить в плане', 'Use this in my plan'],
  'taxes.hero.yattNote': [
    'YaTT arzonroq, lekin qarzlar uchun shaxsiy mol-mulkingiz bilan javob berasiz.',
    'ИП дешевле, но по долгам бизнеса вы отвечаете личным имуществом.',
    'A sole trader pays less, but you answer for business debts with your personal property.',
  ],
  'taxes.why.hero': [
    'Soliq kutilgan holatdagi yillik tushumdan ({sales}) e’lon qilingan stavkalar bo‘yicha hisoblangan. Ijtimoiy soliq ham shu summaga kiritilgan. Raqamlarni soliq kalkulyatori chiqaradi.',
    'Налог посчитан по опубликованным ставкам от годовой выручки в ожидаемом сценарии ({sales}). Социальный налог включён в эту сумму. Цифры выдаёт налоговый калькулятор.',
    'The tax is worked out at the published rates on yearly revenue in the expected scenario ({sales}). Social tax is included in this sum. The figures come from the tax calculator.',
  ],

  'taxes.compare.title': ['Uch rejimni solishtiring', 'Сравните три режима', 'Compare the three regimes'],
  'taxes.compare.list': ['Soliq rejimlari', 'Налоговые режимы', 'Tax regimes'],
  'taxes.compare.pick': [
    'Rejimni tanlang va summa nimalardan iboratligini ko‘ring.',
    'Выберите режим, чтобы увидеть, из чего складывается сумма.',
    'Pick a regime to see what the sum is made of.',
  ],
  'taxes.tag.cheapest': ['eng arzon', 'дешевле всех', 'cheapest'],
  'taxes.tag.plan': ['rejangizda', 'в вашем плане', 'in your plan'],
  'taxes.tag.unavailable': ['tanlab bo‘lmaydi', 'недоступен', 'not available'],
  'taxes.more': ['eng arzonidan {amount} qimmat', 'на {amount} дороже самого дешёвого', '{amount} more than the cheapest'],

  'taxes.reason.above_turnover_ceiling': [
    'Yillik tushum {ceiling} chegarasidan oshadi.',
    'Годовая выручка выше порога {ceiling}.',
    'Yearly revenue is above the {ceiling} limit.',
  ],
  'taxes.reason.activity_not_eligible': [
    'Bu rejim sizning faoliyat turingizga mo‘ljallanmagan.',
    'Режим не предназначен для вашего вида деятельности.',
    'This regime isn’t meant for your kind of business.',
  ],
  'taxes.reason.regime_not_in_force': [
    'Hisob-kitob sanasida bu rejim amalda emas ({from} – {to}).',
    'На дату расчёта режим не действует ({from} – {to}).',
    'This regime isn’t in force on the calculation date ({from} – {to}).',
  ],

  'taxes.detail.title': ['Nimalardan iborat', 'Из чего складывается', 'What it’s made of'],
  'taxes.detail.total': ['Jami, yiliga', 'Итого за год', 'Total, a year'],
  'taxes.note.turnover_rate': ['Stavka — tushumning {rate} qismi.', 'Ставка — {rate} от выручки.', 'The rate is {rate} of revenue.'],
  'taxes.note.no_input_vat_credit': [
    'Xaridlardagi QQS hisobga olinmaydi.',
    'НДС с покупок к зачёту не принимается.',
    'VAT on purchases can’t be offset.',
  ],
  'taxes.note.no_profit_tax': ['Foyda solig‘i to‘lanmaydi.', 'Налог на прибыль не платится.', 'No profit tax is paid.'],
  'taxes.note.catering_vat_refund': [
    'Umumiy ovqatlanish korxonalariga QQSning bir qismi qaytariladi ({amount}). Bu summa allaqachon ayirilgan.',
    'Общепиту возвращают часть НДС ({amount}). Эта сумма уже вычтена.',
    'Cafés and restaurants get part of their VAT back ({amount}). This sum is already taken off.',
  ],
  'taxes.note.sole_trader_general_regime_simplified': [
    'YaTT uchun umumiy rejim soddalashtirib hisoblangan.',
    'Для ИП общий режим посчитан упрощённо.',
    'For a sole trader the general regime is worked out in a simplified way.',
  ],
  'taxes.note.retail_location_rates_not_modelled': [
    'Savdo joyiga qarab belgilanadigan stavkalar hisobga olinmagan.',
    'Ставки, которые зависят от места торговли, не учтены.',
    'Rates that depend on where you trade are not included.',
  ],

  'taxes.apply': ['Rejamga qo‘llash', 'Применить в плане', 'Use in my plan'],
  'taxes.apply.pending': ['Qayta hisoblanmoqda…', 'Пересчитываем…', 'Working it out…'],
  'taxes.apply.current': ['Rejangizda shu tanlov turibdi', 'Этот вариант уже в вашем плане', 'This is already in your plan'],
  'taxes.apply.unavailable': ['Bu rejimni tanlab bo‘lmaydi', 'Этот режим выбрать нельзя', 'This regime can’t be chosen'],
  'taxes.apply.hint': [
    'Butun reja, foyda va kredit hisobi shu tanlov bilan qayta hisoblanadi.',
    'План, прибыль и расчёт кредита пересчитаются с этим выбором.',
    'The whole plan, profit and loan are worked out again with this choice.',
  ],
  'taxes.apply.done': [
    'Rejaga qo‘llandi: endi {form}, «{regime}». Yillik soliq {before} edi, endi {after}. Barcha bo‘limlar qayta hisoblandi.',
    'Готово: теперь {form}, «{regime}». Налог за год был {before}, стал {after}. Все разделы пересчитаны.',
    'Done: now {form}, “{regime}”. Tax for the year was {before}, now it’s {after}. Every section has been updated.',
  ],
  'taxes.apply.failed': [
    'Saqlab bo‘lmadi. Internet aloqasini tekshirib, qayta urining.',
    'Не удалось сохранить. Проверьте соединение и повторите.',
    'Couldn’t save. Check your connection and try again.',
  ],

  'taxes.deadlines.hint': ['Rejangizdagi «{regime}» uchun', 'Для режима «{regime}» из вашего плана', 'For “{regime}” in your plan'],
  'taxes.deadlines.social': ['Ijtimoiy soliq', 'Социальный налог', 'Social tax'],
  'taxes.know.title': ['Bilib qo‘ying', 'Полезно знать', 'Good to know'],
  'taxes.pit': [
    'Xodimlaringiz ish haqidan yiliga {amount} daromad solig‘i ushlab qolinadi. Uni siz ular nomidan to‘laysiz, lekin bu qo‘shimcha xarajat emas: pul ularning ish haqidan olinadi.',
    'Из зарплат сотрудников удерживается {amount} НДФЛ в год. Вы перечисляете его за них, но это не дополнительный расход: деньги берутся из их зарплаты.',
    '{amount} of income tax a year is held back from your staff’s wages. You pay it on their behalf, but it isn’t an extra cost: the money comes out of their wages.',
  ],

  'taxes.date': ['{d}-{m}', '{d} {m}', '{d} {m}'],
  'taxes.month.1': ['yanvar', 'января', 'January'],
  'taxes.month.2': ['fevral', 'февраля', 'February'],
  'taxes.month.3': ['mart', 'марта', 'March'],
  'taxes.month.4': ['aprel', 'апреля', 'April'],
  'taxes.month.5': ['may', 'мая', 'May'],
  'taxes.month.6': ['iyun', 'июня', 'June'],
  'taxes.month.7': ['iyul', 'июля', 'July'],
  'taxes.month.8': ['avgust', 'августа', 'August'],
  'taxes.month.9': ['sentabr', 'сентября', 'September'],
  'taxes.month.10': ['oktabr', 'октября', 'October'],
  'taxes.month.11': ['noyabr', 'ноября', 'November'],
  'taxes.month.12': ['dekabr', 'декабря', 'December'],
}

export default taxes
