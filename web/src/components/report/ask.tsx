// The "Ask Centrix" bar docked at the foot of each report view. A question opens the conversation with it;
// the other side holds the few things people reach for: the PDF, the assumptions, the top.

import { ArrowUpToLine, Download, SlidersHorizontal } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Centrix } from '@/components/brand/centrix'
import { ContextualAIBar } from '@/components/watermelon/contextual-ai-bar'
import { api } from '@/lib/api'
import { useLang } from '@/lib/i18n'
import { useGoTo } from './kit'

export function AskBar({ businessId, onAsk }: { businessId: string; onAsk: (question: string | null) => void }) {
  const { t } = useTranslation()
  const lang = useLang()
  const go = useGoTo()
  const [asking, setAsking] = useState(true)
  const [text, setText] = useState('')
  return (
    <div className="pointer-events-none fixed inset-x-0 bottom-0 z-40 flex justify-center px-3 lg:left-66 pb-[max(0.75rem,env(safe-area-inset-bottom))] pt-6 [background:linear-gradient(to_top,rgb(238_241_245/0.9),transparent)]">
      <ContextualAIBar
        className="pointer-events-auto max-w-[36rem]"
        asking={asking}
        onAskingChange={(next) => {
          // Centrix, tapped again, opens the conversation itself.
          if (next && asking) onAsk(text.trim() || null)
          setAsking(next)
        }}
        avatar={<Centrix mood="listen" size={26} />}
        value={text}
        onValueChange={setText}
        onSubmit={(question) => {
          onAsk(question)
          setText('')
        }}
        placeholder={t('report.ask.placeholder')}
        askLabel={t('app.advisor')}
        toolsLabel={t('report.ask.tools')}
        sendLabel={t('chat.send')}
        tools={[
          {
            key: 'pdf',
            label: 'PDF',
            icon: <Download aria-hidden="true" />,
            onClick: () => window.open(api.pdfUrl(businessId, lang), '_blank', 'noopener'),
          },
          {
            key: 'assumptions',
            label: t('overview.ledger.title'),
            icon: <SlidersHorizontal aria-hidden="true" />,
            onClick: () => go('money'),
          },
          {
            key: 'top',
            label: t('report.ask.top'),
            icon: <ArrowUpToLine aria-hidden="true" />,
            onClick: () => window.scrollTo({ top: 0, behavior: 'smooth' }),
          },
        ]}
      />
    </div>
  )
}
