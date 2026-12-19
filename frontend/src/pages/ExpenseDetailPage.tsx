import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'

import { useAuth } from '../auth/context'
import { useI18n } from '../i18n'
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
import { CategoryIcon } from '../components/CategoryIcon'
import { ArrowLeftIcon, PencilIcon, TrashIcon } from '../components/icons'

const SPLIT_LABELS: Record<
  SplitMethod,
  | 'expenses.split.equal'
  | 'expenses.split.exact'
  | 'expenses.split.percentage'
  | 'expenses.split.weighted'
  | 'expenses.split.itemized'
> = {
  equal: 'expenses.split.equal',
  exact: 'expenses.split.exact',
  percentage: 'expenses.split.percentage',
  weighted: 'expenses.split.weighted',
  itemized: 'expenses.split.itemized',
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
  const { locale, t } = useI18n()
  const navigate = useNavigate()
  const [actionError, setActionError] = useState<string | null>(null)
  const [deleting, setDeleting] = useState(false)

  const result = useAsync<ExpenseDetailData>(async () => {
    if (!token || !groupId || !expenseId) {
      throw new Error(t('expenses.detail.notFound'))
    }
    const [expense, group, members] = await Promise.all([
      api.getExpense(token, expenseId),
      api.getGroup(token, groupId),
      api.listMembers(token, groupId),
    ])
    return { expense, group, members }
  }, [token, groupId, expenseId, t])

  if (result.loading && !result.data) {
    return <PageSpinner />
  }

  if (result.error) {
    return <Alert>{errorMessage(result.error, t)}</Alert>
  }

  if (!result.data) {
    return null
  }

  const { expense, group, members } = result.data
  const names = new Map(
    members.map((member) => [member.user_id, member.display_name] as const),
  )
  const nameFor = (userId: string) => names.get(userId) ?? t('common.memberFallback')
  const canChange =
    expense.created_by === me?.id || group.my_role === 'admin'
  const editable = canChange && group.archived_at === null

  async function deleteExpense() {
    if (!token) {
      return
    }
    const confirmed = window.confirm(
      t('expenses.detail.deleteConfirm', { description: expense.description }),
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
      setActionError(errorMessage(deleteError, t))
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
              {formatMoney(expense.amount_minor, expense.currency, locale)}
            </p>
            <div className="mt-2 flex flex-wrap items-center gap-2">
              <Badge tone="slate" className="gap-1.5 py-1 pl-1 pr-2.5">
                <CategoryIcon category={expense.category} className="size-5" />
                {categoryLabel(expense.category, t)}
              </Badge>
              <Badge tone="slate">{formatDate(expense.expense_date, locale)}</Badge>
              <Badge tone="mint">{t(SPLIT_LABELS[expense.split_method])}</Badge>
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
                {t('expenses.detail.edit')}
              </Button>
              <Button variant="danger" onClick={deleteExpense} disabled={deleting}>
                {deleting ? <Spinner /> : <TrashIcon className="size-4" />}
                {t('expenses.detail.delete')}
              </Button>
            </div>
          ) : null}
        </div>
      </div>

      {actionError ? <Alert>{actionError}</Alert> : null}
      {group.archived_at ? (
        <Alert tone="info">{t('expenses.detail.archived')}</Alert>
      ) : null}

      <div className="grid gap-4 sm:grid-cols-2">
        <Card className="space-y-2">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-400">
            {t('expenses.detail.paidBy')}
          </h2>
          {expense.payer_allocations.map((allocation) => (
            <div
              key={allocation.user_id}
              className="flex items-center justify-between gap-3 text-sm"
            >
              <span className="text-slate-300">{nameFor(allocation.user_id)}</span>
              <span className="font-medium text-white">
                {formatMoney(allocation.amount_minor, expense.currency, locale)}
              </span>
            </div>
          ))}
        </Card>

        <Card className="space-y-2">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-400">
            {t('expenses.detail.splitBetween')}
          </h2>
          {expense.allocations.map((allocation) => (
            <div
              key={allocation.user_id}
              className="flex items-center justify-between gap-3 text-sm"
            >
              <span className="text-slate-300">{nameFor(allocation.user_id)}</span>
              <span className="font-medium text-white">
                {formatMoney(allocation.amount_minor, expense.currency, locale)}
              </span>
            </div>
          ))}
        </Card>
      </div>

      {expense.notes ? (
        <Card className="space-y-2">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-400">
            {t('expenses.detail.notes')}
          </h2>
          <p className="whitespace-pre-wrap text-sm text-slate-300">{expense.notes}</p>
        </Card>
      ) : null}

      <p className="text-xs text-slate-500">
        {t('expenses.detail.addedBy', {
          name: nameFor(expense.created_by),
          date: new Date(expense.created_at).toLocaleString(locale),
        })}
      </p>
    </div>
  )
}
