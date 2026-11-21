// Words shared by every screen. Each entry is [Uzbek, Russian, English].
const common: Record<string, [string, string, string]> = {
  'common.language': ['Til', 'Язык', 'Language'],
  'common.disclaimer': [
    'Hisob-kitoblar e’lon qilingan soliq qoidalari va banklarning ochiq shartlariga asoslangan taxmindir. Bu soliq yoki yuridik maslahat emas va kredit taklifi emas: yakuniy so‘zni hisobchi va bank aytadi.',
    'Расчёты — оценка по опубликованным налоговым правилам и открытым условиям банков. Это не налоговая и не юридическая консультация и не кредитное предложение: последнее слово за бухгалтером и банком.',
    'The calculations are estimates based on published tax rules and banks’ public terms. This is not tax or legal advice and not a loan offer: the accountant and the bank have the final say.',
  ],
  'common.sources': [
    'Manbalar: Soliq kodeksi, Statistika agentligi (stat.uz), banklarning rasmiy sahifalari.',
    'Источники: Налоговый кодекс, Агентство статистики (stat.uz), официальные страницы банков.',
    'Sources: the Tax Code, the Statistics Agency (stat.uz), banks’ official pages.',
  ],
  'common.skip': ['Asosiy qismga o‘tish', 'Перейти к содержимому', 'Skip to content'],
  'common.perDay': ['kuniga', 'в день', 'a day'],
  'common.perMonth': ['oyiga', 'в месяц', 'a month'],
  'common.perYear': ['yiliga', 'в год', 'a year'],
  'common.source': ['Manba', 'Источник', 'Source'],
  'common.close': ['Yopish', 'Закрыть', 'Close'],
  'common.retry': ['Qayta urinish', 'Повторить', 'Try again'],
  'common.loadFailed': [
    "Ma'lumotni yuklab bo'lmadi. Internet aloqasini tekshirib, qayta urining.",
    'Не удалось загрузить данные. Проверьте соединение и повторите.',
    'Couldn’t load the data. Check your connection and try again.',
  ],
  'common.notFound': ['Bunday biznes topilmadi.', 'Такой бизнес не найден.', 'No such business found.'],
  'common.toStart': ['Bosh sahifaga qaytish', 'Вернуться на главную', 'Back to the home page'],
  'common.example': ['Namuna', 'Пример', 'Example'],
  'common.months': ['oy', 'мес.', 'mo.'],

  'scale.expected': ['mijoz kutilmoqda', 'клиентов ожидается', 'customers expected'],
  'scale.expectedLabel': [
    'Kuniga kutilayotgan mijozlar soni',
    'Ожидаемое число клиентов в день',
    'Expected customers a day',
  ],
  'scale.bad': ['yomon kun', 'плохой день', 'bad day'],
  'scale.good': ['yaxshi kun', 'хороший день', 'good day'],
  'scale.breakEven': ['mijozdan boshlab zarar yo‘q', 'клиентов — уже без убытка', 'customers to break even'],
  'scale.breakEvenWithLoan': [
    'mijozdan boshlab kredit to‘lovi ham qoplanadi',
    'клиентов — хватает и на платёж по кредиту',
    'customers to cover the loan payment too',
  ],
  'scale.neverBreaksEven': [
    'Bu narx va xarajatlar bilan biznes hech qachon foydaga chiqmaydi.',
    'При такой цене и расходах бизнес не выходит в прибыль.',
    'At this price and these costs, the business never makes a profit.',
  ],
  'scale.zone.loss': ['zarar', 'убыток', 'loss'],
  'scale.zone.caution': ['foyda bor, kreditga yetmaydi', 'прибыль есть, на кредит не хватает', 'profit, but not enough for the loan'],
  'scale.zone.profit': ['foyda', 'прибыль', 'profit'],
}

export default common
