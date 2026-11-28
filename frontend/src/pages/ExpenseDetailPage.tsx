import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'

import { useAuth } from '../auth/context'
import { api, errorMessage } from '../lib/api'
import {
  categoryLabel,
  formatDate,
  formatMoney,
} from '../lib/format'
import type { Group, Member, SplitMethod } from '../lib/types'
import { useAsync } from '../lib/useAsync'
import {
  Alert,
  Badge,
  Button,
  Card,
  PageSpinner,
  Spinner,
} from '../components/ui'
import { ArrowLeftIcon, PencilIcon, TrashIcon } from '../components/icons'

const SPLIT_LABELS: Record<SplitMethod, string> = {
  equal: 'Equally',
  exact: 'Exact amounts',
  percentage: 'Percentages',
  weighted: 'Weighted shares',
  itemized: 'Itemized',
}

interface ExpenseDetailData {
  group: Group
  members: Member[]
  expense: NonNullable<Awaited<ReturnType<typeof api.getExpense>>>
}

export function ExpenseDetailPage() {
  const { groupId, expenseId } = useParams<{
    groupId: string
    expenseId: string
  }>()
  const { token, me } = useAuth()
  const navigate = useNavigate()
  const [actionError, setActionError] = useState<string | null>(null)
  const [deleting, setDeleting] = useState(false)

  const result = useAsync<ExpenseDetailData>(async () => {
    if (!token || !groupId || !expenseId) {
      throw new Error('Expense not found.')
    }
    const [expense, group, members] = await Promise.all([
      api.getExpense(token, expenseId),
      api.getGroup(token, groupId),
      api.listMembers(token, groupId),
    ])
    return { expense, group, members }
  }, [token, groupId, expenseId])

  if (result.loading && !result.data) {
    return <PageSpinner />
  }

  if (result.error) {
    return <Alert>{errorMessage(result.error)}</Alert>
  }

  if (!result.data) {
    return null
  }

  const { expense, group, members } = result.data
  const names = new Map(
    members.map((member) => [member.user_id, member.display_name] as const),
  )
  const nameFor = (userId: string) => names.get(userId) ?? 'Member'
  const canChange =
    expense.created_by === me?.id || group.my_role === 'admin'
  const editable = canChange && group.archived_at === null

  async function deleteExpense() {
    if (!token) {
      return
    }
    const confirmed = window.confirm(
      `Delete “${expense.description}”? It disappears from balances but the record is kept.`,
    )
    if (!confirmed) {
      return
    }
    setDeleting(true)
    setActionError(null)
    try {
      await api.deleteExpense(token, expense.id)
      navigate(`/groups/${group.id}?tab=expenses`)
    } catch (deleteError) {
      setActionError(errorMessage(deleteError))
    } finally {
      setDeleting(false)
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <Link
          to={`/groups/${group.id}?tab=expenses`}
          className="inline-flex items-center gap-1 text-sm text-slate-400 transition hover:text-white"
        >
          <ArrowLeftIcon className="size-4" />
          {group.name}
        </Link>

        <div className="mt-3 flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight text-white">
              {expense.description}
            </h1>
            <p className="mt-1 text-3xl font-semibold text-mint-300">
              {formatMoney(expense.amount_minor, expense.currency)}
            </p>
            <div className="mt-2 flex flex-wrap items-center gap-2">
              <Badge tone="slate">{categoryLabel(expense.category)}</Badge>
              <Badge tone="slate">{formatDate(expense.expense_date)}</Badge>
              <Badge tone="mint">{SPLIT_LABELS[expense.split_method]}</Badge>
            </div>
          </div>

          {editable ? (
            <div className="flex gap-2">
              <Button
                variant="secondary"
                onClick={() =>
                  navigate(
                    `/groups/${group.id}/expenses/${expense.id}/edit`,
                  )
                }
              >
                <PencilIcon className="size-4" />
                Edit
              </Button>
              <Button variant="danger" onClick={deleteExpense} disabled={deleting}>
                {deleting ? <Spinner /> : <TrashIcon className="size-4" />}
                Delete
              </Button>
            </div>
          ) : null}
        </div>
      </div>

      {actionError ? <Alert>{actionError}</Alert> : null}
      {group.archived_at ? <Alert tone="info">This group is archived.</Alert> : null}

      <div className="grid gap-4 sm:grid-cols-2">
        <Card className="space-y-2">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-400">
            Paid by
          </h2>
          {expense.payer_allocations.map((allocation) => (
            <div
              key={allocation.user_id}
              className="flex items-center justify-between gap-3 text-sm"
            >
              <span className="text-slate-300">{nameFor(allocation.user_id)}</span>
              <span className="font-medium text-white">
                {formatMoney(allocation.amount_minor, expense.currency)}
              </span>
            </div>
          ))}
        </Card>

        <Card className="space-y-2">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-400">
            Split between
          </h2>
          {expense.allocations.map((allocation) => (
            <div
              key={allocation.user_id}
              className="flex items-center justify-between gap-3 text-sm"
            >
              <span className="text-slate-300">{nameFor(allocation.user_id)}</span>
              <span className="font-medium text-white">
                {formatMoney(allocation.amount_minor, expense.currency)}
              </span>
            </div>
          ))}
        </Card>
      </div>

      {expense.notes ? (
        <Card className="space-y-2">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-400">
            Notes
          </h2>
          <p className="whitespace-pre-wrap text-sm text-slate-300">{expense.notes}</p>
        </Card>
      ) : null}

      <p className="text-xs text-slate-500">
        Added by {nameFor(expense.created_by)} ·{' '}
        {new Date(expense.created_at).toLocaleString()}
      </p>
    </div>
  )
}
