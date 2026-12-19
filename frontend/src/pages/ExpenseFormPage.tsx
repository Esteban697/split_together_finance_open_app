import { useEffect, useMemo, useRef, useState, type FormEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'

import { useAuth } from '../auth/context'
import { useI18n } from '../i18n'
import type { TranslationKey } from '../i18n/translations'
import { api, errorMessage } from '../lib/api'
import { cn } from '../lib/cn'
import {
  categoryLabel,
  formatDate,
  formatMoney,
  minorToInput,
  parseMoneyToMinor,
  todayISO,
} from '../lib/format'
import type {
  Allocation,
  Expense,
  ExpensePresetSuggestion,
  ExpensePreview,
  ExpenseSuggestions,
  ExpenseWrite,
  Group,
  Member,
  SplitInput,
  SplitMethod,
} from '../lib/types'
import {
  Alert,
  Badge,
  Button,
  Card,
  Field,
  Input,
  PageSpinner,
  Select,
  Spinner,
} from '../components/ui'
import { CategoryIcon } from '../components/CategoryIcon'
import { CategoryPicker } from '../components/CategoryPicker'
import {
  ArrowLeftIcon,
  PlusIcon,
  SparklesIcon,
  TrashIcon,
} from '../components/icons'

interface ItemRow {
  id: string
  description: string
  amount: string
  participantIds: string[]
}

const METHODS: Array<{
  id: SplitMethod
  labelKey:
    | 'expenses.split.equal'
    | 'expenses.split.exact'
    | 'expenses.split.percentage'
    | 'expenses.split.weighted'
    | 'expenses.split.itemized'
}> = [
  { id: 'equal', labelKey: 'expenses.split.equal' },
  { id: 'exact', labelKey: 'expenses.split.exact' },
  { id: 'percentage', labelKey: 'expenses.split.percentage' },
  { id: 'weighted', labelKey: 'expenses.split.weighted' },
  { id: 'itemized', labelKey: 'expenses.split.itemized' },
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
  const { locale, t } = useI18n()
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
  const [noticeKeys, setNoticeKeys] = useState<TranslationKey[]>([])

  const [preview, setPreview] = useState<ExpensePreview | null>(null)
  const [previewError, setPreviewError] = useState<string | null>(null)
  const [previewing, setPreviewing] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [suggestions, setSuggestions] = useState<ExpenseSuggestions | null>(null)
  const [suggestionsLoading, setSuggestionsLoading] = useState(false)
  const [suggestionsUnavailable, setSuggestionsUnavailable] = useState(false)
  const [presetName, setPresetName] = useState('')
  const [presetSaving, setPresetSaving] = useState(false)
  const [presetError, setPresetError] = useState<string | null>(null)
  const [presetNotice, setPresetNotice] = useState<string | null>(null)

  const idempotencyKey = useRef<string>(crypto.randomUUID())
  const translateRef = useRef(t)

  useEffect(() => {
    translateRef.current = t
  }, [t])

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

        const notices: TranslationKey[] = []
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
          notices.push('expenses.form.multiplePayers')
        }

        const allocationIds = expense.allocations.map((allocation) => allocation.user_id)
        const activeAllocationIds = allocationIds.filter((userId) =>
          activeMembers.some((member) => member.user_id === userId),
        )
        if (activeAllocationIds.length !== allocationIds.length) {
          notices.push('expenses.form.inactiveParticipants')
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
          notices.push('expenses.form.advancedSplit')
        }

        setNoticeKeys(notices)
      } catch (loadFailure) {
        if (active) {
          setLoadError(errorMessage(loadFailure, translateRef.current))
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

  useEffect(() => {
    const trimmedDescription = description.trim()
    if (!token || !groupId || trimmedDescription.length < 3) {
      setSuggestions(null)
      setSuggestionsLoading(false)
      setSuggestionsUnavailable(false)
      return
    }
    let active = true
    setSuggestionsLoading(true)
    setSuggestionsUnavailable(false)
    const timer = window.setTimeout(() => {
      api
        .getExpenseSuggestions(token, groupId, {
          description: trimmedDescription,
          amount_minor: amountMinor ?? undefined,
          expense_date: date || undefined,
          expense_id: expenseId,
        })
        .then(
          (result) => {
            if (active) {
              setSuggestions(result)
              setSuggestionsLoading(false)
              setSuggestionsUnavailable(false)
            }
          },
          () => {
            if (active) {
              setSuggestions(null)
              setSuggestionsLoading(false)
              setSuggestionsUnavailable(true)
            }
          },
        )
    }, 900)
    return () => {
      active = false
      window.clearTimeout(timer)
    }
  }, [token, groupId, description, amountMinor, date, expenseId])

  const splitConfig = useMemo<SplitInput | null>(() => {
    if (method === 'equal') {
      if (participantIds.length === 0) {
        return null
      }
      return { method: 'equal', participant_user_ids: participantIds }
    }
    if (method === 'exact') {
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
      return { method: 'exact', allocations }
    }
    if (method === 'percentage') {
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
      return { method: 'percentage', allocations }
    }
    if (method === 'weighted') {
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
      return { method: 'weighted', allocations }
    }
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
    return { method: 'itemized', items: builtItems }
  }, [
    method,
    participantIds,
    exact,
    percentages,
    weights,
    items,
    currency,
  ])

  const payload = useMemo<ExpenseWrite | null>(() => {
    if (!group || !splitConfig || amountMinor === null || amountMinor <= 0) {
      return null
    }
    const trimmedDescription = description.trim()
    if (!trimmedDescription || !payerId) {
      return null
    }

    return {
      description: trimmedDescription,
      amount_minor: amountMinor,
      currency: group.currency,
      category,
      expense_date: date || undefined,
      payer_allocations: [{ user_id: payerId, amount_minor: amountMinor }],
      split: splitConfig,
      notes: notes.trim() || undefined,
    }
  }, [
    group,
    splitConfig,
    amountMinor,
    description,
    payerId,
    category,
    date,
    notes,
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
            setPreviewError(errorMessage(previewFailure, t))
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
  }, [payload, token, groupId, t])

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

  function applyPreset(preset: ExpensePresetSuggestion) {
    if (!group) {
      return
    }
    const split = preset.split
    setMethod(split.method)
    setError(null)

    if (split.method === 'equal') {
      setParticipantIds(split.participant_user_ids)
    } else if (split.method === 'exact') {
      setParticipantIds(split.allocations.map((allocation) => allocation.user_id))
      setExact(
        Object.fromEntries(
          split.allocations.map((allocation) => [
            allocation.user_id,
            minorToInput(allocation.amount_minor, group.currency),
          ]),
        ),
      )
    } else if (split.method === 'percentage') {
      setParticipantIds(split.allocations.map((allocation) => allocation.user_id))
      setPercentages(
        Object.fromEntries(
          split.allocations.map((allocation) => [
            allocation.user_id,
            String(allocation.basis_points / 100),
          ]),
        ),
      )
    } else if (split.method === 'weighted') {
      setParticipantIds(split.allocations.map((allocation) => allocation.user_id))
      setWeights(
        Object.fromEntries(
          split.allocations.map((allocation) => [
            allocation.user_id,
            String(allocation.weight),
          ]),
        ),
      )
    } else {
      setItems(
        split.items.map((item) => ({
          id: crypto.randomUUID(),
          description: item.description,
          amount: minorToInput(item.amount_minor, group.currency),
          participantIds: item.participant_user_ids,
        })),
      )
    }
  }

  async function saveSplitPreset() {
    if (!token || !groupId || !splitConfig) {
      return
    }
    const name = presetName.trim()
    if (!name) {
      return
    }
    setPresetSaving(true)
    setPresetError(null)
    setPresetNotice(null)
    try {
      const saved = await api.createPreset(token, groupId, {
        name,
        split: splitConfig,
      })
      setPresetName('')
      setPresetNotice(t('presets.saved'))
      setSuggestions((previous) =>
        previous
          ? {
              ...previous,
              presets: [
                ...previous.presets.filter((preset) => preset.id !== saved.id),
                { id: saved.id, name: saved.name, split: saved.split },
              ],
            }
          : previous,
      )
    } catch (saveError) {
      setPresetError(errorMessage(saveError, t))
    } finally {
      setPresetSaving(false)
    }
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    if (!token || !groupId) {
      return
    }
    if (!payload) {
      setError(t('expenses.form.completeFields'))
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
      setError(errorMessage(submitError, t))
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
        <Alert>{loadError ?? t('expenses.form.groupNotFound')}</Alert>
        <Link to="/groups" className="text-sm text-mint-300">
          {t('common.backToGroups')}
        </Link>
      </div>
    )
  }

  if (group.archived_at && !editing) {
    return <Alert>{t('groups.archivedReadOnly')}</Alert>
  }

  const nameFor = (userId: string) =>
    memberNames.get(userId) ?? t('common.memberFallback')
  const suggestedCategory =
    suggestions?.category && suggestions.category !== category
      ? suggestions.category
      : null
  const hasSuggestions =
    suggestedCategory !== null ||
    (suggestions?.duplicates.length ?? 0) > 0 ||
    (suggestions?.presets.length ?? 0) > 0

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
          {editing
            ? t('expenses.form.editTitle')
            : t('expenses.form.newTitle')}
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          {group.name} · {group.currency}
        </p>
      </div>

      {noticeKeys.length > 0 ? (
        <Alert tone="info">{noticeKeys.map((key) => t(key)).join(' ')}</Alert>
      ) : null}

      <form className="space-y-4" onSubmit={handleSubmit}>
        <Card className="space-y-4">
          <Field
            label={t('expenses.form.amountLabel', { currency: group.currency })}
          >
            <Input
              inputMode="decimal"
              value={amount}
              onChange={(event) => setAmount(event.target.value)}
              placeholder="0.00"
              required
              autoFocus
            />
          </Field>

          <Field label={t('expenses.form.descriptionLabel')}>
            <Input
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              placeholder={t('expenses.form.descriptionPlaceholder')}
              required
              maxLength={200}
            />
          </Field>

          <div className="grid min-w-0 grid-cols-1 gap-4 sm:grid-cols-2">
            <div className="min-w-0">
              <CategoryPicker
                value={category}
                onChange={setCategory}
                suggested={suggestedCategory}
              />
            </div>
            <Field label={t('expenses.form.dateLabel')}>
              <Input
                className="date-input"
                type="date"
                value={date}
                onChange={(event) => setDate(event.target.value)}
              />
            </Field>
          </div>

          <Field label={t('expenses.form.paidByLabel')}>
            <Select
              value={payerId}
              onChange={(event) => setPayerId(event.target.value)}
              required
            >
              <option value="">{t('common.selectMember')}</option>
              {activeMembers.map((member) => (
                <option key={member.user_id} value={member.user_id}>
                  {member.display_name}
                </option>
              ))}
            </Select>
          </Field>
        </Card>

        {description.trim().length >= 3 &&
        (suggestionsLoading || suggestions || suggestionsUnavailable) ? (
          <Card
            className="min-h-[9.5rem] space-y-3 border-mint-400/15 bg-mint-400/[0.03]"
            aria-busy={suggestionsLoading}
            aria-live="polite"
          >
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <SparklesIcon className="size-4 text-mint-300" />
                <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-400">
                  {t('expenseSuggestions.title')}
                </h2>
              </div>
              {suggestionsLoading ? (
                <Spinner className="size-4 text-mint-300" />
              ) : null}
            </div>

            {suggestionsLoading ? (
              <div className="space-y-3">
                <p className="text-sm text-slate-400">
                  {t('expenseSuggestions.loading')}
                </p>
                <div className="space-y-2" aria-hidden="true">
                  <div className="h-10 animate-pulse rounded-xl bg-white/5" />
                  <div className="h-10 w-2/3 animate-pulse rounded-xl bg-white/5" />
                </div>
              </div>
            ) : hasSuggestions && suggestions ? (
              <>
                {suggestedCategory ? (
                  <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-white/10 bg-white/[0.03] p-3">
                    <div className="flex min-w-0 items-center gap-2">
                      <CategoryIcon category={suggestedCategory} className="size-9" />
                      <div className="min-w-0">
                        <p className="text-sm text-slate-300">
                          {t('expenseSuggestions.category', {
                            category: categoryLabel(suggestedCategory, t),
                          })}
                        </p>
                        {suggestions.source === 'ai' ? (
                          <Badge tone="mint" className="mt-1 gap-1">
                            <SparklesIcon className="size-3" />
                            {t('categories.ai')}
                          </Badge>
                        ) : null}
                      </div>
                    </div>
                    <Button
                      variant="secondary"
                      className="px-3 py-1.5 text-xs"
                      onClick={() => setCategory(suggestedCategory)}
                    >
                      {t('expenseSuggestions.use')}
                    </Button>
                  </div>
                ) : null}

                {suggestions.duplicates.length > 0 ? (
                  <div className="rounded-xl border border-amber-400/20 bg-amber-400/[0.06] p-3">
                    <p className="text-sm font-medium text-amber-100">
                      {t('expenseSuggestions.duplicates')}
                    </p>
                    <ul className="mt-1 space-y-1 text-xs text-amber-100/80">
                      {suggestions.duplicates.map((duplicate) => (
                        <li key={duplicate.id}>
                          {t('expenseSuggestions.duplicate', {
                            description: duplicate.description,
                            amount: formatMoney(
                              duplicate.amount_minor,
                              duplicate.currency,
                              locale,
                            ),
                            date: formatDate(duplicate.expense_date, locale),
                          })}
                        </li>
                      ))}
                    </ul>
                  </div>
                ) : null}

                {suggestions.presets.length > 0 ? (
                  <div className="space-y-2">
                    <p className="text-sm text-slate-300">
                      {t('expenseSuggestions.presets')}
                    </p>
                    <div className="flex flex-wrap gap-2">
                      {suggestions.presets.map((preset) => (
                        <Button
                          key={preset.id}
                          variant="secondary"
                          className="px-3 py-1.5 text-xs"
                          onClick={() => applyPreset(preset)}
                        >
                          {preset.name}
                        </Button>
                      ))}
                    </div>
                  </div>
                ) : null}
              </>
            ) : (
              <p className="text-sm text-slate-400">
                {t(
                  suggestionsUnavailable
                    ? 'expenseSuggestions.unavailable'
                    : 'expenseSuggestions.empty',
                )}
              </p>
            )}
          </Card>
        ) : null}

        <Card className="space-y-4">
          <div>
            <h2 className="text-lg font-semibold text-white">
              {t('expenses.form.splitTitle')}
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              {t('expenses.form.splitHint')}
            </p>
          </div>

          <Field label={t('expenses.form.methodLabel')}>
            <Select
              value={method}
              onChange={(event) => setMethod(event.target.value as SplitMethod)}
            >
              {METHODS.map((option) => (
                <option key={option.id} value={option.id}>
                  {t(option.labelKey)}
                </option>
              ))}
            </Select>
          </Field>

          {method !== 'itemized' ? (
            <div className="space-y-1.5">
              <span className="block text-xs font-semibold uppercase tracking-wide text-slate-400">
                {t('expenses.form.participants')}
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
              {t(
                participantIds.length === 1
                  ? 'expenses.form.equal.one'
                  : 'expenses.form.equal.other',
                { count: participantIds.length },
              )}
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
              <p className="text-xs text-slate-500">
                {t('expenses.form.percentHint')}
              </p>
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
                {t('expenses.form.weightHint')}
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
                      {t('expenses.form.itemLabel', { number: index + 1 })}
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
                        aria-label={t('expenses.form.removeItem')}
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
                    placeholder={t('expenses.form.itemDescriptionPlaceholder')}
                    maxLength={200}
                  />
                  <Input
                    inputMode="decimal"
                    value={item.amount}
                    onChange={(event) =>
                      updateItem(item.id, { amount: event.target.value })
                    }
                    placeholder={t('expenses.form.itemAmountPlaceholder', {
                      currency: group.currency,
                    })}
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
                {t('expenses.form.addItem')}
              </Button>
              <p className="text-xs text-slate-500">
                {t('expenses.form.itemizedHint')}
              </p>
            </div>
          ) : null}

          <Field
            label={t('expenses.form.notesLabel')}
            hint={t('common.optional')}
          >
            <Input
              value={notes}
              onChange={(event) => setNotes(event.target.value)}
              placeholder={t('expenses.form.notesPlaceholder')}
              maxLength={2000}
            />
          </Field>

          <div className="space-y-2 border-t border-white/10 pt-3">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
              {t('presets.saveTitle')}
            </p>
            <p className="text-xs text-slate-500">{t('presets.saveHint')}</p>
            <div className="flex flex-wrap gap-2">
              <Input
                value={presetName}
                onChange={(event) => setPresetName(event.target.value)}
                placeholder={t('presets.namePlaceholder')}
                maxLength={100}
                className="min-w-[10rem] flex-1"
              />
              <Button
                variant="secondary"
                onClick={() => {
                  void saveSplitPreset()
                }}
                disabled={!presetName.trim() || !splitConfig || presetSaving}
              >
                {presetSaving ? <Spinner /> : null}
                {t('presets.save')}
              </Button>
            </div>
            {presetError ? <Alert>{presetError}</Alert> : null}
            {presetNotice ? <Alert tone="success">{presetNotice}</Alert> : null}
          </div>
        </Card>

        <Card className="space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-lg font-semibold text-white">
              {t('expenses.form.preview')}
            </h2>
            {previewing ? <Spinner className="text-mint-300" /> : null}
          </div>

          {previewError ? <Alert>{previewError}</Alert> : null}

          {preview ? (
            <div className="space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
                <span>
                  {t('expenses.form.sharesTotal', {
                    amount: formatMoney(
                      preview.validation.total_shares_minor,
                      preview.expense.currency,
                      locale,
                    ),
                  })}
                </span>
                <span>
                  {t('expenses.form.remaining', {
                    amount: formatMoney(
                      preview.validation.remaining_minor,
                      preview.expense.currency,
                      locale,
                    ),
                  })}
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
                      {formatMoney(
                        allocation.amount_minor,
                        preview.expense.currency,
                        locale,
                      )}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <p className="text-sm text-slate-500">
              {t('expenses.form.previewEmpty')}
            </p>
          )}
        </Card>

        {error ? <Alert>{error}</Alert> : null}

        <div className="flex flex-wrap justify-end gap-2">
          <Button variant="ghost" onClick={() => navigate(`/groups/${group.id}?tab=expenses`)}>
            {t('common.cancel')}
          </Button>
          <Button type="submit" disabled={saving || !payload}>
            {saving ? <Spinner /> : null}
            {editing ? t('expenses.form.saveChanges') : t('expenses.form.create')}
          </Button>
        </div>
      </form>
    </div>
  )
}
