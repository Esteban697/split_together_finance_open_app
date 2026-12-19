import { useEffect, useRef } from 'react'
import { Link, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom'

import { useAuth } from '../auth/context'
import { useI18n } from '../i18n'
import { api, errorMessage } from '../lib/api'
import { cn } from '../lib/cn'
import { formatMoney } from '../lib/format'
import { ensureGroupIcon, groupIconKey } from '../lib/groupIcons'
import type { Group, GroupBalances, Member } from '../lib/types'
import { myNet } from '../lib/useGroups'
import { useAsync } from '../lib/useAsync'
import { Alert, Badge, Button, PageSpinner } from '../components/ui'
import { GroupEmoji } from '../components/GroupEmoji'
import { GroupIntelligenceCard } from '../components/GroupIntelligenceCard'
import { GroupRecapCard } from '../components/GroupRecapCard'
import { ArrowLeftIcon, PlusIcon } from '../components/icons'
import { ExpensesTab } from './group/ExpensesTab'
import { BalancesTab } from './group/BalancesTab'
import { MembersTab } from './group/MembersTab'
import { SettingsTab } from './group/SettingsTab'

type Tab = 'expenses' | 'balances' | 'members' | 'settings'

const TABS: Array<{ id: Tab; labelKey: 'groups.tab.expenses' | 'groups.tab.balances' | 'groups.tab.members' | 'groups.tab.settings' }> = [
  { id: 'expenses', labelKey: 'groups.tab.expenses' },
  { id: 'balances', labelKey: 'groups.tab.balances' },
  { id: 'members', labelKey: 'groups.tab.members' },
  { id: 'settings', labelKey: 'groups.tab.settings' },
]

interface GroupData {
  group: Group
  members: Member[]
  balance: GroupBalances | null
}

export function GroupPage() {
  const { groupId } = useParams<{ groupId: string }>()
  const { me, token } = useAuth()
  const { locale, t } = useI18n()
  const navigate = useNavigate()
  const location = useLocation()
  const [searchParams, setSearchParams] = useSearchParams()

  const result = useAsync<GroupData>(async () => {
    if (!token || !groupId) {
      throw new Error(t('expenses.form.groupNotFound'))
    }
    const balancePromise = api.getBalances(token, groupId).catch(() => null)
    const [group, members, balance] = await Promise.all([
      api.getGroup(token, groupId),
      api.listMembers(token, groupId),
      balancePromise,
    ])
    return { group, members, balance }
  }, [token, groupId, t])

  const reloadGroup = result.reload
  const iconRequested = useRef<string | null>(null)
  useEffect(() => {
    const group = result.data?.group
    if (!token || !group) {
      return
    }
    const key = groupIconKey(group)
    if (
      group.icon ||
      group.my_role !== 'admin' ||
      group.archived_at ||
      iconRequested.current === key
    ) {
      return
    }
    iconRequested.current = key
    let active = true
    void ensureGroupIcon(token, group).then((chosen) => {
      if (active && chosen) {
        reloadGroup()
      }
    })
    return () => {
      active = false
    }
  }, [token, result.data?.group, reloadGroup])

  const requestedTab = searchParams.get('tab') as Tab | null
  const activeTab =
    requestedTab && TABS.some((tab) => tab.id === requestedTab)
      ? requestedTab
      : 'expenses'

  useEffect(() => {
    if (activeTab !== 'settings' || location.hash !== '#invite-people') {
      return
    }
    const frame = window.requestAnimationFrame(() => {
      document
        .getElementById('invite-people')
        ?.scrollIntoView({ behavior: 'smooth', block: 'start' })
    })
    return () => window.cancelAnimationFrame(frame)
  }, [activeTab, location.hash])

  if (result.loading && !result.data) {
    return <PageSpinner />
  }

  if (result.error) {
    return <Alert>{errorMessage(result.error, t)}</Alert>
  }

  if (!result.data) {
    return null
  }

  const { group, members, balance } = result.data
  const net = myNet(balance, me?.id)
  const balanceLabel =
    net === null
      ? null
      : net === 0
        ? t('groups.netSettled')
        : net > 0
          ? t('groups.netOwed', {
              amount: formatMoney(net, group.currency, locale),
            })
          : t('groups.netOwe', {
              amount: formatMoney(-net, group.currency, locale),
            })

  return (
    <div className="space-y-6">
      <div>
        <Link
          to="/groups"
          className="inline-flex items-center gap-1 text-sm text-slate-400 transition hover:text-white"
        >
          <ArrowLeftIcon className="size-4" />
          {t('groups.back')}
        </Link>

        <div className="mt-3 flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <GroupEmoji icon={group.icon} name={group.name} />
              <h1 className="text-2xl font-semibold tracking-tight text-white">
                {group.name}
              </h1>
              {balanceLabel ? (
                <button
                  type="button"
                  onClick={() => setSearchParams({ tab: 'balances' })}
                  title={t('groups.viewBalances')}
                  aria-label={`${balanceLabel}. ${t('groups.viewBalances')}`}
                  className={cn(
                    'inline-flex items-center rounded-full px-3 py-1 text-sm font-medium transition',
                    net !== null && net > 0
                      ? 'bg-mint-400/15 text-mint-200 hover:bg-mint-400/25'
                      : net !== null && net < 0
                        ? 'bg-rose-400/15 text-rose-200 hover:bg-rose-400/25'
                        : 'bg-white/10 text-slate-300 hover:bg-white/15',
                  )}
                >
                  {balanceLabel}
                </button>
              ) : null}
              {group.archived_at ? <Badge>{t('common.archived')}</Badge> : null}
              <Badge tone="slate">{group.currency}</Badge>
            </div>
            {group.description ? (
              <p className="mt-1 text-sm text-slate-400">{group.description}</p>
            ) : null}
          </div>

          {!group.archived_at ? (
            <Button
              onClick={() => navigate(`/groups/${group.id}/expenses/new`)}
              className="shrink-0"
            >
              <PlusIcon className="size-4" />
              {t('groups.addExpense')}
            </Button>
          ) : null}
        </div>
      </div>

      <GroupIntelligenceCard groupId={group.id} />
      <GroupRecapCard groupId={group.id} />

      <div
        className="flex gap-1 overflow-x-auto rounded-xl border border-white/10 bg-white/5 p-1"
        role="tablist"
        aria-label={t('groups.sections')}
      >
        {TABS.map((tab) => (
          <button
            key={tab.id}
            type="button"
            role="tab"
            aria-selected={activeTab === tab.id}
            onClick={() => setSearchParams({ tab: tab.id })}
            className={
              activeTab === tab.id
                ? 'flex-1 whitespace-nowrap rounded-lg bg-white/10 px-3 py-2 text-sm font-medium text-white'
                : 'flex-1 whitespace-nowrap rounded-lg px-3 py-2 text-sm text-slate-400 transition hover:text-white'
            }
          >
            {t(tab.labelKey)}
          </button>
        ))}
      </div>

      {activeTab === 'expenses' ? (
        <ExpensesTab group={group} members={members} />
      ) : null}
      {activeTab === 'balances' ? <BalancesTab group={group} /> : null}
      {activeTab === 'members' ? (
        <MembersTab
          group={group}
          members={members}
          onChanged={result.reload}
          onInvite={() =>
            navigate(`/groups/${group.id}?tab=settings#invite-people`)
          }
        />
      ) : null}
      {activeTab === 'settings' ? (
        <SettingsTab group={group} onChanged={result.reload} />
      ) : null}
    </div>
  )
}
