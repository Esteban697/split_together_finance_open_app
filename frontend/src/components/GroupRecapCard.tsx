import { useEffect, useState } from 'react'

import { useAuth } from '../auth/context'
import { useI18n } from '../i18n'
import { api } from '../lib/api'
import { categoryLabel, formatDate, formatMoney } from '../lib/format'
import type { GroupRecap } from '../lib/types'
import { CategoryIcon } from './CategoryIcon'
import { SparklesIcon } from './icons'
import { Card, Spinner } from './ui'

export function GroupRecapCard({ groupId }: { groupId: string }) {
  const { token } = useAuth()
  const { language, locale, t } = useI18n()
  const [data, setData] = useState<GroupRecap | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let active = true
    if (!token) {
      setData(null)
      setLoading(false)
      return () => {
        active = false
      }
    }
    setData(null)
    setLoading(true)
    api.getGroupRecap(token, groupId, language).then(
      (result) => {
        if (active) {
          setData(result)
          setLoading(false)
        }
      },
      () => {
        if (active) {
          setData(null)
          setLoading(false)
        }
      },
    )
    return () => {
      active = false
    }
  }, [token, groupId, language])

  if (loading) {
    return (
      <Card
        className="min-h-[10rem] space-y-3 border-white/10 bg-white/[0.03]"
        aria-busy="true"
        aria-live="polite"
      >
        <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-400">
          {t('recap.title')}
        </h2>
        <div className="flex items-center gap-2 text-sm text-slate-400">
          <Spinner className="size-4 text-mint-300" />
          {t('recap.loading')}
        </div>
        <div className="space-y-2" aria-hidden="true">
          <div className="h-3 w-2/3 animate-pulse rounded bg-white/10" />
          <div className="h-3 w-1/2 animate-pulse rounded bg-white/10" />
          <div className="h-3 w-3/4 animate-pulse rounded bg-white/10" />
        </div>
      </Card>
    )
  }

  if (!data) {
    return null
  }

  const title = data.archived ? t('recap.finalTitle') : t('recap.title')

  if (data.expense_count === 0) {
    return (
      <Card className="min-h-[10rem] space-y-2">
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
      ? t(
          data.expense_count === 1
            ? 'recap.activityOne'
            : 'recap.activity',
          {
            count: data.expense_count,
            start,
            end,
            amount: formatMoney(data.total_spend_minor, data.currency, locale),
          },
        )
      : t(
          data.expense_count === 1
            ? 'recap.activitySingleOne'
            : 'recap.activitySingle',
          {
            count: data.expense_count,
            date: start ?? end ?? '',
            amount: formatMoney(data.total_spend_minor, data.currency, locale),
          },
        )

  const forecast = data.forecast
  const forecastDate = forecast?.end_date
    ? formatDate(forecast.end_date, locale)
    : null
  const projectedAmount =
    forecast?.projected_total_minor != null
      ? formatMoney(forecast.projected_total_minor, data.currency, locale)
      : null
  const varianceAmount =
    forecast?.projected_over_under_minor != null
      ? formatMoney(
          Math.abs(forecast.projected_over_under_minor),
          data.currency,
          locale,
        )
      : null
  const forecastText = (() => {
    if (!forecast) {
      return null
    }
    if (forecast.status === 'budget_only') {
      return t('recap.forecastBudgetOnly')
    }
    if (forecast.status === 'not_started') {
      return t('recap.forecastNotStarted', { date: forecastDate ?? '' })
    }
    if (forecast.status === 'insufficient_data') {
      return t('recap.forecastInsufficient')
    }
    if (forecast.status === 'completed') {
      return t('recap.forecastCompleted', { amount: projectedAmount ?? '' })
    }
    if (forecast.status === 'over_budget') {
      return t('recap.forecastOver', { amount: varianceAmount ?? '' })
    }
    return t('recap.forecastOnTrack')
  })()

  return (
    <Card className="min-h-[10rem] space-y-2 border-white/10 bg-white/[0.03]">
      <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-400">
        {title}
      </h2>
      {data.narrative ? (
        <div className="rounded-xl border border-mint-400/15 bg-mint-400/[0.05] p-3">
          <p className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-mint-300">
            <SparklesIcon className="size-3.5" />
            {t('recap.aiSummary')}
          </p>
          <p className="mt-1 text-sm text-slate-200">{data.narrative}</p>
        </div>
      ) : null}
      {forecast ? (
        <div className="space-y-2 rounded-xl border border-white/10 bg-white/[0.03] p-3">
          <div className="flex items-center justify-between gap-3 text-sm">
            <span className="text-slate-300">{t('recap.budget')}</span>
            <span className="font-medium text-white">
              {formatMoney(forecast.budget_minor, data.currency, locale)}
            </span>
          </div>
          <div className="h-2 overflow-hidden rounded-full bg-white/10">
            <div
              className={`h-full rounded-full ${
                forecast.remaining_minor < 0 ? 'bg-rose-400' : 'bg-mint-400'
              }`}
              style={{
                width: `${Math.max(0, Math.min(100, forecast.percent_used))}%`,
              }}
            />
          </div>
          <p className="text-xs text-slate-400">
            {forecast.remaining_minor >= 0
              ? t('recap.budgetUsed', {
                  percent: forecast.percent_used,
                  amount: formatMoney(
                    forecast.remaining_minor,
                    data.currency,
                    locale,
                  ),
                })
              : t('recap.budgetOver', {
                  percent: forecast.percent_used,
                  amount: formatMoney(
                    -forecast.remaining_minor,
                    data.currency,
                    locale,
                  ),
                })}
          </p>
          {forecastText ? (
            <p className="text-xs text-slate-400">{forecastText}</p>
          ) : null}
          {projectedAmount && forecast.status !== 'completed' ? (
            <p className="text-xs text-slate-400">
              {t('recap.projected', { amount: projectedAmount })}
            </p>
          ) : null}
        </div>
      ) : null}
      <ul className="list-disc space-y-1 pl-4 text-sm text-slate-300">
        <li>{activity}</li>
        {data.top_category ? (
          <li className="flex items-center gap-2">
            <CategoryIcon
              category={data.top_category.category}
              className="size-8 shrink-0"
            />
            <span>
              {t('recap.category', {
                category: categoryLabel(data.top_category.category, t),
                percent: data.top_category.percent,
              })}
            </span>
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
