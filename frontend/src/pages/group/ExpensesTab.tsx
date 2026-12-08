import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'

import { useAuth } from '../../auth/context'
import { useI18n } from '../../i18n'
import { api, errorMessage } from '../../lib/api'
import type { Expense, Group, Member } from '../../lib/types'
import { ExpenseRow } from '../../components/ExpenseRow'
import { Alert, Button, EmptyState, PageSpinner, Spinner } from '../../components/ui'
import { PlusIcon } from '../../components/icons'

export function ExpensesTab({
  group,
  members,
}: {
  group: Group
  members: Member[]
}) {
  const { token, me } = useAuth()
  const { t } = useI18n()
  const navigate = useNavigate()
  const [items, setItems] = useState<Expense[]>([])
  const [cursor, setCursor] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    setLoading(true)
    setError(null)
    setItems([])
    setCursor(null)

    if (!token) {
      setLoading(false)
      return () => {
        active = false
      }
    }

    api.listExpenses(token, group.id, { limit: 25 }).then(
      (page) => {
        if (active) {
          setItems(page.items)
          setCursor(page.next_cursor)
          setLoading(false)
        }
      },
      (loadError: unknown) => {
        if (active) {
          setError(errorMessage(loadError, t))
          setLoading(false)
        }
      },
    )

    return () => {
      active = false
    }
  }, [token, group.id, t])

  async function loadMore() {
    if (!token || !cursor) {
      return
    }
    setLoadingMore(true)
    try {
      const page = await api.listExpenses(token, group.id, { limit: 25, cursor })
      setItems((previous) => [...previous, ...page.items])
      setCursor(page.next_cursor)
    } catch (loadError) {
      setError(errorMessage(loadError, t))
    } finally {
      setLoadingMore(false)
    }
  }

  const memberNames = new Map(
    members.map((member) => [member.user_id, member.display_name] as const),
  )

  if (loading) {
    return <PageSpinner />
  }

  if (error) {
    return <Alert>{error}</Alert>
  }

  if (items.length === 0) {
    return (
      <EmptyState
        title={t('expenses.emptyTitle')}
        action={
          group.archived_at ? undefined : (
            <Button onClick={() => navigate(`/groups/${group.id}/expenses/new`)}>
              <PlusIcon className="size-4" />
              {t('expenses.addFirst')}
            </Button>
          )
        }
      >
        {group.archived_at ? t('expenses.emptyArchived') : t('expenses.emptyBody')}
      </EmptyState>
    )
  }

  return (
    <div className="space-y-3">
      <div className="space-y-2">
        {items.map((expense) => (
          <ExpenseRow
            key={expense.id}
            expense={expense}
            memberNames={memberNames}
            meId={me?.id ?? null}
            to={`/groups/${group.id}/expenses/${expense.id}`}
          />
        ))}
      </div>

      {cursor ? (
        <Button
          variant="secondary"
          className="w-full"
          onClick={loadMore}
          disabled={loadingMore}
        >
          {loadingMore ? <Spinner /> : null}
          {t('expenses.loadMore')}
        </Button>
      ) : null}
    </div>
  )
}
