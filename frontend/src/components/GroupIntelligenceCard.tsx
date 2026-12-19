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
import { CategoryIcon } from './CategoryIcon'
import { SparklesIcon } from './icons'
import { Badge, Card } from './ui'

const PULSE_KEYS: Record<GroupPulseState, TranslationKey> = {
  archived: 'intelligence.pulse.archived',
  settled: 'intelligence.pulse.settled',
  active: 'intelligence.pulse.active',
  open_balance: 'intelligence.pulse.openBalance',
  quiet: 'intelligence.pulse.quiet',
}

const BUDGET_STATUS_KEYS: Record<
  NonNullable<GroupIntelligence['pulse']['budget_status']>,
  TranslationKey
> = {
  budget_only: 'intelligence.budgetStatus.budgetOnly',
  not_started: 'intelligence.budgetStatus.notStarted',
  insufficient_data: 'intelligence.budgetStatus.insufficientData',
  on_track: 'intelligence.budgetStatus.onTrack',
  over_budget: 'intelligence.budgetStatus.overBudget',
  completed: 'intelligence.budgetStatus.completed',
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

  const budgetStatus = data.pulse.budget_status
  const budgetTone =
    budgetStatus === 'on_track'
      ? 'mint'
      : budgetStatus === 'over_budget'
        ? 'rose'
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
        <div className="flex items-center gap-2">
          <SparklesIcon className="size-4 text-mint-300" />
          <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-400">
            {t('intelligence.title')}
          </h2>
        </div>
        <Badge tone={pulseTone}>{t(PULSE_KEYS[data.pulse.state])}</Badge>
      </div>

      {budgetStatus ? (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-white/10 bg-white/[0.03] p-3">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
              {t('intelligence.budget')}
            </p>
            <p className="mt-1 text-xs text-slate-400">
              {t('intelligence.budgetUsed', {
                percent: data.pulse.budget_percent_used ?? 0,
              })}
              {data.pulse.budget_remaining_minor !== null
                ? ` · ${
                    data.pulse.budget_remaining_minor >= 0
                      ? t('intelligence.budgetRemaining', {
                          amount: formatMoney(
                            data.pulse.budget_remaining_minor,
                            currency,
                            locale,
                          ),
                        })
                      : t('intelligence.budgetOver', {
                          amount: formatMoney(
                            -data.pulse.budget_remaining_minor,
                            currency,
                            locale,
                          ),
                        })
                  }`
                : ''}
            </p>
          </div>
          <Badge tone={budgetTone}>{t(BUDGET_STATUS_KEYS[budgetStatus])}</Badge>
        </div>
      ) : null}

      {data.insights.length > 0 ? (
        <ul className="grid gap-2 sm:grid-cols-3">
          {data.insights.map((insight) => {
            const text = insightText(insight)
            const category =
              insight.kind === 'category_mix'
                ? String(insight.params.category ?? '')
                : null
            return text ? (
              <li
                key={insight.kind}
                className="flex items-center gap-2 rounded-xl border border-white/10 bg-white/[0.03] p-3 text-sm text-slate-300"
              >
                {category ? (
                  <CategoryIcon category={category} className="size-8 shrink-0" />
                ) : null}
                <span>{text}</span>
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
