# Mizon: the agent's desk

Mizon is a financial agent for people and small businesses in Uzbekistan: it reads your money,
finds what can be better, proposes one concrete step and, with your permission, does it. The
product must feel like **watching a capable agent work on your money and then handing you the
pen**, not like a dashboard with a chatbot. Languages everywhere: Uzbek (Latin), Russian, English.

## The idea

One light canvas with a quiet dot field. What the agent works on appears as **windows** on it
(Statement, Browser, Offers, Tax, Proposals, Bank). Named **cursors** travel to the window they
work in, one per agent, and things appear in stages as they are found (after pen.dev's agentic
canvas). The jury's own chain is the structure of every proposal:
**Analysis → Understanding → Decision → Action**.

What makes it memorable is **the run screen**: statement rows get sorted live, a rate flies from
a bank's page into the Offers table, a proposal card lands, the user holds to approve and
watches the Bank window carry it out. Everything else is quieter and disciplined.

## Tokens (in `src/index.css`, do not invent new colours)

| Token | Hex | Use |
|---|---|---|
| frost | `#eef1f5` | page canvas, with `.dotgrid` |
| cloud | `#f7f9fb` | quiet raised surface |
| white | `#ffffff` | windows, cards |
| ink | `#0d1b2a` | text; dark windows; primary buttons |
| quiet | `#5a6878` | secondary text (AA on white and frost) |
| line | `#dde3ea` | borders, hairlines |
| **brand** | `#1463ff` | **the blue**: Mizon, the main action, active pills. Text on it is `on-brand` (white, 4.9:1) |
| brand-ink | `#0a47c2` | brand-coloured text on white and on the wash (7.8:1) |
| brand-strong | `#0f58e6` | brand-coloured lines, icons, focus ring, large headings (5.8:1) |
| brand-bright | `#4f8fff` | the brand on ink: `text-brand` resolves to it (5.5:1 on ink) |
| brand-wash | `#e8f0ff` | soft tint: active nav pill, tips |
| **violet** | `#7c5cff` | **the AI at work**: Analyst cursor, live states, "thinking" |
| teal | `#0e9f9a` | Scout cursor, shops on the map |
| sky | `#2e90fa` | links in data, notes |
| rose | `#f0477e` | Tax cursor |
| profit / loss / gold | `#12a150` / `#e5484d` / `#e2b203` | meanings only; gold always with an icon |

Rules:
- **On a brand fill the text is `text-on-brand`**, never ink (a rule in `index.css` enforces it).
  On white use `brand-ink` for text and `brand-strong` for lines and icons; on ink use
  `text-brand` (the bright blue).
- Blue is Mizon and the main action; violet stays the AI at work. In charts the brand pairs
  with rose, not violet (blue and violet are one colour to many eyes).
- The brand values live in `:root` (`--brand…`); `/brand` shows the palette and the character.
- Never a raw hex in a component. If it is not a token, it does not exist.

Type: **Geologica** for headings and big figures (`.figure`), **Golos Text** for UI (`.num` for
figures in tables), **JetBrains Mono** only for machine text: URLs, queries, log lines, card
numbers, timings (`.mono`). All three cover Cyrillic and Uzbek Latin. Figures are tabular.

Shapes: windows have radius 14–18 px, a 1 px `line` border, `shadow-window` and a slim title bar
(icon, title, status), no traffic lights. Buttons are pills: primary is ink; the brand action
(start, approve) is blue with white text and `shadow-cta`. Soft, long shadows.

Motion: one orchestrated moment per screen, and motion answers what the agent does (a cursor
travels, a figure flies, a row lands in its lane). No decorative fade-up on every section.
Everything has a still version under `prefers-reduced-motion`. A run is shown at a readable
pace; a replay never idles longer than 4 s.

