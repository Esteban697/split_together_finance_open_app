import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'

import { useAuth } from '../auth/context'
import { useI18n } from '../i18n'
import { api, errorMessage } from '../lib/api'
import type { Group, Member } from '../lib/types'
import { useAsync } from '../lib/useAsync'
import { Alert, Badge, Button, PageSpinner } from '../components/ui'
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
}

export function GroupPage() {
  const { groupId } = useParams<{ groupId: string }>()
  const { token } = useAuth()
  const { t } = useI18n()
  const navigate = useNavigate()
  const [searchParams, setSearchParams] = useSearchParams()

  const result = useAsync<GroupData>(async () => {
    if (!token || !groupId) {
      throw new Error(t('expenses.form.groupNotFound'))
    }
    const [group, members] = await Promise.all([
      api.getGroup(token, groupId),
      api.listMembers(token, groupId),
    ])
    return { group, members }
  }, [token, groupId, t])

  const requestedTab = searchParams.get('tab') as Tab | null
  const activeTab =
    requestedTab && TABS.some((tab) => tab.id === requestedTab)
      ? requestedTab
      : 'expenses'

  if (result.loading && !result.data) {
    return <PageSpinner />
  }

  if (result.error) {
    return <Alert>{errorMessage(result.error, t)}</Alert>
  }

  if (!result.data) {
    return null
  }

  const { group, members } = result.data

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
              <h1 className="text-2xl font-semibold tracking-tight text-white">
                {group.name}
              </h1>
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
        />
      ) : null}
      {activeTab === 'settings' ? (
        <SettingsTab group={group} onChanged={result.reload} />
      ) : null}
    </div>
  )
}
