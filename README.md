# Centrix

An AI agent for financial health. It reads your money, explains what it found, proposes
concrete steps and, with your permission, carries them out.

**Analysis → Understanding → Decision → Action with the user's permission**, in Uzbek, Russian
and English.

Built for FinTech Hackathon 2026 (Inha University in Tashkent, United Ventures, National Bank
of Uzbekistan). The three tracks of the task are one product here:

| Who | What Centrix does |
|---|---|
| **A person** | Reads a card statement, sorts every payment, finds repeating payments and duplicate subscriptions, idle money and a deposit for it, the debt load against the Central Bank's limits, tax to declare or to get back, and a loan sized to a goal. |
| **A running business / self-employed** | Keeps the books by voice, forecasts cash for 30 days and warns about a gap, counts the tax on receipts and sets it aside from each one, compares tax regimes, prepares the data for the report, drafts a reminder to a late payer. |
| **Someone opening a business** | Researches the place on a map and the market on the web, counts the money, taxes and a loan, and writes a plan with a PDF. |

## What you see

**The agent's desk.** One light canvas with windows on it: Statement, Browser, Offers, Tax &
figures, Proposals, Bank. Three named cursors work in them: the *Analyst* sorts the statement
row by row, the *Scout* opens banks' own pages and carries a rate into the Offers table, *Tax*
puts each rule next to the figure it gives.

**A proposal** is a card with the four steps of the task, the transactions and web pages behind
it, a risk and a confidence note, and its effect in so'm a month.

**Permission.** You hold the button to approve. A mandate says, per kind of action, what Centrix
may do alone (up to an amount), what it must ask about, and what it must never do (a loan
application is `never` by default: Centrix only drafts it).

**Action.** An approved step runs in a practice bank inside the app, in front of you, leaves a
receipt and can be undone for 15 minutes. No real money moves.

**Voice.** Say "I spent 250 thousand at the bazaar" or "I lent Bobur 500 thousand until the
first of December": Centrix shows what it heard as entries to confirm. Ask a question by voice or
text and it answers aloud.

## Why the numbers can be trusted

- **The AI never calculates.** Every figure comes from a calculator (`backend/app/money/calc`),
  a row of your ledger, a dated rules file with its source, or a page read in this run.
- **Every number the model writes is checked** against the figures of the finding it writes
  about. A text with any other number is refused and the plain wording stays.
- **A bank's rate counts only if it stands on the bank's own page read in this run**, with the
  quote, the link and the date. If a bank's site cannot be read, the offer comes from a dated
  file of the banks' pages and says so.
- **Tax rules carry their source and a `verified` flag.** An unverified rate is shown with a
  warning, never silently.
- **The score is an estimate**, labelled as Centrix's own, not the credit bureau's.
- The first review of a sample persona replays a recording of a real review (the research and
  the wording), marked on screen as a recording; the figures are counted and checked again each
  time. "Run it live" makes a fresh one. An uploaded statement is always reviewed live.

## Run it

Needs Python 3.12 with [uv](https://docs.astral.sh/uv/) and Node 20+ with pnpm.

```bash
# API
cd backend
cp .env.example .env        # fill in the keys you have; without any, Centrix runs without the AI
uv sync
uv run uvicorn app.main:app --port 8000

# Web (another terminal)
cd web
pnpm install
pnpm dev                    # http://localhost:5173
```

Keys (all optional, see `backend/.env.example`): an OpenAI-compatible model provider, a web
search provider, and VoiceLab (voicelab.uz) for speech. Without the model the same review is
made from the calculators, the rules and the dated products file; without VoiceLab the
microphone and the voice toggle are simply not shown.

### A five-minute demo

1. Open the landing page, keep **Mine → A sample statement**, press **Start the review**.
2. Watch the desk: the statement is sorted, a question appears ("Is this rent?"), the Scout
   reads banks' pages, proposals land.
3. Open a proposal, **hold to approve**, watch the Bank window carry it out, open the receipt,
   press **Undo**.
4. **Open my workspace**: Overview, Spending, Savings, Debts and loans, Taxes, Ledger, Actions.
   Ask "How much do I spend a month?" in the bar at the bottom.
5. In **Ledger**, say or type an expense and confirm it.
6. Start again with **Business** (a small bakery) to see the cash gap, the tax set aside
   automatically under the mandate, and the regimes side by side; and with **Opening** for the
   map, the research and the plan.

To see a live review of your own file, choose **My own statement**; sample statements (CSV,
XLSX) can be downloaded right there. `demo-statements/` holds six more files to upload, laid out
the way banks and payment apps really export (a payment app's history, a card statement as PDF,
an English CSV, a company's account statement, a sole trader's, a self-employed person's): three
personal, three of running businesses, every name in them made up. A live review takes about a
minute.

## Layout

```
backend/app/money/      calculators, rules (dated YAML), statement ingest, categories, personas
backend/app/agent/      the review (AI, plain, replay), tools, the model client with fallbacks
backend/app/research/   web search and page reading; a fact counts only from a page read
backend/app/plan/       the number checker
backend/app/{bank,mandate,proposals,actions}/   practice bank, permissions, proposals, executors
backend/app/voice.py    VoiceLab speech in and out
web/src/pages/Canvas.tsx            the agent's desk
web/src/components/{canvas,proposal,workspace}/
docs/SPEC-money.md      the contract between the engine, the agent and the web
web/DESIGN.md           the design system
```

## Checks

```bash
cd backend && uv run pytest -q && uv run ruff check .
cd web && pnpm exec tsc -b && pnpm lint
```

## Limits, said plainly

- The bank is a practice bank: actions are real inside the app only. Connecting a real bank's
  API is the next step, and the mandate, the approval record, the receipt and the undo are
  built for it.
- Centrix prepares tax data and declarations; you file them yourself.
- Figures are estimates from your own data and public sources, not financial advice.
