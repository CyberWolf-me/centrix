# Money engine: contract for the Personal and Business paths

This is the contract between the backend (`backend/app/money`, `app/ledger`, `app/bank`,
`app/proposals`, `app/api/money.py`) and the web app. Amounts are whole so'm (`int`). Dates are
ISO `YYYY-MM-DD`. Every user-facing string exists in uz, ru, en (the backend uses
`app.lang.pick(lang, uz, ru, en)` tuples). **The AI never calculates**: every number shown comes
from a calculator in `app/money/calc`, a row of the ledger, a rules file or a verified web fact.

## 1. Workspace

The existing `Business` table is the workspace. New column `kind`:
`startup` (default: the "open a business" path, unchanged) | `personal` | `business`.
For personal/business rows set `business_type` to `"personal"` or the business type.
The profile lives in `InputSet.data` (versioned, as today):

```jsonc
// personal
{ "name": "Sardor", "salary_day": 5, "goal": {"kind": "car", "amount": 160000000, "months": 18} | null,
  "cushion_months": 1.0 }
// business
{ "name": "Shirin Uy", "activity": "confectionery", "regime": "yatt" | "self_employed" | "llc",
  "staff": 2, "district": "Chilonzor" }
```

## 2. Tables (new; all have `business_id` FK with cascade, `id` autoincrement)

- `txn`: `date`, `amount` (>0), `direction` (`in|out`), `counterparty`, `note`, `channel`
  (`card|cash|transfer`), `source` (`statement|voice|manual|bank`), `account` (`card|cash`),
  `category`, `lane` (`personal|business`), `tax_class` (nullable: `salary|rent|business_income|
  business_expense|transfer|none`), `recurring_key` (nullable), `confidence` (0..1),
  `needs_review` (bool), `balance_after` (nullable int), `raw` (JSON).
- `obligation`: `kind` (`lent|borrowed|instalment|loan|gap|receivable|payable`), `counterparty`,
  `amount`, `monthly` (nullable), `due` (nullable date), `months_left` (nullable), `status`
  (`open|closed`), `source`, `note`.
- `offer`: `kind` (`deposit|loan|cashback|plan`), `bank`, `name`, `rate` (% a year, float),
  `term_months` (nullable), `min_amount`, `max_amount` (nullable), `flexible` (bool: withdraw any
  time), `capitalised` (bool), `url`, `as_of` (date), `source` (`web|file`), `fact_id` (nullable),
  `run_id` (nullable), `note`.
- `proposal`: `run_id`, `kind`, `lane`, `language`, `title`, `steps` (JSON `{analysis,
  understanding, decision, action}` strings), `impact_monthly`, `impact_yearly` (ints, may be 0),
  `impact_label`, `risks` (JSON list of strings), `evidence` (JSON `{txn_ids, fact_ids,
  offer_ids, figures: [{label, value, unit}]}`), `action` (JSON `{type, params}`), `tier`
  (`auto|ask|never`, from the mandate at creation), `confidence` (`high|medium|low`), `author`
  (`agent|rules`), `status` (`proposed|approved|executing|done|declined|undone|failed`),
  `created_at`, `decided_at`.
- `bank_account`: `kind` (`card|deposit|pot`), `name`, `bank`, `balance`, `rate` (nullable),
  `opened_on`, `status` (`open|closed`), `meta` (JSON).
- `bank_rule`: `kind` (`sweep|setaside|scheduled`), `params` (JSON), `active`.
- `bank_cancelled`: `recurring_key`, `counterparty`, `amount` (subscriptions stopped in the
  practice bank).
- `action_log`: `proposal_id` (nullable), `type`, `params` (JSON), `status`
  (`running|done|undone|failed`), `steps` (JSON list of `{text, at}`), `receipt` (JSON),
  `approved_snapshot` (JSON: exactly what the user saw when approving), `decided_by`
  (`user|mandate`), `undo_until` (datetime, nullable), `created_at`, `undone_at`.
