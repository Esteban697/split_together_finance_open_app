import { useEffect, useMemo, useRef, useState, type FormEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'

import { useAuth } from '../auth/context'
import { api, errorMessage } from '../lib/api'
import { cn } from '../lib/cn'
import {
  EXPENSE_CATEGORIES,
  categoryLabel,
  formatMoney,
  minorToInput,
  parseMoneyToMinor,
  todayISO,
} from '../lib/format'
import type {
  Allocation,
  Expense,
  ExpensePreview,
  ExpenseWrite,
  Group,
  Member,
  SplitInput,
  SplitMethod,
} from '../lib/types'
import {
  Alert,
  Button,
  Card,
  Field,
  Input,
  PageSpinner,
  Select,
  Spinner,
} from '../components/ui'
import { ArrowLeftIcon, PlusIcon, TrashIcon } from '../components/icons'

interface ItemRow {
  id: string
  description: string
  amount: string
  participantIds: string[]
}

const METHODS: Array<{ id: SplitMethod; label: string }> = [
  { id: 'equal', label: 'Equally' },
  { id: 'exact', label: 'Exact amounts' },
  { id: 'percentage', label: 'Percentages' },
  { id: 'weighted', label: 'Weighted shares' },
  { id: 'itemized', label: 'Itemized' },
]

function newItem(): ItemRow {
  return {
    id: crypto.randomUUID(),
    description: '',
    amount: '',
    participantIds: [],
  }
}

export function ExpenseFormPage() {
  const { groupId, expenseId } = useParams<{
    groupId: string
    expenseId?: string
  }>()
  const editing = Boolean(expenseId)
  const { token, me } = useAuth()
  const navigate = useNavigate()

  const [group, setGroup] = useState<Group | null>(null)
  const [members, setMembers] = useState<Member[]>([])
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)

  const [description, setDescription] = useState('')
  const [amount, setAmount] = useState('')
  const [category, setCategory] = useState('other')
  const [date, setDate] = useState(todayISO())
  const [payerId, setPayerId] = useState('')
  const [participantIds, setParticipantIds] = useState<string[]>([])
  const [method, setMethod] = useState<SplitMethod>('equal')
  const [exact, setExact] = useState<Record<string, string>>({})
  const [percentages, setPercentages] = useState<Record<string, string>>({})
  const [weights, setWeights] = useState<Record<string, string>>({})
  const [items, setItems] = useState<ItemRow[]>([newItem()])
  const [notes, setNotes] = useState('')
  const [notice, setNotice] = useState<string | null>(null)

  const [preview, setPreview] = useState<ExpensePreview | null>(null)
  const [previewError, setPreviewError] = useState<string | null>(null)
  const [previewing, setPreviewing] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const idempotencyKey = useRef<string>(crypto.randomUUID())

  useEffect(() => {
    let active = true

    async function load() {
      if (!token || !groupId) {
        return
      }
      setLoading(true)
      setLoadError(null)
      try {
        const [loadedGroup, loadedMembers] = await Promise.all([
          api.getGroup(token, groupId),
          api.listMembers(token, groupId),
        ])
        if (!active) {
          return
        }

        setGroup(loadedGroup)
        setMembers(loadedMembers)
        const activeMembers = loadedMembers.filter((member) => member.status === 'active')
        const defaultPayer =
          activeMembers.find((member) => member.user_id === me?.id)?.user_id ??
          activeMembers[0]?.user_id ??
          ''

        if (!expenseId) {
          setPayerId(defaultPayer)
          setParticipantIds(activeMembers.map((member) => member.user_id))
          return
        }

        const expense: Expense = await api.getExpense(token, expenseId)
        if (!active) {
          return
        }

        const notices: string[] = []
        setDescription(expense.description)
        setAmount(minorToInput(expense.amount_minor, expense.currency))
        setCategory(expense.category)
        setDate(expense.expense_date)
        setNotes(expense.notes ?? '')

        const payer =
          expense.payer_allocations.length === 1
            ? expense.payer_allocations[0].user_id
            : defaultPayer
        setPayerId(
          activeMembers.some((member) => member.user_id === payer)
            ? payer
            : defaultPayer,
        )
        if (expense.payer_allocations.length > 1) {
          notices.push(
            'This expense has multiple payers; saving will use a single payer.',
          )
        }

        const allocationIds = expense.allocations.map((allocation) => allocation.user_id)
        const activeAllocationIds = allocationIds.filter((userId) =>
          activeMembers.some((member) => member.user_id === userId),
        )
        if (activeAllocationIds.length !== allocationIds.length) {
          notices.push('Some participants are no longer active and were removed from the split.')
        }
        setParticipantIds(activeAllocationIds)

        if (expense.split_method === 'equal') {
          setMethod('equal')
        } else if (expense.split_method === 'exact') {
          setMethod('exact')
          const exactInputs: Record<string, string> = {}
          for (const allocation of expense.allocations) {
            exactInputs[allocation.user_id] = minorToInput(
              allocation.amount_minor,
              expense.currency,
            )
          }
          setExact(exactInputs)
        } else {
          setMethod('equal')
          notices.push(
            'This expense used an advanced split. Review the split below; saving will recalculate the shares.',
          )
        }

        setNotice(notices.length > 0 ? notices.join(' ') : null)
      } catch (loadFailure) {
        if (active) {
          setLoadError(errorMessage(loadFailure))
        }
      } finally {
        if (active) {
          setLoading(false)
        }
      }
    }

    void load()
    return () => {
      active = false
    }
  }, [token, groupId, expenseId, me?.id])

  const activeMembers = useMemo(
    () => members.filter((member) => member.status === 'active'),
    [members],
  )
  const memberNames = useMemo(
    () => new Map(members.map((member) => [member.user_id, member.display_name] as const)),
    [members],
  )
  const currency = group?.currency ?? 'EUR'
  const amountMinor = useMemo(
    () => parseMoneyToMinor(amount, currency),
    [amount, currency],
  )

  const payload = useMemo<ExpenseWrite | null>(() => {
    if (!group || amountMinor === null || amountMinor <= 0) {
      return null
    }
    const trimmedDescription = description.trim()
    if (!trimmedDescription || !payerId) {
      return null
    }

    let split: SplitInput | null = null

    if (method === 'equal') {
      if (participantIds.length === 0) {
        return null
      }
      split = { method: 'equal', participant_user_ids: participantIds }
    } else if (method === 'exact') {
      if (participantIds.length === 0) {
        return null
      }
      const allocations: Allocation[] = []
      for (const userId of participantIds) {
        const raw = exact[userId] ?? ''
        if (!raw.trim()) {
          return null
        }
        const minor = parseMoneyToMinor(raw, currency)
        if (minor === null) {
          return null
        }
        allocations.push({ user_id: userId, amount_minor: minor })
      }
      split = { method: 'exact', allocations }
    } else if (method === 'percentage') {
      if (participantIds.length === 0) {
        return null
      }
      const allocations: Array<{ user_id: string; basis_points: number }> = []
      for (const userId of participantIds) {
        const raw = (percentages[userId] ?? '').trim().replace(',', '.')
        if (!raw) {
          return null
        }
        const value = Number(raw)
        if (!Number.isFinite(value) || value < 0 || value > 100) {
          return null
        }
        allocations.push({ user_id: userId, basis_points: Math.round(value * 100) })
      }
      split = { method: 'percentage', allocations }
    } else if (method === 'weighted') {
      if (participantIds.length === 0) {
        return null
      }
      const allocations: Array<{ user_id: string; weight: number }> = []
      for (const userId of participantIds) {
        const raw = (weights[userId] ?? '').trim()
        if (!raw) {
          return null
        }
        const value = Number.parseInt(raw, 10)
        if (!Number.isFinite(value) || value <= 0) {
          return null
        }
        allocations.push({ user_id: userId, weight: value })
      }
      split = { method: 'weighted', allocations }
    } else {
      const builtItems: Array<{
        description: string
        amount_minor: number
        participant_user_ids: string[]
      }> = []
      for (const item of items) {
        const itemDescription = item.description.trim()
        const itemAmount = parseMoneyToMinor(item.amount, currency)
        if (
          !itemDescription ||
          itemAmount === null ||
          itemAmount <= 0 ||
          item.participantIds.length === 0
        ) {
          return null
        }
        builtItems.push({
          description: itemDescription,
          amount_minor: itemAmount,
          participant_user_ids: item.participantIds,
        })
      }
      if (builtItems.length === 0) {
        return null
      }
      split = { method: 'itemized', items: builtItems }
    }

    return {
      description: trimmedDescription,
      amount_minor: amountMinor,
      currency: group.currency,
      category,
      expense_date: date || undefined,
      payer_allocations: [{ user_id: payerId, amount_minor: amountMinor }],
      split,
      notes: notes.trim() || undefined,
    }
  }, [
    group,
    amountMinor,
    description,
    payerId,
    method,
    participantIds,
    exact,
    percentages,
    weights,
    items,
    category,
    date,
    notes,
    currency,
  ])

  useEffect(() => {
    if (!payload || !token || !groupId) {
      setPreview(null)
      setPreviewError(null)
      return
    }

    let active = true
    const timer = window.setTimeout(() => {
      setPreviewing(true)
      setPreviewError(null)
      api.previewExpense(token, groupId, payload).then(
        (result) => {
          if (active) {
            setPreview(result)
          }
        },
        (previewFailure: unknown) => {
          if (active) {
            setPreview(null)
            setPreviewError(errorMessage(previewFailure))
          }
        },
      ).finally(() => {
        if (active) {
          setPreviewing(false)
        }
      })
    }, 350)

    return () => {
      active = false
      window.clearTimeout(timer)
    }
  }, [payload, token, groupId])

  function toggleParticipant(userId: string) {
    setParticipantIds((previous) =>
      previous.includes(userId)
        ? previous.filter((id) => id !== userId)
        : [...previous, userId],
    )
  }

  function toggleItemParticipant(itemId: string, userId: string) {
    setItems((previous) =>
      previous.map((item) =>
        item.id === itemId
          ? {
              ...item,
              participantIds: item.participantIds.includes(userId)
                ? item.participantIds.filter((id) => id !== userId)
                : [...item.participantIds, userId],
            }
          : item,
      ),
    )
  }

  function updateItem(itemId: string, patch: Partial<ItemRow>) {
    setItems((previous) =>
      previous.map((item) => (item.id === itemId ? { ...item, ...patch } : item)),
    )
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    if (!token || !groupId) {
      return
    }
    if (!payload) {
      setError('Complete every field, including a split that reconciles.')
      return
    }
    setSaving(true)
    setError(null)
    try {
      if (editing && expenseId) {
        await api.updateExpense(token, expenseId, payload)
      } else {
        await api.createExpense(token, groupId, payload, idempotencyKey.current)
      }
      navigate(`/groups/${groupId}?tab=expenses`)
    } catch (submitError) {
      setError(errorMessage(submitError))
    } finally {
      setSaving(false)
    }
  }

  if (loading && !group) {
    return <PageSpinner />
  }

  if (loadError || !group) {
    return (
      <div className="space-y-4">
        <Alert>{loadError ?? 'Group not found.'}</Alert>
        <Link to="/groups" className="text-sm text-mint-300">
          Back to groups
        </Link>
      </div>
    )
  }

  if (group.archived_at && !editing) {
    return <Alert>This group is archived and read-only.</Alert>
  }

  const nameFor = (userId: string) => memberNames.get(userId) ?? 'Member'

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
        <h1 className="mt-3 text-2xl font-semibold tracking-tight text-white">
          {editing ? 'Edit expense' : 'New expense'}
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          {group.name} · {group.currency}
        </p>
      </div>

      {notice ? <Alert tone="info">{notice}</Alert> : null}

      <form className="space-y-4" onSubmit={handleSubmit}>
        <Card className="space-y-4">
          <Field label={`Amount (${group.currency})`}>
            <Input
              inputMode="decimal"
              value={amount}
              onChange={(event) => setAmount(event.target.value)}
              placeholder="0.00"
              required
              autoFocus
            />
          </Field>

          <Field label="Description">
            <Input
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              placeholder="Dinner at Casa Pepe"
              required
              maxLength={200}
            />
          </Field>

          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Category">
              <Select
                value={category}
                onChange={(event) => setCategory(event.target.value)}
              >
                {EXPENSE_CATEGORIES.map((value) => (
                  <option key={value} value={value}>
                    {categoryLabel(value)}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Date">
              <Input
                type="date"
                value={date}
                onChange={(event) => setDate(event.target.value)}
              />
            </Field>
          </div>

          <Field label="Paid by">
            <Select
              value={payerId}
              onChange={(event) => setPayerId(event.target.value)}
              required
            >
              <option value="">Select a member</option>
              {activeMembers.map((member) => (
                <option key={member.user_id} value={member.user_id}>
                  {member.display_name}
                </option>
              ))}
            </Select>
          </Field>
        </Card>

        <Card className="space-y-4">
          <div>
            <h2 className="text-lg font-semibold text-white">Split</h2>
            <p className="mt-1 text-xs text-slate-500">
              The preview uses the same calculation service as saving.
            </p>
          </div>

          <Field label="Method">
            <Select
              value={method}
              onChange={(event) => setMethod(event.target.value as SplitMethod)}
            >
              {METHODS.map((option) => (
                <option key={option.id} value={option.id}>
                  {option.label}
                </option>
              ))}
            </Select>
          </Field>

          {method !== 'itemized' ? (
            <div className="space-y-1.5">
              <span className="block text-xs font-semibold uppercase tracking-wide text-slate-400">
                Participants
              </span>
              <div className="flex flex-wrap gap-2">
                {activeMembers.map((member) => {
                  const selected = participantIds.includes(member.user_id)
                  return (
                    <button
                      key={member.user_id}
                      type="button"
                      onClick={() => toggleParticipant(member.user_id)}
                      className={cn(
                        'rounded-full border px-3 py-1.5 text-sm transition',
                        selected
                          ? 'border-mint-400/40 bg-mint-400/15 text-mint-200'
                          : 'border-white/10 bg-white/5 text-slate-300 hover:bg-white/10',
                      )}
                    >
                      {member.display_name}
                    </button>
                  )
                })}
              </div>
            </div>
          ) : null}

          {method === 'equal' ? (
            <p className="text-xs text-slate-500">
              Split equally between {participantIds.length} participant
              {participantIds.length === 1 ? '' : 's'}. Remainder cents go to the lowest
              participant IDs.
            </p>
          ) : null}

          {method === 'exact' ? (
            <div className="space-y-2">
              {participantIds.map((userId) => (
                <div key={userId} className="flex items-center gap-3">
                  <span className="min-w-0 flex-1 truncate text-sm text-slate-300">
                    {nameFor(userId)}
                  </span>
                  <Input
                    className="w-32 text-right"
                    inputMode="decimal"
                    value={exact[userId] ?? ''}
                    onChange={(event) =>
                      setExact((previous) => ({
                        ...previous,
                        [userId]: event.target.value,
                      }))
                    }
                    placeholder={`0.00 ${group.currency}`}
                  />
                </div>
              ))}
            </div>
          ) : null}

          {method === 'percentage' ? (
            <div className="space-y-2">
              {participantIds.map((userId) => (
                <div key={userId} className="flex items-center gap-3">
                  <span className="min-w-0 flex-1 truncate text-sm text-slate-300">
                    {nameFor(userId)}
                  </span>
                  <div className="flex items-center gap-1">
                    <Input
                      className="w-24 text-right"
                      inputMode="decimal"
                      value={percentages[userId] ?? ''}
                      onChange={(event) =>
                        setPercentages((previous) => ({
                          ...previous,
                          [userId]: event.target.value,
                        }))
                      }
                      placeholder="0"
                    />
                    <span className="text-sm text-slate-500">%</span>
                  </div>
                </div>
              ))}
              <p className="text-xs text-slate-500">Percentages must total 100%.</p>
            </div>
          ) : null}

          {method === 'weighted' ? (
            <div className="space-y-2">
              {participantIds.map((userId) => (
                <div key={userId} className="flex items-center gap-3">
                  <span className="min-w-0 flex-1 truncate text-sm text-slate-300">
                    {nameFor(userId)}
                  </span>
                  <Input
                    className="w-24 text-right"
                    inputMode="numeric"
                    value={weights[userId] ?? ''}
                    onChange={(event) =>
                      setWeights((previous) => ({
                        ...previous,
                        [userId]: event.target.value,
                      }))
                    }
                    placeholder="1"
                  />
                </div>
              ))}
              <p className="text-xs text-slate-500">
                Weights are positive whole numbers, e.g. 2:1:1.
              </p>
            </div>
          ) : null}

          {method === 'itemized' ? (
            <div className="space-y-3">
              {items.map((item, index) => (
                <div
                  key={item.id}
                  className="space-y-3 rounded-xl border border-white/10 bg-night-900/60 p-3"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                      Item {index + 1}
                    </span>
                    {items.length > 1 ? (
                      <Button
                        variant="ghost"
                        className="px-2 py-1"
                        onClick={() =>
                          setItems((previous) =>
                            previous.filter((row) => row.id !== item.id),
                          )
                        }
                        aria-label="Remove item"
                      >
                        <TrashIcon className="size-4" />
                      </Button>
                    ) : null}
                  </div>

                  <Input
                    value={item.description}
                    onChange={(event) =>
                      updateItem(item.id, { description: event.target.value })
                    }
                    placeholder="Paella"
                    maxLength={200}
                  />
                  <Input
                    inputMode="decimal"
                    value={item.amount}
                    onChange={(event) =>
                      updateItem(item.id, { amount: event.target.value })
                    }
                    placeholder={`Amount (${group.currency})`}
                  />

                  <div className="flex flex-wrap gap-2">
                    {activeMembers.map((member) => {
                      const selected = item.participantIds.includes(member.user_id)
                      return (
                        <button
                          key={member.user_id}
                          type="button"
                          onClick={() => toggleItemParticipant(item.id, member.user_id)}
                          className={cn(
                            'rounded-full border px-3 py-1 text-xs transition',
                            selected
                              ? 'border-mint-400/40 bg-mint-400/15 text-mint-200'
                              : 'border-white/10 bg-white/5 text-slate-300 hover:bg-white/10',
                          )}
                        >
                          {member.display_name}
                        </button>
                      )
                    })}
                  </div>
                </div>
              ))}

              <Button
                variant="secondary"
                onClick={() => setItems((previous) => [...previous, newItem()])}
              >
                <PlusIcon className="size-4" />
                Add item
              </Button>
              <p className="text-xs text-slate-500">
                Item amounts must total the expense amount. Each item is split equally
                between its selected participants.
              </p>
            </div>
          ) : null}

          <Field label="Notes" hint="Optional">
            <Input
              value={notes}
              onChange={(event) => setNotes(event.target.value)}
              placeholder="Receipt, context, anything useful"
              maxLength={2000}
            />
          </Field>
        </Card>

        <Card className="space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-lg font-semibold text-white">Preview</h2>
            {previewing ? <Spinner className="text-mint-300" /> : null}
          </div>

          {previewError ? <Alert>{previewError}</Alert> : null}

          {preview ? (
            <div className="space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
                <span>
                  Shares total{' '}
                  {formatMoney(preview.validation.total_shares_minor, preview.expense.currency)}
                </span>
                <span>
                  Remaining {formatMoney(preview.validation.remaining_minor, preview.expense.currency)}
                </span>
              </div>
              <div className="space-y-1">
                {preview.allocations.map((allocation) => (
                  <div
                    key={allocation.user_id}
                    className="flex items-center justify-between gap-3 rounded-lg bg-night-900/60 px-3 py-2 text-sm"
                  >
                    <span className="text-slate-300">{nameFor(allocation.user_id)}</span>
                    <span className="font-medium text-white">
                      {formatMoney(allocation.amount_minor, preview.expense.currency)}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <p className="text-sm text-slate-500">
              Complete the fields above to see how this expense splits.
            </p>
          )}
        </Card>

        {error ? <Alert>{error}</Alert> : null}

        <div className="flex flex-wrap justify-end gap-2">
          <Button variant="ghost" onClick={() => navigate(`/groups/${group.id}?tab=expenses`)}>
            Cancel
          </Button>
          <Button type="submit" disabled={saving || !payload}>
            {saving ? <Spinner /> : null}
            {editing ? 'Save changes' : 'Create expense'}
          </Button>
        </div>
      </form>
    </div>
  )
}