Writing: plain, warm, short; Mizon speaks in the first person ("I found 6.2 mln so'm that has
not moved for 47 days"). **Facts, not verdicts.** Every figure has a source you can open, or
comes from a calculator; the AI never calculates. Our score is called an estimate. Never:
"example mode", "templates", "scripted", "without AI", long disclaimers. One short line where
needed: "Estimates from your data and public sources, not financial advice." The bank the
actions run in is called the **practice bank**, plainly.

## The character

`src/components/brand/mizon.tsx` exports `Mizon({ mood, size, look, voice })` and the bubble
`MizonSays`. A soft blue figure whose head rises in two rounded peaks (the "M" of its name),
white eyes with ink pupils, and two floating hands that are the pans of a scale ("mizon" means
scales): level at rest, one up and one down while it weighs something. A prop per mood.
Moods: idle, listen (sound arcs), search (lens), read (page), think (rising dots), count
(calculator), write (pen), happy (sparkles), celebrate (confetti), sleep (z). While it speaks,
the mouth follows the voice level. Colours come from the tokens.

Cursors: `AgentCursor({ role, x, y, label })`, roles **Analyst** (violet), **Scout** (teal),
**Tax** (rose), **Writer** (ink, in the "open a business" path).

## Information architecture

1. `/` Landing: one prompt-like card, "Whose money are we looking at?" with three choices
   (Mine / My business / I'm opening one), Mizon beside it, "See an example" (replays a recorded
   real run), language switch. Below: a looping mini canvas, a bento of what you get.
2. `/start/:path` Intake: a conversation, one thing at a time, rich inputs (statement upload,
   goal chips, money steppers, "Say it"). A brief fills in beside the chat.
3. `/w/:id/run` **The run**: the canvas. Top bar: step, time, lines read, sources read, figures
   checked. Ends with the proposals and a headline row.
4. `/w/:id/:section?` Workspace: white 264 px sidebar (logo, workspace switcher, sections with
   thin icons, the active one on a brand-wash pill, tools, language and voice at the foot), one
   section per view, an Ask bar docked at the bottom.
   - Personal: Overview, Spending, Savings, Loans, Taxes, Ledger, Actions.
   - Business: Overview, Cash flow, Books, Taxes, Loan, Actions.
   - Opening: Overview, Location & market, Money, Taxes, Loan, Business plan.
   Phone (390 px): the canvas becomes tabs that follow the active window; the sidebar is a drawer.

## The proposal card

Title, lane chip, impact ("+66 700 so'm a month") → four numbered rows (Analysis, Understanding,
Decision, Action) → evidence chips (transactions, web sources with date) → risks in one line →
**Hold to approve** (blue, fills while held), Edit, Not now. After approval: the Bank window
shows each step, then a receipt with "Undo" and a countdown. The mandate (what Mizon may do
alone, up to how much) sits in Actions; a proposal under the mandate says so on the card.

## Components

Copy-in components, restyled to our tokens, with a credit comment at the top of each file:
- shadcn/ui on Base UI: button, dialog, popover, select, sheet, slider, tabs, tooltip,
  scroll-area, sonner, input, textarea, badge, skeleton, chart.
- shadcn AI Elements: confirmation, trace, plan.
- Watermelon UI (`pnpm dlx shadcn@latest add https://registry.watermelon.sh/r/<slug>.json`):
  transaction-list, budget-card, credit-usage-card, send-money, subscription-calendar,
  time-undo-action, run-action-button, voice-transcribe, contextual-ai-bar, command-search,
  fluid-tabs, continuous-tabs, step-indicator, scroll-island, bento-01/02.
- Magic UI (`pnpm dlx shadcn@latest add "https://magicui.design/r/<name>.json"`): number-ticker,
  animated-list, animated-beam, border-beam, text-animate, blur-fade.

## Checks before every commit

Type check, lint, tests; the Playwright walk through every path in every language and at 390 px
with 0 problems; screenshots at 1440 and 390 that someone has actually looked at.
