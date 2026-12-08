import { useEffect, useState } from 'react'

import { useAuth } from '../auth/context'
import { useI18n } from '../i18n'
import { api } from '../lib/api'
import { categoryLabel, formatDate, formatMoney } from '../lib/format'
import type { GroupRecap } from '../lib/types'
import { Card } from './ui'

export function GroupRecapCard({ groupId }: { groupId: string }) {
  const { token } = useAuth()
  const { language, locale, t } = useI18n()
  const [data, setData] = useState<GroupRecap | null>(null)

  useEffect(() => {
    let active = true
    if (!token) {
      setData(null)
      return () => {
        active = false
      }
    }
    setData(null)
    api.getGroupRecap(token, groupId, language).then(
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
  }, [token, groupId, language])

  if (!data) {
    return null
  }

  const title = data.archived ? t('recap.finalTitle') : t('recap.title')

  if (data.expense_count === 0) {
    return (
      <Card className="space-y-2">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-400">
          {title}
        </h2>
        <p className="text-sm text-slate-400">{t('recap.empty')}</p>
      </Card>
    )
  }

  const start = data.period_start ? formatDate(data.period_start, locale) : null
  const end = data.period_end ? formatDate(data.period_end, locale) : null
  const activity =
    start && end && start !== end
      ? t('recap.activity', {
          count: data.expense_count,
          start,
          end,
          amount: formatMoney(data.total_spend_minor, data.currency, locale),
        })
      : t('recap.activitySingle', {
          count: data.expense_count,
          date: start ?? end ?? '',
          amount: formatMoney(data.total_spend_minor, data.currency, locale),
        })

  return (
    <Card className="space-y-2 border-white/10 bg-white/[0.03]">
      <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-400">
        {title}
      </h2>
      {data.narrative ? (
        <div className="rounded-xl border border-mint-400/15 bg-mint-400/[0.05] p-3">
          <p className="text-xs font-semibold uppercase tracking-wide text-mint-300">
            {t('recap.aiSummary')}
          </p>
          <p className="mt-1 text-sm text-slate-200">{data.narrative}</p>
        </div>
      ) : null}
      <ul className="list-disc space-y-1 pl-4 text-sm text-slate-300">
        <li>{activity}</li>
        {data.top_category ? (
          <li>
            {t('recap.category', {
              category: categoryLabel(data.top_category.category, t),
              percent: data.top_category.percent,
            })}
          </li>
        ) : null}
        {data.top_contributor ? (
          <li>
            {t('recap.contributor', {
              name: data.top_contributor.display_name,
              amount: formatMoney(
                data.top_contributor.amount_minor,
                data.currency,
                locale,
              ),
            })}
          </li>
        ) : null}
        <li>{data.settled ? t('recap.settled') : t('recap.openBalance')}</li>
      </ul>
    </Card>
  )
}
