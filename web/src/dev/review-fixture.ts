// Development only: one whole review of the "sardor" persona (docs/SPEC-money.md, section 8) as
// the ordered events of section 5, so the canvas can be built and checked without the server.
// Loaded only by src/dev/use-review-fixture.ts, in a dev build, when the address asks for it.
// Every figure agrees with the others: 4 000 000 at 20% a year is 66 667 a month; 12% of
// 9 800 000 is 1 176 000; rent of 4 500 000 a month is 54 000 000 a year and 6 480 000 of tax.

import type { Lang } from '@/lib/api'
import type { ClassifiedRow, LabelledFigure, OfferFact, RecurringSeries, ReviewActivity, ReviewEvent, ScanRow } from '@/lib/events'
import { money, number, percent } from '@/lib/format'
import type { BankAccount, Category, Proposal, Receipt } from '@/lib/money'

const RUN = 1
type Words = [uz: string, ru: string, en: string]
const say = (lang: Lang, words: Words): string => words[lang === 'uz' ? 0 : lang === 'ru' ? 1 : 2]

// ---------------------------------------------------------------- the figures

const TOTAL_LINES = 214
const CARD = 19_284_400
const MIN_BALANCE = 6_420_000
const CUSHION = 2_400_000
const IDLE = Math.floor((MIN_BALANCE - CUSHION) / 100_000) * 100_000 // 4 000 000
const BEST_RATE = 20
const INTEREST_MONTH = Math.round((IDLE * BEST_RATE) / 100 / 12) // 66 667
const INTEREST_YEAR = Math.round((IDLE * BEST_RATE) / 100) // 800 000
const SALARY = 14_500_000
const RENT = 4_500_000
const RENT_SEEN = RENT * 3 // 13 500 000
const RENT_YEAR = RENT * 12 // 54 000 000
const RENT_TAX_YEAR = Math.round(RENT_YEAR * 0.12) // 6 480 000
const RENT_TAX_MONTH = Math.round(RENT * 0.12) // 540 000
const RENT_TAX_SEEN = Math.round(RENT_SEEN * 0.12) // 1 620 000
const TUITION = 9_800_000
const TUITION_BACK = Math.round(TUITION * 0.12) // 1 176 000
const SPOTIFY = 44_900
const YANDEX_PLUS = 39_000
const PAYMENTS = 1_350_000 + 620_000 + 410_000 // 2 380 000
const DSTI = PAYMENTS / SALARY // 0.164
const INCOME = SALARY + RENT // 19 000 000
const OUTFLOW = 13_870_000
const SCORE = 78

// ---------------------------------------------------------------- the statement

type Row = [id: number, date: string, counterparty: string, amount: number, direction: 'in' | 'out', category: string]

// A part of the 214 lines: the ones the run shows, in the statement's order.
const LINES: Row[] = [
  [1, '2026-09-01', 'Korzinka', 286_400, 'out', 'groceries'],
  [2, '2026-09-02', 'Yandex Go', 24_000, 'out', 'transport'],
  [3, '2026-09-03', 'Yandex Plus', YANDEX_PLUS, 'out', 'subscriptions'],
  [4, '2026-09-05', 'Orient Soft MChJ', SALARY, 'in', 'salary'],
  [5, '2026-09-05', 'Kapitalbank kredit', 1_350_000, 'out', 'loans'],
  [6, '2026-09-06', 'Onam', 1_000_000, 'out', 'family'],
  [7, '2026-09-07', 'Spotify', SPOTIFY, 'out', 'subscriptions'],

  [8, '2026-09-08', 'Uzum Nasiya', 620_000, 'out', 'instalments'],
  [9, '2026-09-10', 'Aziz T.', RENT, 'in', 'rent_income'],
  [10, '2026-09-12', 'TDIU kontrakt to‘lovi', TUITION, 'out', 'education'],
  [11, '2026-09-14', 'Netflix', 129_000, 'out', 'subscriptions'],
  [12, '2026-09-15', 'Alif Nasiya', 410_000, 'out', 'instalments'],
  [13, '2026-09-18', 'Express24', 96_000, 'out', 'delivery'],
  [14, '2026-09-21', 'Makro', 412_700, 'out', 'groceries'],

  [15, '2026-09-24', 'Beeline', 70_000, 'out', 'mobile_internet'],
  [16, '2026-09-27', 'Uzonline', 149_000, 'out', 'mobile_internet'],
  [17, '2026-10-03', 'Yandex Plus', YANDEX_PLUS, 'out', 'subscriptions'],
  [18, '2026-10-05', 'Orient Soft MChJ', SALARY, 'in', 'salary'],
  [19, '2026-10-05', 'Kapitalbank kredit', 1_350_000, 'out', 'loans'],
  [20, '2026-10-07', 'Spotify', SPOTIFY, 'out', 'subscriptions'],
  [21, '2026-10-08', 'Uzum Nasiya', 620_000, 'out', 'instalments'],

  [22, '2026-10-10', 'Aziz T.', RENT, 'in', 'rent_income'],
  [23, '2026-10-11', 'Havas', 198_300, 'out', 'groceries'],
  [24, '2026-10-14', 'Netflix', 129_000, 'out', 'subscriptions'],
  [25, '2026-10-15', 'Alif Nasiya', 410_000, 'out', 'instalments'],
  [26, '2026-10-17', 'Yandex Eats', 118_000, 'out', 'delivery'],
  [27, '2026-10-19', 'Hududgaz', 186_000, 'out', 'utilities'],
  [28, '2026-10-22', 'Oxymed dorixona', 64_500, 'out', 'health'],

  [29, '2026-10-25', 'Safia', 78_000, 'out', 'cafes'],
  [30, '2026-10-28', 'Terra Pro', 540_000, 'out', 'clothes'],
  [31, '2026-11-03', 'Yandex Plus', YANDEX_PLUS, 'out', 'subscriptions'],
  [32, '2026-11-05', 'Orient Soft MChJ', SALARY, 'in', 'salary'],
  [33, '2026-11-05', 'Kapitalbank kredit', 1_350_000, 'out', 'loans'],
  [34, '2026-11-06', 'Onam', 1_000_000, 'out', 'family'],
  [35, '2026-11-07', 'Spotify', SPOTIFY, 'out', 'subscriptions'],

  [36, '2026-11-08', 'Uzum Nasiya', 620_000, 'out', 'instalments'],
  [37, '2026-11-10', 'Aziz T.', RENT, 'in', 'rent_income'],
  [38, '2026-11-12', 'iTV', 35_000, 'out', 'subscriptions'],
  [39, '2026-11-14', 'Netflix', 129_000, 'out', 'subscriptions'],
  [40, '2026-11-15', 'Alif Nasiya', 410_000, 'out', 'instalments'],
  [41, '2026-11-17', 'Telegram Premium', 49_000, 'out', 'subscriptions'],
  [42, '2026-11-19', 'Korzinka', 331_900, 'out', 'groceries'],
]
const BATCH = 7
const DONE = [36, 72, 108, 144, 180, TOTAL_LINES]
const SORTED = [0.16, 0.33, 0.5, 0.66, 0.83, 0.99]

