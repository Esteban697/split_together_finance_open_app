import { useEffect, useState } from 'react'

import { useAuth } from '../auth/context'
import { useI18n } from '../i18n'
import type { TranslationKey } from '../i18n/translations'
import { api } from '../lib/api'
import { categoryLabel, formatMoney } from '../lib/format'
import type {
  GroupInsight,
  GroupIntelligence,
  GroupPulseState,
} from '../lib/types'
import { Badge, Card } from './ui'

const PULSE_KEYS: Record<GroupPulseState, TranslationKey> = {
  archived: 'intelligence.pulse.archived',
  settled: 'intelligence.pulse.settled',
  active: 'intelligence.pulse.active',
  open_balance: 'intelligence.pulse.openBalance',
  quiet: 'intelligence.pulse.quiet',
}

export function GroupIntelligenceCard({ groupId }: { groupId: string }) {
  const { token } = useAuth()
  const { locale, t } = useI18n()
  const [data, setData] = useState<GroupIntelligence | null>(null)

  useEffect(() => {
    let active = true
    if (!token) {
      setData(null)
      return () => {
        active = false
      }
    }
    api.getGroupIntelligence(token, groupId).then(
      (result) => {
        if (active) {
          setData(result)
        }
      },
      () => {
        if (active) {
          setData(null)
        }
      },
    )
    return () => {
      active = false
    }
  }, [token, groupId])

  if (!data) {
    return null
  }
  const currency = data.currency

  const pulseTone =
    data.pulse.state === 'settled' || data.pulse.state === 'active'
      ? 'mint'
      : data.pulse.state === 'open_balance'
        ? 'amber'
        : 'slate'

  function insightText(insight: GroupInsight): string | null {
    const { params } = insight
    switch (insight.kind) {
      case 'category_mix':
        return t('intelligence.insight.categoryMix', {
          category: categoryLabel(String(params.category ?? ''), t),
          percent: Number(params.percent ?? 0),
        })
      case 'largest_expense':
        return t('intelligence.insight.largestExpense', {
          description: String(params.description ?? ''),
          amount: formatMoney(Number(params.amount_minor ?? 0), currency, locale),
        })
      case 'top_contributor':
        return t('intelligence.insight.topContributor', {
          name: String(params.display_name ?? ''),
          amount: formatMoney(Number(params.amount_minor ?? 0), currency, locale),
        })
      default:
        return null
    }
  }

  return (
    <Card className="space-y-3 border-white/10 bg-gradient-to-br from-night-900 via-night-900 to-night-800">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-400">
          {t('intelligence.title')}
        </h2>
        <Badge tone={pulseTone}>{t(PULSE_KEYS[data.pulse.state])}</Badge>
      </div>

      {data.insights.length > 0 ? (
        <ul className="grid gap-2 sm:grid-cols-3">
          {data.insights.map((insight) => {
            const text = insightText(insight)
            return text ? (
              <li
                key={insight.kind}
                className="rounded-xl border border-white/10 bg-white/[0.03] p-3 text-sm text-slate-300"
              >
                {text}
              </li>
            ) : null
          })}
        </ul>
      ) : (
        <p className="text-sm text-slate-400">{t('intelligence.empty')}</p>
      )}
    </Card>
  )
}
