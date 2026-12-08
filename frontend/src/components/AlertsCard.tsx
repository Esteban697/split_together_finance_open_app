import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import { useAuth } from '../auth/context'
import { useI18n } from '../i18n'
import { api } from '../lib/api'
import { formatMoney } from '../lib/format'
import type { AlertItem } from '../lib/types'
import { Badge, Card } from './ui'

const LAST_SEEN_KEY = 'splittogether.alertsLastSeenAt'

function readLastSeen(): string | undefined {
  try {
    return window.localStorage.getItem(LAST_SEEN_KEY) ?? undefined
  } catch {
    return undefined
  }
}

function storeLastSeen(): void {
  try {
    window.localStorage.setItem(LAST_SEEN_KEY, new Date().toISOString())
  } catch {
    // The alerts still work without local persistence.
  }
}

export function AlertsCard() {
  const { token } = useAuth()
  const { locale, t } = useI18n()
  const [alerts, setAlerts] = useState<AlertItem[] | null>(null)

  useEffect(() => {
    let active = true
    if (!token) {
      setAlerts(null)
      return () => {
        active = false
      }
    }
    api.getAlerts(token, readLastSeen()).then(
      (result) => {
        if (active) {
          setAlerts(result)
          storeLastSeen()
        }
      },
      () => {
        if (active) {
          setAlerts(null)
        }
      },
    )
    return () => {
      active = false
    }
  }, [token])

  if (!alerts || alerts.length === 0) {
    return null
  }

  function alertText(alert: AlertItem): string {
    const params = alert.params
    switch (alert.type) {
      case 'over_budget':
        return t(
          params.projected === 'true'
            ? 'alerts.projectedOverBudget'
            : 'alerts.overBudget',
          {
            group: alert.group_name,
            amount: formatMoney(Number(params.over_minor ?? 0), alert.currency, locale),
          },
        )
      case 'budget_period_ending':
        return Number(params.days) === 0
          ? t('alerts.budgetEndingToday', { group: alert.group_name })
          : t('alerts.budgetEnding', {
              group: alert.group_name,
              days: Number(params.days ?? 0),
            })
      case 'inactive_open_balance':
        return t('alerts.inactiveOpenBalance', {
          group: alert.group_name,
          days: Number(params.days ?? 0),
        })
      case 'new_activity':
        return t(
          Number(params.count) === 1
            ? 'alerts.newActivityOne'
            : 'alerts.newActivityOther',
          {
            group: alert.group_name,
            count: Number(params.count ?? 0),
          },
        )
    }
  }

  function alertLink(alert: AlertItem): string {
    if (alert.type === 'inactive_open_balance') {
      return `/groups/${alert.group_id}?tab=balances`
    }
    if (alert.type === 'new_activity') {
      return `/groups/${alert.group_id}?tab=expenses`
    }
    return `/groups/${alert.group_id}`
  }

  return (
    <Card className="space-y-3 border-amber-400/20 bg-amber-400/[0.04]">
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-amber-100">
          {t('alerts.title')}
        </h2>
        <Badge tone="amber">{alerts.length}</Badge>
      </div>
      <ul className="space-y-2">
        {alerts.map((alert) => (
          <li key={alert.id}>
            <Link
              to={alertLink(alert)}
              className="block rounded-xl border border-white/10 bg-white/[0.03] px-3 py-2 text-sm text-slate-200 transition hover:border-amber-300/30 hover:bg-white/[0.06]"
            >
              {alertText(alert)}
            </Link>
          </li>
        ))}
      </ul>
    </Card>
  )
}