const SERIES: RecurringSeries[] = [
  { key: 'orient-soft', counterparty: 'Orient Soft MChJ', amount: SALARY, kind: 'income', times: 3 },
  { key: 'aziz-t', counterparty: 'Aziz T.', amount: RENT, kind: 'rent', times: 3 },
  { key: 'kapitalbank-kredit', counterparty: 'Kapitalbank kredit', amount: 1_350_000, kind: 'loan', times: 3 },
  { key: 'uzum-nasiya', counterparty: 'Uzum Nasiya', amount: 620_000, kind: 'instalment', times: 3 },
  { key: 'alif-nasiya', counterparty: 'Alif Nasiya', amount: 410_000, kind: 'instalment', times: 3 },
  { key: 'netflix', counterparty: 'Netflix', amount: 129_000, kind: 'subscription', times: 3 },
  { key: 'spotify', counterparty: 'Spotify', amount: SPOTIFY, kind: 'subscription', times: 3 },
  { key: 'yandex-plus', counterparty: 'Yandex Plus', amount: YANDEX_PLUS, kind: 'subscription', times: 3 },
]

const CATEGORY_NAMES: Record<string, Words> = {
  salary: ['Maosh', 'Зарплата', 'Salary'],
  rent_income: ['Ijara daromadi', 'Доход от аренды', 'Rent income'],
  groceries: ['Oziq-ovqat', 'Продукты', 'Groceries'],
  cafes: ['Kafe', 'Кафе', 'Cafés'],
  delivery: ['Yetkazib berish', 'Доставка', 'Delivery'],
  transport: ['Transport', 'Транспорт', 'Transport'],
  subscriptions: ['Obunalar', 'Подписки', 'Subscriptions'],
  mobile_internet: ['Aloqa va internet', 'Связь и интернет', 'Mobile & internet'],
  utilities: ['Kommunal', 'Коммунальные', 'Utilities'],
  health: ['Sog‘liq', 'Здоровье', 'Health'],
  education: ['Ta’lim', 'Образование', 'Education'],
  clothes: ['Kiyim', 'Одежда', 'Clothes'],
  family: ['Oila', 'Семья', 'Family'],
  instalments: ['Bo‘lib to‘lash', 'Рассрочка', 'Instalments'],
  loans: ['Kredit', 'Кредит', 'Loans'],
}

export function categories(lang: Lang): Category[] {
  return Object.entries(CATEGORY_NAMES).map(([id, words]) => ({ id, name: say(lang, words), icon: 'circle' }))
}

// ---------------------------------------------------------------- the web

const AS_OF = '2026-11-21'

interface Page {
  url: string
  domain: string
  title: string
  excerpt: string
  quote: string
  offer: OfferFact
}

// The pages are in Uzbek, as the banks write them.
const PAGES: Page[] = [
  {
    url: 'https://kapitalbank.uz/uz/individuals/deposits/erkin/',
    domain: 'kapitalbank.uz',
    title: '«Erkin» omonati — Kapitalbank',
    excerpt:
      '«Erkin» omonati: mablag‘ingiz har kuni ishlaydi. Yillik 20% stavka, foizlar har oy to‘lanadi. Omonatni istalgan vaqtda to‘ldirish va foizlarni yo‘qotmasdan qisman yoki to‘liq yechib olish mumkin.',
    quote: 'Yillik 20% stavka, foizlar har oy to‘lanadi. Omonatni istalgan vaqtda to‘ldirish va foizlarni yo‘qotmasdan qisman yoki to‘liq yechib olish mumkin.',
    offer: { id: 1, kind: 'deposit', bank: 'Kapitalbank', name: 'Erkin', rate: BEST_RATE, term_months: null, flexible: true, url: '', as_of: AS_OF, source: 'web' },
  },
  {
    url: 'https://tbcbank.uz/uz/product/deposits/',
    domain: 'tbcbank.uz',
    title: 'Omonatlar — TBC Bank',
    excerpt:
      '«Jamg‘arma» muddatsiz omonati: yillik 18%. Pulni ilovada bir zumda qo‘shing yoki yeching, foiz har kuni hisoblanadi. Eng kam summa belgilanmagan.',
    quote: '«Jamg‘arma» muddatsiz omonati: yillik 18%. Pulni ilovada bir zumda qo‘shing yoki yeching, foiz har kuni hisoblanadi.',
    offer: { id: 2, kind: 'deposit', bank: 'TBC Bank', name: 'Jamg‘arma', rate: 18, term_months: null, flexible: true, url: '', as_of: AS_OF, source: 'web' },
  },
  {
    url: 'https://anorbank.uz/uz/deposits/anor-plus/',
    domain: 'anorbank.uz',
    title: '«Anor Plus» omonati — ANORBANK',
    excerpt:
      '«Anor Plus» omonati: 13 oy muddatga yillik 23%. Foizlar har oy kartangizga o‘tkaziladi. Omonat muddatidan oldin yechilsa, foizlar qayta hisoblanadi.',
    quote: '«Anor Plus» omonati: 13 oy muddatga yillik 23%. Omonat muddatidan oldin yechilsa, foizlar qayta hisoblanadi.',
    offer: { id: 3, kind: 'deposit', bank: 'Anorbank', name: 'Anor Plus', rate: 23, term_months: 13, flexible: false, url: '', as_of: AS_OF, source: 'web' },
  },
  {
    url: 'https://hamkorbank.uz/uz/physical/deposits/qulay/',
    domain: 'hamkorbank.uz',
    title: '«Qulay» omonati — Hamkorbank',
    excerpt:
      '«Qulay» omonati 12 oyga yillik 21% daromad keltiradi. Omonatni to‘ldirish mumkin, muddatidan oldin qisman yechish ko‘zda tutilmagan.',
    quote: '«Qulay» omonati 12 oyga yillik 21% daromad keltiradi. Muddatidan oldin qisman yechish ko‘zda tutilmagan.',
    offer: { id: 4, kind: 'deposit', bank: 'Hamkorbank', name: 'Qulay', rate: 21, term_months: 12, flexible: false, url: '', as_of: AS_OF, source: 'web' },
  },
].map((page) => ({ ...page, offer: { ...page.offer, url: page.url } as OfferFact }))

