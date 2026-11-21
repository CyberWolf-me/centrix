// The loan page. Each entry is [Uzbek, Russian, English].
// Bank, check and method wording comes from the server (loan.*, check.*, checkname.*, method.*).
const loan: Record<string, [string, string, string]> = {
  'loanpage.title': ['Kredit', 'Кредит', 'Loan'],
  'loanpage.lead': [
    'Kredit qanchaga tushadi, uni ko‘tara olasizmi va qaysi banklar berishi mumkin.',
    'Во что обойдётся кредит, потянете ли вы его и какие банки могут его выдать.',
    'What the loan will cost, whether you can carry it, and which banks might give it.',
  ],

  'loanpage.payment.first': ['Birinchi oydagi to‘lov', 'Платёж в первый месяц', 'First month’s payment'],
  'loanpage.payment.falls': [
    'Keyin to‘lov har oy kamayib boradi.',
    'Дальше платёж каждый месяц уменьшается.',
    'After that the payment gets smaller every month.',
  ],
  'loanpage.grace': [
    'Birinchi {n} oyda faqat foiz: oyiga {amount}.',
    'Первые {n} мес. — только проценты: {amount} в месяц.',
    'First {n} months: interest only, {amount} a month.',
  ],
  'loanpage.terms': [
    '{amount} · {term} oy · yillik {rate}',
    '{amount} · {term} мес. · {rate} годовых',
    '{amount} · {term} months · {rate} a year',
  ],
  'loanpage.ear': ['Samarali stavka', 'Эффективная ставка', 'Effective rate'],
  'loanpage.why.payment': [
    'To‘lov «{method}» usulida, yillik {rate} stavka va {term} oy muddat bilan hisoblangan. Samarali stavka {ear}: foizlar har oy hisoblangani uchun u e’lon qilingan stavkadan biroz yuqori.',
    'Платёж посчитан методом «{method}» под {rate} годовых на {term} мес. Эффективная ставка — {ear}: проценты начисляются каждый месяц, поэтому она чуть выше объявленной.',
    'The payment is worked out with {method}, at {rate} a year over {term} months. The effective rate is {ear}: interest is charged every month, so it’s a little above the quoted rate.',
  ],

  'loanpage.cover.good': [
    'Kutilgan oylik foyda ({profit}) to‘lovdan {cover} baravar ko‘p. Bu yukni bemalol ko‘tarasiz.',
    'Ожидаемая прибыль в месяц ({profit}) больше платежа в {cover} раза. Такую нагрузку вы выдержите спокойно.',
    'Your expected monthly profit ({profit}) is {cover} times the payment. You can carry this comfortably.',
  ],
  'loanpage.cover.tight': [
    'Kutilgan oylik foyda ({profit}) to‘lovni qoplaydi, lekin zaxira kam: atigi {cover} baravar. Biz 1,2 baravardan kamini xavfli deb hisoblaymiz.',
    'Ожидаемая прибыль в месяц ({profit}) покрывает платёж, но запас мал: всего в {cover} раза. Меньше 1,2 мы считаем рискованным.',
    'Your expected monthly profit ({profit}) covers the payment, but only just: {cover} times. We see anything under 1.2 as risky.',
  ],
  'loanpage.cover.bad': [
    'Kutilgan oylik foyda ({profit}) to‘lovni qoplamaydi. Summani kamaytiring yoki muddatni uzaytiring.',
    'Ожидаемой прибыли в месяц ({profit}) не хватает на платёж. Уменьшите сумму или увеличьте срок.',
    'Your expected monthly profit ({profit}) doesn’t cover the payment. Borrow less or take a longer term.',
  ],
  'loanpage.cover.none': [
    'Kutilgan holatda foyda yo‘q, kredit to‘lovi uchun pul qolmaydi.',
    'В ожидаемом сценарии прибыли нет, платить по кредиту нечем.',
    'There’s no profit in the expected scenario, so nothing is left for the loan payment.',
  ],
  'loanpage.split.payment': ['Kredit to‘lovi', 'Платёж по кредиту', 'Loan payment'],
  'loanpage.split.left': ['Sizga qoladi', 'Остаётся вам', 'You keep'],
  'loanpage.split.label': [
    'Kutilgan oylik foyda: qancha qismi kredit to‘loviga ketadi',
    'Ожидаемая прибыль в месяц: какая часть уходит на платёж',
    'Expected monthly profit: how much goes on the loan payment',
  ],

  'loanpage.try.title': ['Boshqa shartlarni sinab ko‘ring', 'Попробуйте другие условия', 'Try other terms'],
  'loanpage.try.hint': [
    'Har bir o‘zgarish butun rejani qayta hisoblaydi.',
    'Любое изменение пересчитывает весь план.',
    'Every change works out the whole plan again.',
  ],
  'loanpage.months': ['{n} oy', '{n} мес.', '{n} months'],
  'loanpage.method.annuity.hint': [
    'Har oy bir xil summa.',
    'Каждый месяц одна и та же сумма.',
    'The same amount every month.',
  ],
  'loanpage.method.differentiated.hint': [
    'Avval ko‘proq, keyin kamroq. Jami foiz kamroq.',
    'Сначала больше, потом меньше. Переплата ниже.',
    'More at first, then less. Less interest in total.',
  ],
  'loanpage.method.annuity': ['Teng to‘lovlar', 'Равные платежи', 'Equal payments'],
  'loanpage.method.differentiated': ['Kamayib boruvchi', 'Убывающие', 'Decreasing'],
  'loanpage.saving': ['Qayta hisoblanmoqda…', 'Пересчитываем…', 'Working it out…'],
  'loanpage.saved': ['Hisob yangilandi', 'Расчёт обновлён', 'Figures updated'],
  'loanpage.failed': ['Saqlab bo‘lmadi, qayta urining', 'Не сохранилось, повторите', 'Couldn’t save, please try again'],
  'loanpage.amountUnit': ['so‘m', 'сум', 'UZS'],
  'loanpage.funding': ['Pul qayerdan', 'Откуда деньги', 'Where the money comes from'],
  'loanpage.collateral.yours': ['Siz taklif qilgan garov', 'Ваш залог', 'Your collateral'],

  'loanpage.chart.title': ['Qarz qanday kamayadi', 'Как уменьшается долг', 'How the debt goes down'],
  'loanpage.chart.hint': [
    'Har oy oxiridagi qarz qoldig‘i',
    'Остаток долга в конце каждого месяца',
    'What you still owe at the end of each month',
  ],
  'loanpage.chart.split': ['Har bir to‘lov nimadan iborat', 'Из чего состоит каждый платёж', 'What each payment is made of'],
  'loanpage.balance': ['Qarz qoldig‘i', 'Остаток долга', 'Balance owed'],
  'loanpage.paymentShort': ['To‘lov', 'Платёж', 'Payment'],
  'loanpage.principal': ['Asosiy qarz', 'Основной долг', 'Principal'],
  'loanpage.interest': ['Foiz', 'Проценты', 'Interest'],
  'loanpage.month': ['{n}-oy', '{n}-й месяц', 'month {n}'],
  'loanpage.monthAxis': ['oy', 'мес.', 'mo.'],
  'loanpage.chart.summary': [
    '{months} oy davomida {total} to‘laysiz, shundan {interest} — foiz.',
    'За {months} мес. вы заплатите {total}, из них {interest} — проценты.',
    'Over {months} months you pay {total}, of which {interest} is interest.',
  ],

  'loanpage.products.hint': [
    'Sizning summa va muddatingiz bilan hisoblangan. Avval mos keladiganlari.',
    'Посчитано для вашей суммы и срока. Сначала подходящие.',
    'Worked out for your amount and term. The ones that fit come first.',
  ],
  'loanpage.products.count': ['{n} ta mahsulot sizga mos kelishi mumkin', 'Могут подойти: {n}', '{n} products may fit you'],
  'loanpage.state': ['davlat dasturi', 'госпрограмма', 'state programme'],
  'loanpage.source': ['Bank sahifasi', 'Страница банка', 'Bank’s page'],
  'loanpage.more': ['Mos kelmaydiganlarni ko‘rsatish ({n})', 'Показать неподходящие ({n})', 'Show the ones that don’t fit ({n})'],
  'loanpage.less': ['Mos kelmaydiganlarni yashirish', 'Скрыть неподходящие', 'Hide the ones that don’t fit'],
  'loanpage.yourRate': ['sizning stavkangiz {rate}', 'ваша ставка {rate}', 'your rate {rate}'],
  'loanpage.rate.from': ['{rate} dan', 'от {rate}', 'from {rate}'],
  'loanpage.rate.unknown': ['e’lon qilinmagan', 'не опубликована', 'not published'],

  'loanpage.remove': ['Kreditni rejadan olib tashlash', 'Убрать кредит из плана', 'Remove the loan from the plan'],
  'loanpage.removing': ['Olib tashlanmoqda…', 'Убираем…', 'Removing…'],
  'loanpage.empty.title': ['Rejangizda hali kredit yo‘q', 'В плане пока нет кредита', 'There’s no loan in your plan yet'],
  'loanpage.empty.text': [
    'Bankdan qarz olmoqchi bo‘lsangiz, summani yozing. Oylik to‘lov, jami foiz va qaysi banklar berishi mumkinligi darhol ko‘rinadi.',
    'Если хотите взять кредит, впишите сумму. Сразу увидите платёж в месяц, переплату и какие банки могут его дать.',
    'If you want to borrow from a bank, enter the amount. You’ll see the monthly payment, total interest and which banks might lend straight away.',
  ],
  'loanpage.empty.add': ['Kreditni qo‘shish', 'Добавить кредит', 'Add a loan'],
  'loanpage.empty.adding': ['Qo‘shilmoqda…', 'Добавляем…', 'Adding…'],
  'loanpage.empty.defaults': [
    'Boshlanishiga yillik 24% va 36 oy olamiz, keyin o‘zgartirasiz.',
    'Для начала возьмём 24% годовых и 36 месяцев, потом поменяете.',
    'To start, we’ll take 24% a year over 36 months; you can change it later.',
  ],

  // No loan in the plan, but the owner's own money does not cover the start.
  'loanpage.gap.title': [
    'Ochish uchun {cost} kerak. Sizda {own} bor, {gap} yetishmaydi.',
    'На открытие нужно {cost}. У вас {own}, не хватает {gap}.',
    'You need {cost} to open. You have {own}; {gap} is missing.',
  ],
  'loanpage.gap.text': [
    'Rejada kredit yo‘q, shuning uchun foyda kredit to‘lovisiz hisoblangan. Qolganini qarzga olmoqchi bo‘lsangiz, quyidagi banklar shu summani beradi.',
    'Кредита в плане нет, поэтому прибыль посчитана без платежа по кредиту. Если захотите занять недостающее, эту сумму дают банки ниже.',
    'There’s no loan in your plan, so the profit has no loan payment in it. If you want to borrow the rest, the banks below lend that amount.',
  ],
  'loanpage.gap.add': ['Bu kreditni rejaga qo‘shish', 'Добавить этот кредит в план', 'Add this loan to my plan'],
  'loanpage.gap.terms': [
    '{amount}, yillik {rate}, {term} oyga. Keyin o‘zgartirasiz.',
    '{amount} под {rate} годовых на {term} мес. Потом поменяете.',
    '{amount} at {rate} a year over {term} months. You can change it later.',
  ],
  'loanpage.gap.products': [
    'Yetishmayotgan {gap}ni beradigan banklar',
    'Банки, которые дают недостающие {gap}',
    'Banks that lend the missing {gap}',
  ],
  'loanpage.gap.hint': [
    'Yetishmayotgan summa va {term} oy muddat bilan hisoblangan. Avval mos keladiganlari.',
    'Посчитано для недостающей суммы на {term} мес. Сначала подходящие.',
    'Worked out for the missing amount over {term} months. The ones that fit come first.',
  ],
  'loanpage.gap.rate': ['taxminiy stavka {rate}', 'ориентир по ставке {rate}', 'typical rate {rate}'],
  'loanpage.enough.title': [
    'Boshlash uchun pulingiz yetadi: kredit kerak emas.',
    'Денег на старт хватает: кредит не нужен.',
    'You have enough to start; no loan needed.',
  ],
  'loanpage.enough.text': [
    'Ochish {cost} turadi, sizda {own} bor. Baribir kredit olmoqchi bo‘lsangiz, summani pastda yozing.',
    'Открытие стоит {cost}, у вас {own}. Если всё же хотите кредит, впишите сумму ниже.',
    'Opening costs {cost} and you have {own}. If you still want a loan, enter the amount below.',
  ],
}

export default loan
