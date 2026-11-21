// The review's five steps in the top bar: done ones ticked, the ones under way on a violet pill
// (two or three at once while the agents work side by side).

import { useTranslation } from 'react-i18next'
import { Check } from 'lucide-react'
import { cn } from '@/lib/utils'
import { type Step, STEP_ORDER } from './model'

export function StepTrack({ now: under, done: over, finished, className }: { now: Set<Step>; done: Set<Step>; finished: boolean; className?: string }) {
  const { t } = useTranslation()
  return (
    <ol aria-label={t('money.steps')} className={cn('flex items-center', className)}>
      {STEP_ORDER.map((id, index) => {
        const now = !finished && under.has(id)
        const done = finished || (!now && over.has(id))
        return (
          <li key={id} aria-current={now ? 'step' : undefined} className="flex items-center">
            {index > 0 && <span aria-hidden="true" className={cn('mx-1.5 h-px w-3 xl:w-5', done || now ? 'bg-ink/35' : 'bg-line')} />}
            <span
              className={cn(
                'inline-flex items-center gap-1.5 rounded-full py-1 text-[0.76rem] leading-none transition-colors duration-500',
                now ? 'bg-violet-wash pr-2.5 pl-1 font-semibold text-violet-ink' : done ? 'font-medium text-ink' : 'text-quiet',
              )}
            >
              <span
                className={cn(
                  'num grid size-[18px] shrink-0 place-items-center rounded-full text-[0.62rem] font-semibold transition-colors duration-500',
                  done ? 'bg-ink text-white' : now ? 'bg-violet text-white' : 'bg-white text-quiet ring-1 ring-line',
                )}
              >
                {done ? <Check className="size-2.5" strokeWidth={3.5} aria-hidden="true" /> : index + 1}
              </span>
              <span className={cn('whitespace-nowrap', !now && 'hidden xl:inline')}>{t(`money.step.${id}`)}</span>
            </span>
          </li>
        )
      })}
    </ol>
  )
}