const SEARCHES: { query: string; sites: string[]; pages: number[] }[] = [
  { query: 'Kapitalbank erkin omonat yillik foiz', sites: ['kapitalbank.uz'], pages: [0] },
  { query: 'muddatsiz omonat istalgan vaqtda yechish foiz 2026', sites: ['tbcbank.uz'], pages: [1] },
  { query: '12 oylik omonat eng yuqori foiz 2026', sites: ['anorbank.uz', 'hamkorbank.uz'], pages: [2, 3] },
]

// ---------------------------------------------------------------- the proposals

const P = { deposit: 1, spotify: 2, tuition: 3, rent: 4 } as const

function proposals(lang: Lang): Proposal[] {
  const m = (value: number) => money(value, lang)
  const month = say(lang, ['oyiga', 'в месяц', 'a month'])
  const base = { run_id: RUN, lane: 'personal' as const, language: lang, status: 'proposed' as const, created_at: '2026-11-21T10:04:00Z', decided_at: null }
  return [
    {
      ...base,
      id: P.deposit,
      kind: 'idle_deposit',
      title: say(lang, [
        `${m(IDLE)}ni erkin omonatga qo‘yib, ishlatish`,
        `Положить ${m(IDLE)} на гибкий вклад`,
        `Put ${m(IDLE)} to work in a flexible deposit`,
      ]),
      steps: {
        analysis: say(lang, [
          `So‘nggi 60 kunda kartangizdagi qoldiq ${m(MIN_BALANCE)}dan pastga tushmadi.`,
          `За последние 60 дней остаток на карте ни разу не опускался ниже ${m(MIN_BALANCE)}.`,
          `For the last 60 days your card never went below ${m(MIN_BALANCE)}.`,
        ]),
        understanding: say(lang, [
          `Shundan ${m(IDLE)} xarajatlaringiz uchun kerak emas: kartada zaxira sifatida ${m(CUSHION)} qoldiraman.`,
          `Из них ${m(IDLE)} не нужны на расходы: ${m(CUSHION)} оставляю на карте как запас.`,
          `${m(IDLE)} of it is not needed for your spending: I leave ${m(CUSHION)} on the card as a cushion.`,
        ]),
        decision: say(lang, [
          `O‘qigan 4 ta taklifim ichida pulni istalgan kuni yechsa bo‘ladigan omonatlardan eng yuqorisi Kapitalbankning «Erkin» omonati: yillik ${BEST_RATE}%, oyiga taxminan ${m(INTEREST_MONTH)}.`,
          `Из 4 прочитанных предложений больше всего среди вкладов со снятием в любой день даёт «Erkin» в Kapitalbank: ${BEST_RATE}% годовых, около ${m(INTEREST_MONTH)} в месяц.`,
          `Of the 4 offers I read, Kapitalbank’s “Erkin” pays the most among deposits you can take money out of any day: ${BEST_RATE}% a year, about ${m(INTEREST_MONTH)} a month.`,
        ]),
        action: say(lang, [
          `Mashq bankida omonat ochaman va kartangizdan ${m(IDLE)} o‘tkazaman. 15 daqiqa ichida bekor qilishingiz mumkin.`,
          `Открою вклад в учебном банке и переведу ${m(IDLE)} с карты. В течение 15 минут это можно отменить.`,
          `I open the deposit in the practice bank and move ${m(IDLE)} from your card. You can undo it within 15 minutes.`,
        ]),
      },
      impact_monthly: INTEREST_MONTH,
      impact_yearly: INTEREST_YEAR,
      impact_label: `+${m(INTEREST_MONTH)} ${month}`,
      risks: [
        say(lang, [
          'Bank foizni o‘zgartirishi mumkin; sahifasini har oy tekshiraman.',
          'Банк может изменить ставку; я проверяю его страницу каждый месяц.',
          'The bank can change the rate; I check its page every month.',
        ]),
      ],
      evidence: {
        txn_ids: [],
        fact_ids: [],
        offer_ids: [1],
        figures: [{ label: say(lang, ['60 kundagi eng past qoldiq', 'Минимум за 60 дней', 'Lowest balance in 60 days']), value: MIN_BALANCE, unit: 'som' }],
      },
      action: { type: 'open_deposit', params: { offer_id: 1, amount: IDLE, from: 'card' } },
      tier: 'ask',
      confidence: 'high',
      author: 'agent',
    },
    {
      ...base,
      id: P.spotify,
      kind: 'subscription_overlap',
      title: say(lang, [
        'Musiqa uchun ikki marta to‘lamaslik: Spotify’ni to‘xtatish',
        'Не платить за музыку дважды: отключить Spotify',
        'Stop paying twice for music: cancel Spotify',
      ]),
      steps: {
        analysis: say(lang, [
          `Har oy Yandex Plus uchun ${m(YANDEX_PLUS)} va Spotify uchun ${m(SPOTIFY)} to‘laysiz.`,
          `Каждый месяц вы платите ${m(YANDEX_PLUS)} за Yandex Plus и ${m(SPOTIFY)} за Spotify.`,
          `Every month you pay ${m(YANDEX_PLUS)} for Yandex Plus and ${m(SPOTIFY)} for Spotify.`,
        ]),
        understanding: say(lang, [
          'Yandex Plus tarkibida musiqa bor, ya’ni ikkalasi bir xil narsani beradi.',
          'В Yandex Plus уже входит музыка, так что обе подписки дают одно и то же.',
          'Yandex Plus already includes music, so the two cover the same thing.',
        ]),
        decision: say(lang, [
          `Spotify’ni to‘xtatib, Yandex Plus’ni qoldirsangiz, oyiga ${m(SPOTIFY)}, yiliga ${m(SPOTIFY * 12)} bo‘shaydi.`,
          `Если отключить Spotify и оставить Yandex Plus, освободится ${m(SPOTIFY)} в месяц, ${m(SPOTIFY * 12)} в год.`,
          `Stopping Spotify and keeping Yandex Plus frees ${m(SPOTIFY)} a month, ${m(SPOTIFY * 12)} a year.`,
        ]),
        action: say(lang, [
          'Mashq bankida Spotify to‘lovini to‘xtataman. 7-dekabrdagi navbatdagi to‘lov o‘tmaydi.',
          'Остановлю платёж Spotify в учебном банке. Следующее списание, 7 декабря, не пройдёт.',
          'I stop the Spotify payment in the practice bank. The next charge, on 7 December, will not go through.',
        ]),
      },
      impact_monthly: SPOTIFY,
      impact_yearly: SPOTIFY * 12,
      impact_label: `+${m(SPOTIFY)} ${month}`,
      risks: [
        say(lang, [
          'Spotify’dagi pleylistlaringiz o‘sha yerda qoladi: obunasiz ular reklama bilan ijro etiladi.',
          'Ваши плейлисты останутся в Spotify: без подписки они играют с рекламой.',
          'Your playlists stay in Spotify: without the subscription they play with ads.',
        ]),
      ],
      evidence: { txn_ids: [3, 7, 17, 20, 31, 35], fact_ids: [], offer_ids: [], figures: [] },
      action: { type: 'cancel_subscription', params: { recurring_key: 'spotify' } },
      tier: 'ask',
      confidence: 'high',
      author: 'agent',
    },
    {
      ...base,
      id: P.tuition,
      kind: 'tuition_refund',
      title: say(lang, [
        `Kontrakt to‘lovi uchun ${m(TUITION_BACK)} soliqni qaytarib olish`,
        `Вернуть ${m(TUITION_BACK)} налога за обучение`,
        `Get ${m(TUITION_BACK)} of tax back for tuition`,
      ]),
      steps: {
        analysis: say(lang, [
          `12-sentabrda TDIUga kontrakt uchun ${m(TUITION)} to‘lagansiz.`,
          `12 сентября вы заплатили TDIU ${m(TUITION)} за обучение.`,
          `On 12 September you paid ${m(TUITION)} to TDIU for tuition.`,
        ]),
        understanding: say(lang, [
          'Oliy ta’lim kontrakti uchun to‘langan pul daromad solig‘idan ozod, ish beruvchingiz esa maoshingizning shu qismidan 12% ushlab bo‘lgan.',
          'Деньги, уплаченные за обучение в вузе, не облагаются налогом на доходы, а работодатель уже удержал 12% с этой части зарплаты.',
          'Money paid for university tuition is free of income tax, and your employer has already withheld 12% from this part of your salary.',
        ]),
        decision: say(lang, [
          `${number(TUITION)} ning 12 foizi ${m(TUITION_BACK)}; bu yil maoshingizdan ushlangan soliq bundan ko‘p, demak summa to‘liq qaytishi mumkin.`,
          `12% от ${number(TUITION)} — это ${m(TUITION_BACK)}; налога с вашей зарплаты в этом году удержано больше, значит, вернуть можно всю сумму.`,
          `12% of ${number(TUITION)} is ${m(TUITION_BACK)}; more tax than that was withheld from your salary this year, so the whole amount can come back.`,
        ]),
        action: say(lang, [
          'Qaytarish arizasi uchun ma’lumotlarni tayyorlayman. Tekshirib, my.soliq.uz orqali o‘zingiz yuborasiz.',
          'Подготовлю данные для заявления на возврат. Вы проверите и сами отправите через my.soliq.uz.',
          'I prepare the data for the refund claim. You check it and send it through my.soliq.uz yourself.',
        ]),
      },
      impact_monthly: 0,
      impact_yearly: TUITION_BACK,
      impact_label: say(lang, [`+${m(TUITION_BACK)}, bir marta`, `+${m(TUITION_BACK)}, разово`, `+${m(TUITION_BACK)}, once`]),
      risks: [
        say(lang, [
          'Soliq idorasi shartnoma va to‘lov kvitansiyasini so‘raydi.',
          'Налоговая попросит договор и квитанцию об оплате.',
          'The tax office asks for the contract and the payment receipt.',
        ]),
      ],
      evidence: {
        txn_ids: [10],
        fact_ids: [],
        offer_ids: [],
        figures: [{ label: say(lang, ['Kontrakt to‘lovi', 'Оплата обучения', 'Tuition paid']), value: TUITION, unit: 'som' }],
      },
      action: { type: 'prepare_declaration', params: { year: 2026, kind: 'tuition' } },
      tier: 'ask',
      confidence: 'medium',
      author: 'rules',
    },
    {
      ...base,
      id: P.rent,
      kind: 'rent_declaration',
      title: say(lang, [
        'Ijara daromadini deklaratsiya qilish va solig‘ini ajratib qo‘yish',
        'Задекларировать доход от аренды и отложить налог',
        'Declare the rent income and set its tax aside',
      ]),
      steps: {
        analysis: say(lang, [
          `Aziz T. har oyning 10-sanalarida «ijara» izohi bilan ${m(RENT)} yuboradi: uch oyda ${m(RENT_SEEN)}.`,
          `Aziz T. присылает вам ${m(RENT)} примерно 10-го числа каждого месяца с пометкой «ijara»: ${m(RENT_SEEN)} за три месяца.`,
          `Aziz T. sends you ${m(RENT)} around the 10th of each month with the note “ijara”: ${m(RENT_SEEN)} in three months.`,
        ]),
        understanding: say(lang, [
          'Jismoniy shaxs olgan ijara haqidan 12% soliq to‘lanadi. Ko‘chirmangizda bunday soliq to‘lovini ko‘rmadim.',
          'С аренды, которую получает физлицо, платят 12% налога. В вашей выписке такого платежа я не вижу.',
          'Rent a person receives is taxed at 12%. I see no tax payment for it in your statement.',
        ]),
        decision: say(lang, [
          `Olingan summadan soliq ${m(RENT_TAX_SEEN)}; shu ijara bilan bu oyiga ${m(RENT_TAX_MONTH)}. 2026-yil deklaratsiyasi 2027-yil 1-aprelgacha topshiriladi.`,
          `Налог с уже полученного — ${m(RENT_TAX_SEEN)}; при такой аренде это ${m(RENT_TAX_MONTH)} в месяц. Декларация за 2026 год подаётся до 1 апреля 2027 года.`,
          `The tax on what you have received is ${m(RENT_TAX_SEEN)}; at this rent it is ${m(RENT_TAX_MONTH)} a month. The declaration for 2026 is due by 1 April 2027.`,
        ]),
        action: say(lang, [
          `Deklaratsiya ma’lumotlarini tayyorlayman va mashq bankida «Soliq» jamg‘armasini ochib, kartangizdan ${m(RENT_TAX_SEEN)} o‘tkazaman.`,
          `Подготовлю данные для декларации и открою в учебном банке копилку «Налог», переведя в неё ${m(RENT_TAX_SEEN)} с карты.`,
          `I prepare the declaration data and open a “Tax” pot in the practice bank with ${m(RENT_TAX_SEEN)} from your card.`,
        ]),
      },
      impact_monthly: 0,
      impact_yearly: 0,
      impact_label: say(lang, [`soliqqa oyiga ${m(RENT_TAX_MONTH)}`, `${m(RENT_TAX_MONTH)} в месяц на налог`, `${m(RENT_TAX_MONTH)} a month for tax`]),
      risks: [
        say(lang, [
          '1-apreldan keyin topshirilgan deklaratsiya uchun jarima bor.',
          'За декларацию, поданную после 1 апреля, полагается штраф.',
          'A declaration filed after 1 April brings a fine.',
        ]),
      ],
      evidence: {
        txn_ids: [9, 22, 37],
        fact_ids: [],
        offer_ids: [],
        figures: [{ label: say(lang, ['Yillik ijara', 'Аренда за год', 'Rent a year']), value: RENT_YEAR, unit: 'som' }],
      },
      action: { type: 'prepare_declaration', params: { year: 2026, kind: 'rent' } },
      tier: 'ask',
      confidence: 'high',
      author: 'rules',
    },
  ]
}