- `mandate`: `action_type`, `tier` (`auto|ask|never`), `limit` (int so'm; applies to `auto`).

## 3. Calculators (`app/money/calc/*.py`, pure functions, no DB, no AI, fully tested)

- `spending.summary(txns, months=3)` → `{months: [..], by_category: [{category, total, monthly,
  share}], income_monthly, outflow_monthly, savings_rate, top_merchants}`.
- `recurring.detect(txns)` → `[{key, counterparty, direction, amount, cadence: "monthly", times,
  last_date, next_date, kind: subscription|utility|loan|instalment|income|rent|transfer}]`. A
  series is ≥2 payments to the same counterparty 25–35 days apart with amounts within 10%.
- `recurring.overlaps(recurring, catalog)` → groups of subscriptions that cover the same thing
  (from `rules/merchants.yaml`: e.g. a bundle that already includes music + a separate music
  service).
- `idle.idle_balance(daily_balances, outflow_monthly, cushion_months, window_days=60)` →
  `{min_balance, days, cushion, idle}`; `idle = max(0, floor((min_balance - cushion) / 100000) *
  100000)`.
- `deposit.project(amount, rate, months, capitalised)` → `{monthly_interest, total_interest,
  final}`; `deposit.rank(offers, amount, need_flexible)` → ordered list with projected interest;
  `deposit.guarantee(amount, limit)` → `{covered: bool, limit}`.
- `debt.load(income_confirmed, income_other, payments)` → `{dsti_confirmed, dsti_all, cap: 0.5,
  room_payment_confirmed, room_payment_all}`; `debt.max_loan(room_payment, rate, months)`;
  `debt.dti_cap(income_monthly, confirmed: bool)` (8× or 5×); reuse `app/calc/loan.py` for
  annuity schedules.
- `score.estimate(dsti, on_time_share, income_months, income_confirmed_share, cushion_months)` →
  `{points: 0..100, band: "strong|fair|weak", factors: [{key, effect: + | -, value}]}`. Our own
  estimate; never called the credit bureau's score.
- `tax_personal.salary_tax_withheld(net_salary)` (gross = net / 0.88);
  `tax_personal.rent(rent_year)` → 12% and the dates; `tax_personal.tuition_refund(paid,
  withheld_year)` → `min(12% × paid, withheld)`; `tax_personal.duties(txns, recurring)` → list of
  findings `{kind: rent_undeclared|tuition_refund|foreign_income, amount_base, tax, due}`.
- `tax_business.turnover(receipts, regime)` (1% up to 1 bn so'm for `self_employed` and `yatt`);
  `tax_business.social(regime, brv, months)`; `tax_business.compare(receipts_year, costs_year,
  staff)` → rows per regime; `tax_business.report_pack(txns, period)` → income/expense by class.
- `cashflow.forecast(balance, recurring, obligations, avg_daily_in, avg_daily_out, days=30)` →
  `{days: [{date, balance, events: [...]}], gaps: [{date, short_by, cause}]}`.
- `health.score(...)` → `{points 0..100, parts: [{key, points, max, value}]}` from savings rate,
  cushion months, debt load, subscriptions share, idle share.

## 4. Rules (`app/money/rules/*.yaml`, each figure with `source` URL, `as_of`, `verified`)

`macro.yaml` (BRV 440000, min wage 1360000, key rate 14, DSTI cap 0.5, DTI multiples 8/5,
deposit guarantee 200000000, PIT 12, dividend 5), `tax_2026.yaml`, `deposits.yaml`,
`loans.yaml`, `cashback.yaml`, `merchants.yaml` (merchant → category, subscription bundles),
`categories.yaml` (fixed category list with uz/ru/en names and an icon name).
Unverified figures are loaded but flagged; calculators refuse to use a figure marked
`verified: false` unless the caller passes `allow_unverified=True` (the UI then labels it).

## 5. Runs and events

Run kind `review` (`AgentRun.kind`), for personal and business workspaces. Steps (ids):
`read` → `sort` → `research` → `calc` → `propose`. Three runners behind the same events:

- `app/agent/review.py:run_review`, the AI review. Code reads, sorts and counts. The model
  researches the banks' own pages (`web_search`, `read_page`, `record_offer`: a rate counts
  only if it stands on a page read in this run) and words each finding (`propose_action`:
  title, analysis, understanding, decision, risks; every number is checked against the
  finding's own figures). The `action` step text is always the code's.
- `app/agent/review_plain.py:run_review`: no network (calculators + rules + the dated
  products file). Used with `plain: true`, without keys, and as what fills in whenever the
  model or the web fails.
- `app/agent/review_replay.py:replay`: the first review of an unchanged sample persona
  replays a recorded real AI review (`app/agent/review_recordings/<persona>-<lang>.json`,
  made by `scripts/record_review.py`). The research lines, the offers (with the date they were
  read on) and the wording come from the recording; everything else is done again, and the
  wording passes the same number check. The run's `detail` starts with `replay=` and its view
  says `replay: true`.

`calc` re-reads the ledger first, so an answer given while the review runs (see `ask`) counts.
A proposal whose action is in the mandate's `auto` tier is carried out by the review itself
(`decided_by: "mandate"`), with a `note` line that carries its `action_id`.

`run.activity` payloads (all carry `kind`, `text`, optional `topic`):

| kind | topic | detail fields |
|---|---|---|
| `scan` | `statement` | `rows: [{id, date, counterparty, amount, direction}]` (≤8 per event), `done`, `total` |
| `classify` | `statement` | `rows: [{id, category, lane, confidence}]`, `sorted_share` |
| `recurring` | `statement` | `series: [{key, counterparty, amount, kind, times}]` |
| `ask` | `statement` | `question_id`, `txn_id`, `options: [{id, label}]` |
| `search` | `web` | `query`, `sites` |
| `read` | `web` | `url`, `domain`, `title`, `excerpt`, `trusted` |
| `offer` | `offers` | `offer: {id, kind, bank, name, rate, term_months, flexible, url, as_of, source}`, `quote` |
| `calc` | `calc` | `tool`, `figures: [{label, value, unit}]` |
| `tax` | `tax` | `finding: {kind, base, tax, due}`, `rule: {label, source}` |
| `propose` | `proposals` | `proposal_id` |
| `note` | - | - |

Other events: `proposal.created {proposal}`, `proposal.updated {id, status}`,
`action.started {action: {id, proposal_id, type, title, steps: [text...]}}`,
`action.step {action_id, index}`, `action.finished {action_id, status, receipt}`,
`action.undone {action_id}`, `ledger.entry_added {txn | obligation}`,
`bank.updated {accounts: [...]}`.

## 6. Actions (practice bank)

Types and params: `open_deposit {offer_id, amount, from: "card"}`, `transfer {from, to, amount}`,
`cancel_subscription {recurring_key}`, `set_sweep {keep, to_account}`, `set_setaside {percent,
pot}`, `open_pot {name, purpose}`, `prepare_declaration {year, kind}` (builds an XLSX/JSON data
pack under `data/packs/`), `send_reminder {obligation_id}` (drafts the text; never sends),
`loan_application {offer_id, amount, months}` (draft only), `schedule_payment {to, amount, date}`.
Each executor: validates, mutates `bank_*` / ledger in one transaction, emits `action.*` and
`bank.updated`, writes a receipt `{title, lines: [{label, value}], reference}` and an undo
closure described as data (`undo: {type, params}`), `undo_until = now + 15 min` (None for
drafts). Execution is paced (0.7 s per step) in a background thread so the browser can show it.

Mandate: defaults `transfer: ask`, `open_deposit: ask`, `cancel_subscription: ask`,
`set_sweep: ask`, `set_setaside: auto ≤ 1 000 000`, `loan_application: never`, others `ask`.
`mandate.decide(action_type, amount)` → `auto | ask | blocked`.

## 7. API (`/api`, JSON; `lang` query everywhere)

- `POST /workspaces` `{kind, language, persona?: "sardor" | "shirin", profile?}` → `{id}`.
- `POST /workspaces/{id}/statement` (multipart `file`: CSV/XLSX/PDF) → `{added, skipped, from, to}`.
- `GET /workspaces/{id}` → `{id, kind, language, profile, accounts, summary, recurring, idle,
  debt, score, health, tax, cashflow?, obligations, offers, proposals, actions, mandate, run}`.
- `GET /workspaces/{id}/transactions?limit=&offset=&category=&q=`.
- `PATCH /workspaces/{id}/transactions/{txn_id}` `{category?, lane?, same_payer?}` →
  `{txn, changed}`. `same_payer` gives the same answer to every row with that counterparty and
  direction (the canvas answers an `ask` question this way, with the option's `id` as the
  category). When no rent is left, a waiting `rent_declaration` proposal is declined.
- `POST /workspaces/{id}/runs` `{lang, plain?, replay?}` → run view. `replay: false` asks for a
  fresh review where a recording would be replayed; `true` asks for the recording on a later
  review too. Events come over the existing `GET /businesses/{id}/events` stream.
- `POST /workspaces/{id}/proposals/{pid}/approve` `{amount?}` → `{action}` (409 if the mandate
  says `never`).
- `POST /workspaces/{id}/proposals/{pid}/decline`.
- `POST /workspaces/{id}/actions/{aid}/undo`.
- `PUT /workspaces/{id}/mandate` `{rules: [{action_type, tier, limit}]}`.
- `POST /workspaces/{id}/entries` `{text}` and `POST /workspaces/{id}/entries/voice` (audio) →
  `{transcript, entries: [{kind, amount, counterparty, category, date, due?, heard}],
  question, say, language?}` (`question`: something asked together with the entries; `say`:
  what to tell the user when nothing could be taken); `POST /workspaces/{id}/entries/confirm`
  `{entries}` → `{saved}`.
- `POST /workspaces/{id}/ask` `{text}` → `{answer, source: "ai" | "rules", question}`. The model
  answers from the workspace's own figures; an answer with any other number is asked for
  again once and then replaced by the plain headline figures (`source: "rules"`).
- `GET /money/samples` → `{samples: [{name, url, persona, kind, format}]}`;
  `GET /money/samples/{filename}` → the CSV or XLSX statement.

## 8. Demo personas (frozen: generated once by `scripts/make_personas.py` with a fixed seed
into `app/money/personas/*.json`; never regenerated at run time)

**sardor** (personal), statement 1 Sep – 20 Nov 2026, card opening balance 9 400 000:
salary 14 500 000 on the 5th from "Orient Soft MChJ"; rent received 4 500 000 around the 10th
from "Aziz T." with note "ijara"; tuition 9 800 000 on 12 Sep to "TDIU kontrakt to'lovi";
subscriptions monthly: Yandex Plus 39 000, Netflix 129 000, Spotify 44 900, iTV 35 000, Telegram
Premium 49 000; instalments: Uzum Nasiya 620 000, Alif Nasiya 410 000; loan "Kapitalbank kredit"
1 350 000; mobile Beeline 70 000; internet Uzonline 149 000; utilities ~380 000; support to "Onam"
1 000 000; groceries (Korzinka, Makro, Havas) 8–11 a month; Yandex Go 10–14 rides; delivery
(Yandex Eats, Express24) ≈1.6 mln a month; cafés, pharmacy, clothes. The card never drops below
≈6.4 mln in the last 60 days. Goal: a car, 160 mln in 18 months.

**shirin** (business, sole trader, confectionery, 2 staff), 1 Sep – 20 Nov 2026: card receipts
daily 1.2–2.6 mln (terminal/QR), cash sales entered by voice; suppliers (flour, cream, boxes)
2–3 a week; rent 6 000 000 on the 1st; salaries 2 × 3 500 000 on the 25th; utilities; receivable
3 200 000 from "Bon! kafe", 9 days overdue; no tax pot yet.
