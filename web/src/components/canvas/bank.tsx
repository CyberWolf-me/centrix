// The practice bank: where an approved proposal is carried out. The accounts on top (the card,
// deposits, pots) count to their new balances; below, the action's steps tick one by one and
// end in its receipt.

import { AnimatePresence, motion, useReducedMotion } from 'motion/react'
import { useTranslation } from 'react-i18next'
import { Check, CreditCard, Landmark, Loader2, PiggyBank, RotateCcw, TriangleAlert, Vault, X } from 'lucide-react'
import { ActionSteps, ReceiptBlock } from '@/components/proposal/card'
import { NumberTicker } from '@/components/ui/number-ticker'
import type { Lang } from '@/lib/api'
import { MerchantLogo } from '@/components/brand/merchant'
import { brandIn } from '@/lib/brands'
import { money, number } from '@/lib/format'
import type { BankAccount } from '@/lib/money'
import { rate } from '@/lib/money-text'
import { cn } from '@/lib/utils'
import type { ActionRun } from './model'
import { Empty, Window } from './window'

function AccountTile({ kind, accounts, lang }: { kind: BankAccount['kind']; accounts: BankAccount[]; lang: Lang }) {
  const { t } = useTranslation()
  const still = useReducedMotion() ?? false
  const open = accounts.filter((a) => a.kind === kind && a.status === 'open')
  const total = open.reduce((sum, a) => sum + a.balance, 0)
  const Icon = kind === 'card' ? CreditCard : kind === 'deposit' ? Vault : PiggyBank
  const label = t(kind === 'card' ? 'money.bank.card' : kind === 'deposit' ? 'money.bank.deposits' : 'money.bank.pots')
  const first = open[0]
  const detail = !first
    ? t('money.bank.none')
    : open.length > 1
      ? t('money.bank.accounts', { n: open.length })
      : [first.name, first.rate ? rate(first.rate) : null].filter(Boolean).join(' · ')
  // "19 284 400 UZS" without its unit, to keep the unit small beside the counting figure.
  const unit = money(0, lang).replace(/^0\s?/, '')
  return (
    <div data-account={kind} className="min-w-0 rounded-xl border border-line bg-white px-2.5 py-2.5 @[26rem]:px-3">
      <p className="flex items-center gap-1.5 text-[0.7rem] leading-none font-medium text-quiet">
        <Icon className="size-3.5 text-ink" aria-hidden="true" />
        {label}
      </p>
      <p className="mt-2 flex items-baseline gap-1 whitespace-nowrap">
        {still ? (
          <span className="figure text-[0.98rem] leading-none font-semibold text-ink @[26rem]:text-[1.05rem]">{number(total)}</span>
        ) : (
          <NumberTicker
            value={total}
            startValue={0}
            format={number}
            className="figure text-[0.98rem] leading-none font-semibold tracking-[-0.04em] text-ink @[26rem]:text-[1.05rem]"
          />
        )}
        {/* Three tiles across a phone leave room for the figure only. */}
        <span className="hidden text-[0.62rem] text-quiet @[26rem]:inline">{unit}</span>
      </p>
      <p className="mt-1.5 truncate text-[0.66rem] leading-tight text-quiet">{detail}</p>
    </div>
  )
}

export function BankWindow({
  accounts,
  action,
  lang,
  active,
  onClose,
  className,
}: {
  accounts: BankAccount[]
  /** The action on screen: the one running, or the last one finished. */
  action: ActionRun | null
  lang: Lang
  active: boolean
  /** Shown once nothing is running: puts the window away. */
  onClose?: () => void
  className?: string
}) {
  const { t } = useTranslation()
  const still = useReducedMotion() ?? false
  const state = action?.status ?? null
  return (
    <Window
      id="bank"
      title={t('money.win.bank')}
      icon={<Landmark className="size-4" aria-hidden="true" />}
      status={
        <span className="inline-flex items-center gap-2">
          {state && (
            <span
              className={cn(
                'inline-flex items-center gap-1.5 text-[0.72rem] font-medium',
                state === 'running' ? 'text-violet-ink' : state === 'done' ? 'text-profit' : state === 'failed' ? 'text-loss' : 'text-quiet',
              )}
            >
              {state === 'running' ? (
                <Loader2 className="size-3 animate-spin" aria-hidden="true" />
              ) : state === 'done' ? (
                <Check className="size-3" strokeWidth={3} aria-hidden="true" />
              ) : state === 'failed' ? (
                <TriangleAlert className="size-3" aria-hidden="true" />
              ) : (
                <RotateCcw className="size-3" aria-hidden="true" />
              )}
              {t(`money.bank.${state}`)}
            </span>
          )}
          {onClose && state !== 'running' && (
            <button
              type="button"
              onClick={onClose}
              aria-label={t('money.bank.close')}
              title={t('money.bank.close')}
              className="grid size-6 place-items-center rounded-full text-quiet hover:bg-white hover:text-ink"
            >
              <X className="size-3.5" aria-hidden="true" />
            </button>
          )}
        </span>
      }
      active={active}
      className={className}
      bodyClassName="bg-cloud/60"
    >
      <div className="@container flex h-full flex-col gap-2.5 overflow-y-auto overscroll-contain p-2.5 [scrollbar-width:thin]">
        <div className="grid shrink-0 grid-cols-3 gap-2">
          <AccountTile kind="card" accounts={accounts} lang={lang} />
          <AccountTile kind="deposit" accounts={accounts} lang={lang} />
          <AccountTile kind="pot" accounts={accounts} lang={lang} />
        </div>
        {action ? (
          <AnimatePresence mode="wait" initial={false}>
            {action.status === 'done' && action.receipt ? (
              <motion.div
                key="receipt"
                data-anchor="bank-receipt"
                className="shrink-0"
                initial={still ? false : { opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.45, ease: [0.22, 1, 0.36, 1] }}
              >
                <ReceiptBlock receipt={action.receipt} className="bg-white" />
              </motion.div>
            ) : (
              <motion.div
                key="steps"
                className="shrink-0 rounded-xl border border-line bg-white px-3.5 py-3"
                exit={still ? undefined : { opacity: 0, y: -6 }}
                transition={{ duration: 0.2 }}
              >
                <p className="flex items-center gap-2 text-[0.84rem] leading-snug font-semibold text-ink">
                  <MerchantLogo name={brandIn(action)} size={20} />
                  <span className="min-w-0">{action.title}</span>
                </p>
                <ActionSteps action={action} className="mt-2.5" />
                {action.status === 'undone' && <p className="mt-2.5 text-[0.76rem] text-quiet">{t('money.card.state.undone')}</p>}
                {action.status === 'failed' && <p className="mt-2.5 text-[0.76rem] text-loss">{t('money.card.state.failed')}</p>}
              </motion.div>
            )}
          </AnimatePresence>
        ) : (
          <Empty>{t('money.bank.idle')}</Empty>
        )}
      </div>
    </Window>
  )
}