// ---------------------------------------------------------------- the run

/** An activity line before it gets its run. */
type Line = ReviewActivity extends infer A ? (A extends unknown ? Omit<A, 'run_id'> : never) : never

/** The whole review, in order, with texts in `lang` (as the server writes them for a run). */
export function reviewEvents(lang: Lang): ReviewEvent[] {
  const out: ReviewEvent[] = []
  let id = 0
  const push = (event: Omit<ReviewEvent, 'id'>) => out.push({ ...event, id: ++id } as ReviewEvent)
  const act = (data: Line) => push({ type: 'run.activity', data: { ...data, run_id: RUN } as ReviewActivity })
  const step = (name: string) => push({ type: 'run.step', data: { run_id: RUN, step: name } })
  const m = (value: number) => money(value, lang)

  push({
    type: 'run.started',
    data: {
      run_id: RUN,
      kind: 'review',
      mode: 'ai',
      steps: [
        { id: 'read', label: say(lang, ['O‘qish', 'Чтение', 'Read']) },
        { id: 'sort', label: say(lang, ['Saralash', 'Разбор', 'Sort']) },
        { id: 'research', label: say(lang, ['Izlash', 'Поиск', 'Research']) },
        { id: 'calc', label: say(lang, ['Hisob', 'Расчёт', 'Count']) },
        { id: 'propose', label: say(lang, ['Taklif', 'Предложения', 'Propose']) },
      ],
    },
  })

  // 1. Read.
  step('read')
  act({
    kind: 'note',
    text: say(lang, [
      'Sardor, karta ko‘chirmangizdan boshlayman: 1-sentabrdan 20-noyabrgacha.',
      'Сардор, начну с выписки по карте: с 1 сентября по 20 ноября.',
      'Sardor, I’m starting with your card statement: 1 September to 20 November.',
    ]),
  })
  for (let batch = 0; batch < DONE.length; batch++) {
    const rows: ScanRow[] = LINES.slice(batch * BATCH, (batch + 1) * BATCH).map(([rowId, date, counterparty, amount, direction]) => ({
      id: rowId,
      date,
      counterparty,
      amount,
      direction,
    }))
    act({
      kind: 'scan',
      topic: 'statement',
      text: say(lang, [`Ko‘chirmani o‘qiyapman: ${DONE[batch]} / ${TOTAL_LINES}`, `Читаю выписку: ${DONE[batch]} из ${TOTAL_LINES}`, `Reading the statement: ${DONE[batch]} of ${TOTAL_LINES}`]),
      rows,
      done: DONE[batch],
      total: TOTAL_LINES,
    })
  }

  // 2. Sort.
  step('sort')
  for (let batch = 0; batch < SORTED.length; batch++) {
    const rows: ClassifiedRow[] = LINES.slice(batch * BATCH, (batch + 1) * BATCH).map(([rowId, , counterparty, , , category]) => ({
      id: rowId,
      category,
      lane: 'personal',
      confidence: counterparty === 'Aziz T.' ? 0.62 : 0.96,
    }))
    act({
      kind: 'classify',
      topic: 'statement',
      text: say(lang, [`Saralayapman: ${percent(SORTED[batch])}`, `Разбираю: ${percent(SORTED[batch])}`, `Sorting: ${percent(SORTED[batch])}`]),
      rows,
      sorted_share: SORTED[batch],
    })
  }
  act({
    kind: 'recurring',
    topic: 'statement',
    text: say(lang, [
      `Har oy takrorlanadigan ${SERIES.length} ta to‘lovni topdim.`,
      `Нашла ${SERIES.length} платежей, которые повторяются каждый месяц.`,
      `I found ${SERIES.length} payments that repeat every month.`,
    ]),
    series: SERIES,
  })
  act({
    kind: 'ask',
    topic: 'statement',
    text: say(lang, [
      `Aziz T. har oy «ijara» izohi bilan ${m(RENT)} yuboradi. Bu siz ijaraga bergan joy uchun to‘lovmi?`,
      `Aziz T. каждый месяц присылает ${m(RENT)} с пометкой «ijara». Это плата за жильё, которое вы сдаёте?`,
      `Aziz T. sends you ${m(RENT)} every month with the note “ijara”. Is this rent for a place you let?`,
    ]),
    question_id: 'q-rent',
    txn_id: 37,
    options: [
      { id: 'rent', label: say(lang, ['Ha, ijara', 'Да, аренда', 'Yes, rent']) },
      { id: 'debt', label: say(lang, ['Qarz qaytyapti', 'Возврат долга', 'A debt coming back']) },
      { id: 'other', label: say(lang, ['Boshqa narsa', 'Другое', 'Something else']) },
    ],
  })

  // 3. Research.
  step('research')
  for (const search of SEARCHES) {
    act({
      kind: 'search',
      topic: 'web',
      text: say(lang, [`Qidiryapman: ${search.query}`, `Ищу: ${search.query}`, `Searching: ${search.query}`]),
      query: search.query,
      sites: search.sites,
    })
    for (const index of search.pages) {
      const page = PAGES[index]
      act({
        kind: 'read',
        topic: 'web',
        text: say(lang, [`O‘qiyapman: ${page.domain}`, `Читаю: ${page.domain}`, `Reading: ${page.domain}`]),
        url: page.url,
        domain: page.domain,
        title: page.title,
        excerpt: page.excerpt,
        trusted: true,
      })
      act({
        kind: 'offer',
        topic: 'offers',
        text: say(lang, [
          `${page.offer.bank}: «${page.offer.name}», yillik ${page.offer.rate}%`,
          `${page.offer.bank}: «${page.offer.name}», ${page.offer.rate}% годовых`,
          `${page.offer.bank}: “${page.offer.name}”, ${page.offer.rate}% a year`,
        ]),
        offer: page.offer,
        quote: page.quote,
      })
    }
  }

  // 4. Count.
  step('calc')
  const calc = (tool: string, text: Words, figures: (LabelledFigure & { words: Words })[]) =>
    act({
      kind: 'calc',
      topic: 'calc',
      text: say(lang, text),
      tool,
      figures: figures.map(({ words, ...figure }) => ({ ...figure, label: say(lang, words) })),
    })
  const figure = (key: string, words: Words, value: number, unit: string, effect?: '+' | '-') => ({ key, label: '', words, value, unit, ...(effect ? { effect } : {}) })

  calc(
    'spending.summary',
    [
      `O‘rtacha har oy ${m(INCOME)} kiradi va ${m(OUTFLOW)} chiqadi.`,
      `В среднем за месяц приходит ${m(INCOME)} и уходит ${m(OUTFLOW)}.`,
      `On average ${m(INCOME)} comes in each month and ${m(OUTFLOW)} goes out.`,
    ],
    [
      figure('income_monthly', ['Oylik kirim', 'Приход в месяц', 'Comes in a month'], INCOME, 'som'),
      figure('outflow_monthly', ['Oylik chiqim', 'Расход в месяц', 'Goes out a month'], OUTFLOW, 'som'),
      figure('savings_rate', ['Ortib qoladi', 'Остаётся', 'Left over'], (INCOME - OUTFLOW) / INCOME, 'share'),
    ],
  )
  calc(
    'recurring.overlaps',
    [
      `Yandex Plus tarkibida musiqa bor, siz esa Spotify uchun ham to‘laysiz: bir xil narsaga oyiga ${m(SPOTIFY)}.`,
      `В Yandex Plus уже есть музыка, а вы платите ещё и за Spotify: ${m(SPOTIFY)} в месяц за то же самое.`,
      `Yandex Plus already includes music, and you also pay for Spotify: ${m(SPOTIFY)} a month for the same thing.`,
    ],
    [
      figure('bundle', ['Yandex Plus (musiqa bilan)', 'Yandex Plus (с музыкой)', 'Yandex Plus (with music)'], YANDEX_PLUS, 'som'),
      figure('single', ['Spotify', 'Spotify', 'Spotify'], SPOTIFY, 'som'),
      figure('overlap', ['Bir xil narsaga, oyiga', 'За одно и то же, в месяц', 'For the same thing, a month'], SPOTIFY, 'som'),
    ],
  )
  calc(
    'idle.idle_balance',
    [
      `${m(IDLE)} 60 kundan beri kartangizda qimirlamay turibdi.`,
      `${m(IDLE)} лежат на карте без движения уже 60 дней.`,
      `${m(IDLE)} has not moved from your card for 60 days.`,
    ],
    [
      figure('min_balance', ['60 kundagi eng pasti', 'Минимум за 60 дней', 'Lowest in 60 days'], MIN_BALANCE, 'som'),
      figure('cushion', ['Kartadagi zaxira', 'Запас на карте', 'Cushion on the card'], CUSHION, 'som'),
      figure('idle', ['Ishlamayotgan pul', 'Деньги без дела', 'Money not working'], IDLE, 'som'),
    ],
  )
  calc(
    'deposit.project',
    [
      `Yillik ${BEST_RATE}% bilan ${m(IDLE)} oyiga ${m(INTEREST_MONTH)} beradi.`,
      `${m(IDLE)} под ${BEST_RATE}% годовых — это ${m(INTEREST_MONTH)} в месяц.`,
      `${m(IDLE)} at ${BEST_RATE}% a year is ${m(INTEREST_MONTH)} a month.`,
    ],
    [
      figure('amount', ['Summa', 'Сумма', 'Amount'], IDLE, 'som'),
      figure('rate', ['Yillik stavka', 'Ставка в год', 'Rate a year'], BEST_RATE, 'percent'),
      figure('monthly_interest', ['Oyiga foiz', 'Проценты в месяц', 'Interest a month'], INTEREST_MONTH, 'som'),
      figure('total_interest', ['12 oyda', 'За 12 месяцев', 'In 12 months'], INTEREST_YEAR, 'som'),
    ],
  )
  calc(
    'debt.load',
    [
      `Kredit va bo‘lib to‘lashlarga oyiga ${m(PAYMENTS)} ketadi: maoshingizning ${percent(DSTI, 1)} qismi.`,
      `На кредит и рассрочки уходит ${m(PAYMENTS)} в месяц: ${percent(DSTI, 1)} зарплаты.`,
      `Your loan and instalments take ${m(PAYMENTS)} a month: ${percent(DSTI, 1)} of your salary.`,
    ],
    [
      figure('dsti_confirmed', ['Maoshdan to‘lovlarga ketadi', 'Доля зарплаты на платежи', 'Share of salary going to payments'], DSTI, 'share'),
      figure('cap', ['Banklar chegarasi', 'Предел банков', 'Banks’ limit'], 0.5, 'share'),
      figure('payments', ['Oylik to‘lovlar', 'Платежи в месяц', 'Payments a month'], PAYMENTS, 'som'),
      figure('room_payment_confirmed', ['Yana sig‘adigan to‘lov', 'Ещё помещается платёж', 'Room for another payment'], 0.5 * SALARY - PAYMENTS, 'som'),
    ],
  )
  calc(
    'score.estimate',
    [
      `Bank sizni qanday ko‘rishi bo‘yicha mening bahom: 100 dan ${SCORE}.`,
      `Моя оценка того, как вас увидит банк: ${SCORE} из 100.`,
      `My estimate of how a bank would see you: ${SCORE} of 100.`,
    ],
    [
      figure('points', ['Taxminiy ball', 'Оценочный балл', 'Estimated score'], SCORE, 'points'),
      figure('on_time_share', ['To‘lovlar o‘z vaqtida', 'Платежи вовремя', 'Payments on time'], 1, 'share', '+'),
      figure('dsti', ['Qarz yuki', 'Долговая нагрузка', 'Debt load'], DSTI, 'share', '+'),
      figure('income_confirmed_share', ['Tasdiqlangan daromad', 'Подтверждённый доход', 'Confirmed income'], SALARY / INCOME, 'share', '+'),
      figure('income_months', ['Daromad tarixi', 'История дохода', 'Income history'], 3, 'months', '-'),
    ],
  )
  act({
    kind: 'tax',
    topic: 'tax',
    text: say(lang, [
      `Ijara har oy kelyapti, undan soliq to‘langanini ko‘rmadim: yiliga ${m(RENT_YEAR)}ning 12 foizi ${m(RENT_TAX_YEAR)}.`,
      `Аренда приходит каждый месяц, а налога с неё я не вижу: 12% от ${m(RENT_YEAR)} в год — это ${m(RENT_TAX_YEAR)}.`,
      `Rent comes in every month and I see no tax paid on it: 12% of ${m(RENT_YEAR)} a year is ${m(RENT_TAX_YEAR)}.`,
    ]),
    finding: { kind: 'rent_undeclared', base: RENT_YEAR, tax: RENT_TAX_YEAR, due: '2027-04-01' },
    rule: {
      label: say(lang, [
        'Soliq kodeksi, 381-modda: jismoniy shaxsning ijara daromadidan 12%.',
        'Налоговый кодекс, ст. 381: доход физлица от аренды облагается по ставке 12%.',
        'Tax Code, art. 381: a person’s rent income is taxed at 12%.',
      ]),
      source: 'https://lex.uz/docs/4674902',
    },
  })
  act({
    kind: 'tax',
    topic: 'tax',
    text: say(lang, [
      `Kontrakt uchun ${m(TUITION)} to‘lagansiz: uning 12 foizi, ${m(TUITION_BACK)}, qaytishi mumkin.`,
      `Вы заплатили ${m(TUITION)} за обучение: 12% от этой суммы, ${m(TUITION_BACK)}, можно вернуть.`,
      `You paid ${m(TUITION)} for tuition: 12% of it, ${m(TUITION_BACK)}, can come back.`,
    ]),
    finding: { kind: 'tuition_refund', base: TUITION, tax: TUITION_BACK, due: '2027-04-01' },
    rule: {
      label: say(lang, [
        'Soliq kodeksi, 378-modda: oliy ta’lim uchun to‘langan summa soliqqa tortilmaydi.',
        'Налоговый кодекс, ст. 378: суммы на оплату высшего образования не облагаются.',
        'Tax Code, art. 378: money paid for higher education is not taxed.',
      ]),
      source: 'https://lex.uz/docs/4674902',
    },
  })

  // 5. Propose.
  step('propose')
  act({
    kind: 'note',
    text: say(lang, [
      'Raqamlar tayyor. To‘rtta narsa e’tiboringizga arziydi.',
      'Цифры готовы. Четыре вещи стоят вашего внимания.',
      'I have the figures. Four things are worth your attention.',
    ]),
  })
  for (const proposal of proposals(lang)) {
    push({ type: 'proposal.created', data: { proposal } })
    act({ kind: 'propose', topic: 'proposals', text: proposal.title, proposal_id: proposal.id })
  }
  push({ type: 'run.finished', data: { run_id: RUN, kind: 'review', mode: 'ai', status: 'done', detail: '', cost_usd: null, seconds: 92 } })
  return out
}

