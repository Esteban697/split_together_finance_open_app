import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'

import { useAuth } from '../../auth/context'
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
          setError(errorMessage(loadError))
          setLoading(false)
        }
      },
    )

    return () => {
      active = false
    }
  }, [token, group.id])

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
      setError(errorMessage(loadError))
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
        title="No expenses yet"
        action={
          group.archived_at ? undefined : (
            <Button onClick={() => navigate(`/groups/${group.id}/expenses/new`)}>
              <PlusIcon className="size-4" />
              Add the first expense
            </Button>
          )
        }
      >
        {group.archived_at
          ? 'This group is archived and read-only.'
          : 'Add an expense to start tracking who owes what.'}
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
          Load more
        </Button>
      ) : null}
    </div>
  )
}
