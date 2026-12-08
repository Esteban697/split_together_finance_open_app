import { useAuth } from '../auth/context'
import { useI18n } from '../i18n'
import { api, errorMessage } from '../lib/api'
import type { Expense, Group } from '../lib/types'
import { useAsync } from '../lib/useAsync'
import { ExpenseRow } from '../components/ExpenseRow'
import { Alert, EmptyState, PageSpinner } from '../components/ui'

interface ActivityItem {
  expense: Expense
  group: Group
  memberNames: Map<string, string>
}

export function ActivityPage() {
  const { token, me } = useAuth()
  const { t } = useI18n()

  const result = useAsync<ActivityItem[]>(async () => {
    if (!token) {
      return []
    }
    const groups = await api.listGroups(token)
    const perGroup = await Promise.all(
      groups.map(async (group) => {
        const [page, members] = await Promise.all([
          api.listExpenses(token, group.id, { limit: 8 }),
          api.listMembers(token, group.id),
        ])
        const memberNames = new Map(
          members.map((member) => [member.user_id, member.display_name] as const),
        )
        return page.items.map((expense) => ({ expense, group, memberNames }))
      }),
    )
    return perGroup
      .flat()
      .sort((left, right) =>
        right.expense.created_at.localeCompare(left.expense.created_at),
      )
      .slice(0, 20)
  }, [token, me?.id])

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-white">
          {t('activity.title')}
        </h1>
        <p className="mt-1 text-sm text-slate-400">{t('activity.subtitle')}</p>
      </div>

      {result.error ? (
        <Alert>{errorMessage(result.error, t)}</Alert>
      ) : result.loading ? (
        <PageSpinner />
      ) : (result.data ?? []).length === 0 ? (
        <EmptyState title={t('activity.emptyTitle')}>{t('activity.emptyBody')}</EmptyState>
      ) : (
        <div className="space-y-2">
          {(result.data ?? []).map((item) => (
            <ExpenseRow
              key={item.expense.id}
              expense={item.expense}
              memberNames={item.memberNames}
              meId={me?.id ?? null}
              groupName={item.group.name}
              to={`/groups/${item.group.id}/expenses/${item.expense.id}`}
            />
          ))}
        </div>
      )}
    </div>
  )
}