// ---------------------------------------------------------------- the practice bank

/** The accounts after the proposals in `applied` have been carried out. */
export function accounts(lang: Lang, applied: number[]): BankAccount[] {
  let card = CARD
  const list: BankAccount[] = []
  if (applied.includes(P.deposit)) {
    card -= IDLE
    list.push({ id: 2, kind: 'deposit', name: 'Erkin', bank: 'Kapitalbank', balance: IDLE, rate: BEST_RATE, opened_on: AS_OF, status: 'open' })
  }
  if (applied.includes(P.rent)) {
    card -= RENT_TAX_SEEN
    list.push({ id: 3, kind: 'pot', name: say(lang, ['Soliq', 'Налог', 'Tax']), bank: '', balance: RENT_TAX_SEEN, rate: null, opened_on: AS_OF, status: 'open' })
  }
  return [
    { id: 1, kind: 'card', name: say(lang, ['Asosiy karta', 'Основная карта', 'Main card']), bank: '', balance: card, rate: null, opened_on: '2024-03-11', status: 'open' },
    ...list,
  ]
}

export interface Op {
  type: 'approve' | 'decline' | 'undo'
  proposalId: number
  actionId: number
}

/** Seconds per step, as the server paces an action. */
const STEP_MS = 700

/** False for drafts: nothing to undo. */
export function undoable(proposalId: number): boolean {
  return proposalId !== P.tuition
}

function actionOf(proposalId: number, lang: Lang, applied: number[]): { type: string; title: string; steps: string[]; receipt: Receipt } {
  const m = (value: number) => money(value, lang)
  const card = accounts(lang, applied)[0].balance
  const reference = `PB-261121-${String(proposalId).padStart(4, '0')}`
  switch (proposalId) {
    case P.deposit:
      return {
        type: 'open_deposit',
        title: say(lang, [`«Erkin» omonatini ${m(IDLE)} bilan ochish`, `Открыть вклад «Erkin» на ${m(IDLE)}`, `Open the “Erkin” deposit with ${m(IDLE)}`]),
        steps: [
          say(lang, [`Kartani tekshiraman: ${m(card)} bor`, `Проверяю карту: доступно ${m(card)}`, `I check the card: ${m(card)} available`]),
          say(lang, [
            `Kapitalbankda yillik ${BEST_RATE}% bilan «Erkin» omonatini ochaman`,
            `Открываю «Erkin» в Kapitalbank под ${BEST_RATE}% годовых`,
            `I open “Erkin” at Kapitalbank at ${BEST_RATE}% a year`,
          ]),
          say(lang, [`Kartadan omonatga ${m(IDLE)} o‘tkazaman`, `Перевожу ${m(IDLE)} с карты на вклад`, `I move ${m(IDLE)} from the card to the deposit`]),
          say(lang, ['Kvitansiya yozaman', 'Оформляю квитанцию', 'I write the receipt']),
        ],
        receipt: {
          title: say(lang, ['Omonat ochildi', 'Вклад открыт', 'Deposit opened']),
          lines: [
            { label: say(lang, ['Omonat', 'Вклад', 'Deposit']), value: 'Kapitalbank · Erkin' },
            { label: say(lang, ['Summa', 'Сумма', 'Amount']), value: m(IDLE) },
            { label: say(lang, ['Stavka', 'Ставка', 'Rate']), value: say(lang, [`yillik ${BEST_RATE}%`, `${BEST_RATE}% годовых`, `${BEST_RATE}% a year`]) },
            { label: say(lang, ['Oyiga foiz', 'Проценты в месяц', 'Interest a month']), value: `≈ ${m(INTEREST_MONTH)}` },
          ],
          reference,
        },
      }
    case P.spotify:
      return {
        type: 'cancel_subscription',
        title: say(lang, ['Spotify to‘lovini to‘xtatish', 'Остановить платёж Spotify', 'Stop the Spotify payment']),
        steps: [
          say(lang, [
            `Oylik to‘lovni topaman: Spotify, har oyning 7-sanasida ${m(SPOTIFY)}`,
            `Нахожу ежемесячный платёж: Spotify, ${m(SPOTIFY)} 7-го числа`,
            `I find the monthly payment: Spotify, ${m(SPOTIFY)} on the 7th`,
          ]),
          say(lang, ['Uni mashq bankida to‘xtataman', 'Останавливаю его в учебном банке', 'I stop it in the practice bank']),
          say(lang, ['Tekshiraman: 7-dekabrdagi to‘lov o‘tmaydi', 'Проверяю: списание 7 декабря не пройдёт', 'I check: the charge on 7 December will not go through']),
        ],
        receipt: {
          title: say(lang, ['Obuna to‘xtatildi', 'Подписка остановлена', 'Subscription stopped']),
          lines: [
            { label: say(lang, ['Obuna', 'Подписка', 'Subscription']), value: 'Spotify' },
            { label: say(lang, ['Oyiga edi', 'Было в месяц', 'Was, a month']), value: m(SPOTIFY) },
            { label: say(lang, ['Navbatdagi to‘lov', 'Следующее списание', 'Next charge']), value: say(lang, ['07.12.2026, to‘xtatildi', '07.12.2026, остановлено', '07.12.2026, stopped']) },
          ],
          reference,
        },
      }
    case P.tuition:
      return {
        type: 'prepare_declaration',
        title: say(lang, [
          'Kontrakt uchun soliqni qaytarish arizasini tayyorlash',
          'Подготовить заявление на возврат налога за обучение',
          'Prepare the tuition refund claim',
        ]),
        steps: [
          say(lang, [`To‘lovni olaman: 12-sentabr, TDIUga ${m(TUITION)}`, `Беру платёж: ${m(TUITION)} в TDIU 12 сентября`, `I take the payment: ${m(TUITION)} to TDIU on 12 September`]),
          say(lang, [
            '2026-yilda maoshingizdan ushlangan soliqni jamlayman',
            'Суммирую налог, удержанный с зарплаты в 2026 году',
            'I add up the tax withheld from your salary in 2026',
          ]),
          say(lang, [
            `Ariza ma’lumotlarini to‘ldiraman: qaytariladigan summa ${m(TUITION_BACK)}`,
            `Заполняю данные заявления: к возврату ${m(TUITION_BACK)}`,
            `I fill in the claim data: ${m(TUITION_BACK)} to return`,
          ]),
          say(lang, ['To‘plamni my.soliq.uz uchun saqlayman', 'Сохраняю пакет для my.soliq.uz', 'I save the pack for my.soliq.uz']),
        ],
        receipt: {
          title: say(lang, ['Qaytarish arizasi tayyor', 'Заявление на возврат готово', 'Refund claim ready']),
          lines: [
            { label: say(lang, ['Kontrakt to‘lovi', 'Оплата обучения', 'Tuition paid']), value: m(TUITION) },
            { label: say(lang, ['Qaytadi (12%)', 'К возврату (12%)', 'To return (12%)']), value: m(TUITION_BACK) },
            { label: say(lang, ['Fayl', 'Файл', 'File']), value: 'tuition-refund-2026.xlsx' },
          ],
          reference,
        },
      }
    default:
      return {
        type: 'prepare_declaration',
        title: say(lang, [
          'Ijara deklaratsiyasi va «Soliq» jamg‘armasini tayyorlash',
          'Подготовить декларацию по аренде и копилку «Налог»',
          'Prepare the rent declaration and the “Tax” pot',
        ]),
        steps: [
          say(lang, [
            `Olingan ijarani yig‘aman: 3 ta to‘lov, ${m(RENT_SEEN)}`,
            `Собираю полученную аренду: 3 платежа, ${m(RENT_SEEN)}`,
            `I gather the rent received: 3 payments, ${m(RENT_SEEN)}`,
          ]),
          say(lang, [
            '2026-yil deklaratsiyasi ma’lumotlarini to‘ldiraman',
            'Заполняю данные декларации за 2026 год',
            'I fill in the declaration data for 2026',
          ]),
          say(lang, ['Mashq bankida «Soliq» jamg‘armasini ochaman', 'Открываю копилку «Налог» в учебном банке', 'I open the “Tax” pot in the practice bank']),
          say(lang, [`Unga kartadan ${m(RENT_TAX_SEEN)} o‘tkazaman`, `Перевожу в неё ${m(RENT_TAX_SEEN)} с карты`, `I move ${m(RENT_TAX_SEEN)} from the card into it`]),
        ],
        receipt: {
          title: say(lang, ['Deklaratsiya tayyor, soliq ajratildi', 'Декларация готова, налог отложен', 'Declaration ready, tax set aside']),
          lines: [
            { label: say(lang, ['Olingan ijara', 'Получено аренды', 'Rent received']), value: m(RENT_SEEN) },
            { label: say(lang, ['Soliq, 12%', 'Налог, 12%', 'Tax at 12%']), value: m(RENT_TAX_SEEN) },
            { label: say(lang, ['«Soliq» jamg‘armasida', 'В копилке «Налог»', 'In the “Tax” pot']), value: m(RENT_TAX_SEEN) },
            { label: say(lang, ['Topshirish muddati', 'Подать до', 'Declare by']), value: '01.04.2027' },
          ],
          reference,
        },
      }
  }
}

/**
 * What the server sends after a decision, each with its delay in ms: an approval runs the action
 * step by step; a decline or an undo is one moment. `applied`: proposals already carried out.
 */
export function script(op: Op, lang: Lang, applied: number[], firstId: number): { at: number; event: ReviewEvent }[] {
  const out: { at: number; event: ReviewEvent }[] = []
  let id = firstId
  const push = (at: number, event: Omit<ReviewEvent, 'id'>) => out.push({ at, event: { ...event, id: id++ } as ReviewEvent })
  if (op.type === 'decline') {
    push(0, { type: 'proposal.updated', data: { id: op.proposalId, status: 'declined' } })
    return out
  }
  if (op.type === 'undo') {
    push(0, { type: 'action.undone', data: { action_id: op.actionId } })
    push(0, { type: 'bank.updated', data: { accounts: accounts(lang, applied.filter((p) => p !== op.proposalId)) } })
    push(0, { type: 'proposal.updated', data: { id: op.proposalId, status: 'undone' } })
    return out
  }
  const action = actionOf(op.proposalId, lang, applied)
  push(0, { type: 'proposal.updated', data: { id: op.proposalId, status: 'approved' } })
  push(350, {
    type: 'action.started',
    data: { action: { id: op.actionId, proposal_id: op.proposalId, type: action.type, title: action.title, steps: action.steps } },
  })
  push(350, { type: 'proposal.updated', data: { id: op.proposalId, status: 'executing' } })
  action.steps.forEach((_, index) => push(350 + STEP_MS * (index + 1), { type: 'action.step', data: { action_id: op.actionId, index } }))
  const end = 350 + STEP_MS * action.steps.length + 450
  push(end, { type: 'action.finished', data: { action_id: op.actionId, status: 'done', receipt: action.receipt } })
  push(end, { type: 'bank.updated', data: { accounts: accounts(lang, [...applied, op.proposalId]) } })
  push(end, { type: 'proposal.updated', data: { id: op.proposalId, status: 'done' } })
  return out
}
