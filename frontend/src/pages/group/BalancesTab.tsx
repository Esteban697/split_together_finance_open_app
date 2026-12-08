import { useState, type FormEvent } from 'react'

import { useAuth } from '../../auth/context'
import { useI18n } from '../../i18n'
import { api, errorMessage } from '../../lib/api'
import { cn } from '../../lib/cn'
import {
  formatDate,
  formatMoney,
  minorToInput,
  parseMoneyToMinor,
} from '../../lib/format'
import type {
  Group,
  MemberBalance,
  SettlementSuggestion,
} from '../../lib/types'
import { useAsync } from '../../lib/useAsync'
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
} from '../../components/ui'

function MemberNetRow({
  member,
  currency,
}: {
  member: MemberBalance
  currency: string
}) {
  const { locale, t } = useI18n()
  const amount = formatMoney(Math.abs(member.net_minor), currency, locale)
  const label =
    member.net_minor === 0
      ? t('balances.memberSettled')
      : member.net_minor > 0
        ? t('balances.memberIsOwed', { amount })
        : t('balances.memberOwes', { amount })

  return (
    <div className="flex items-center gap-3 rounded-xl border border-white/10 bg-white/5 p-3">
      <span className="flex size-9 items-center justify-center rounded-full bg-white/5 text-xs font-semibold text-slate-300">
        {member.display_name.slice(0, 1).toUpperCase()}
      </span>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          <p className="truncate text-sm font-medium text-white">
            {member.display_name}
          </p>
          {member.status === 'removed' ? (
            <Badge>{t('common.removed')}</Badge>
          ) : null}
        </div>
        <p className="text-xs text-slate-500">{label}</p>
      </div>
      <p
        className={cn(
          'text-sm font-semibold',
          member.net_minor > 0
            ? 'text-mint-300'
            : member.net_minor < 0
              ? 'text-rose-300'
              : 'text-slate-400',
        )}
      >
        {amount}
      </p>
    </div>
  )
}

export function BalancesTab({ group }: { group: Group }) {
  const { token } = useAuth()
  const { locale, t } = useI18n()
  const [refreshKey, setRefreshKey] = useState(0)
  const [fromId, setFromId] = useState('')
  const [toId, setToId] = useState('')
  const [amount, setAmount] = useState('')
  const [notes, setNotes] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  const result = useAsync(
    async () => {
      if (!token) {
        throw new Error(t('balances.missingToken'))
      }
      const [balances, suggestions, history] = await Promise.all([
        api.getBalances(token, group.id),
        api.getSettlementSuggestions(token, group.id),
        api.listSettlements(token, group.id, 10),
      ])
      return { balances, suggestions, history }
    },
    [token, group.id, refreshKey, t],
  )

  if (result.loading && !result.data) {
    return <PageSpinner />
  }

  if (result.error) {
    return <Alert>{errorMessage(result.error, t)}</Alert>
  }

  if (!result.data) {
    return null
  }

  const { balances, suggestions, history } = result.data
  const debtors = balances.members.filter((member) => member.net_minor < 0)
  const creditors = balances.members.filter((member) => member.net_minor > 0)
  const canSettle = debtors.length > 0 && creditors.length > 0

  function prefill(suggestion: SettlementSuggestion) {
    setFromId(suggestion.from_user_id)
    setToId(suggestion.to_user_id)
    setAmount(minorToInput(suggestion.amount_minor, group.currency))
    setError(null)
    setNotice(null)
    window.requestAnimationFrame(() => {
      document
        .getElementById('settlement-form')
        ?.scrollIntoView({ behavior: 'smooth', block: 'center' })
    })
  }

  async function submitSettlement(event: FormEvent) {
    event.preventDefault()
    if (!token) {
      return
    }
    const amountMinor = parseMoneyToMinor(amount, group.currency)
    if (amountMinor === null || amountMinor <= 0) {
      setError(t('balances.invalidAmount'))
      return
    }
    if (!fromId || !toId || fromId === toId) {
      setError(t('balances.chooseMembers'))
      return
    }

    setSaving(true)
    setError(null)
    setNotice(null)
    try {
      await api.createSettlement(token, group.id, {
        from_user_id: fromId,
        to_user_id: toId,
        amount_minor: amountMinor,
        notes: notes.trim() || undefined,
      })
      setAmount('')
      setNotes('')
      setFromId('')
      setToId('')
      setNotice(t('balances.settlementRecorded'))
      setRefreshKey((key) => key + 1)
    } catch (submitError) {
      setError(errorMessage(submitError, t))
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="space-y-6">
      <section className="space-y-3">
        <h2 className="text-lg font-semibold text-white">
          {t('balances.memberBalances')}
        </h2>
        <div className="space-y-2">
          {balances.members.map((member) => (
            <MemberNetRow
              key={member.user_id}
              member={member}
              currency={balances.currency}
            />
          ))}
        </div>
      </section>

      <section className="space-y-3">
        <h2 className="text-lg font-semibold text-white">{t('balances.suggested')}</h2>
        {suggestions.suggestions.length === 0 ? (
          <Card>
            <p className="text-sm text-slate-400">{t('balances.everyoneSettled')}</p>
          </Card>
        ) : (
          <>
            <p className="text-xs text-slate-500">
              {t(
                suggestions.strategy === 'optimized'
                  ? suggestions.suggestions.length === 1
                    ? 'balances.plan.optimizedOne'
                    : 'balances.plan.optimizedOther'
                  : suggestions.suggestions.length === 1
                    ? 'balances.plan.greedyOne'
                    : 'balances.plan.greedyOther',
                { count: suggestions.suggestions.length },
              )}
              {suggestions.strategy === 'optimized' &&
              suggestions.greedy_transfer_count > suggestions.suggestions.length
                ? ` ${t(
                    suggestions.greedy_transfer_count - suggestions.suggestions.length === 1
                      ? 'balances.plan.savedOne'
                      : 'balances.plan.savedOther',
                    {
                      count:
                        suggestions.greedy_transfer_count -
                        suggestions.suggestions.length,
                    },
                  )}`
                : ''}
            </p>
            <div className="space-y-2">
            {suggestions.suggestions.map((suggestion) => (
              <Card
                key={`${suggestion.from_user_id}-${suggestion.to_user_id}-${suggestion.amount_minor}`}
                className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between"
              >
                <div>
                  <p className="text-sm text-white">
                    {t('balances.pays', {
                      from: suggestion.from_display_name,
                      to: suggestion.to_display_name,
                    })}
                  </p>
                  <p className="text-xs text-slate-500">
                    {formatMoney(suggestion.amount_minor, suggestions.currency, locale)} ·{' '}
                    {t('balances.advisory')}
                  </p>
                </div>
                {group.archived_at ? null : (
                  <Button variant="secondary" onClick={() => prefill(suggestion)}>
                    {t('balances.record')}
                  </Button>
                )}
              </Card>
            ))}
            </div>
          </>
        )}
      </section>

      {canSettle && !group.archived_at ? (
        <form
          id="settlement-form"
          onSubmit={submitSettlement}
          className="space-y-3 rounded-2xl border border-white/10 bg-white/5 p-4"
        >
          <div>
            <h2 className="text-lg font-semibold text-white">
              {t('balances.recordTitle')}
            </h2>
            <p className="mt-1 text-xs text-slate-500">{t('balances.recordHint')}</p>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <Field label={t('balances.from')}>
              <Select value={fromId} onChange={(event) => setFromId(event.target.value)}>
                <option value="">{t('common.selectMember')}</option>
                {debtors.map((member) => (
                  <option key={member.user_id} value={member.user_id}>
                    {t('balances.owesOption', {
                      name: member.display_name,
                      amount: formatMoney(-member.net_minor, balances.currency, locale),
                    })}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label={t('balances.to')}>
              <Select value={toId} onChange={(event) => setToId(event.target.value)}>
                <option value="">{t('common.selectMember')}</option>
                {creditors.map((member) => (
                  <option key={member.user_id} value={member.user_id}>
                    {t('balances.isOwedOption', {
                      name: member.display_name,
                      amount: formatMoney(member.net_minor, balances.currency, locale),
                    })}
                  </option>
                ))}
              </Select>
            </Field>
          </div>

          <Field label={t('balances.amount')}>
            <Input
              inputMode="decimal"
              value={amount}
              onChange={(event) => setAmount(event.target.value)}
              placeholder={`0.00 ${balances.currency}`}
              required
            />
          </Field>

          <Field label={t('balances.notes')} hint={t('common.optional')}>
            <Input
              value={notes}
              onChange={(event) => setNotes(event.target.value)}
              placeholder={t('balances.notesPlaceholder')}
              maxLength={500}
            />
          </Field>

          {error ? <Alert>{error}</Alert> : null}
          {notice ? <Alert tone="success">{notice}</Alert> : null}

          <Button type="submit" disabled={saving}>
            {saving ? <Spinner /> : null}
            {t('balances.recordSettlement')}
          </Button>
        </form>
      ) : null}

      {history.items.length > 0 ? (
        <section className="space-y-3">
          <h2 className="text-lg font-semibold text-white">{t('balances.recent')}</h2>
          <div className="space-y-2">
            {history.items.map((settlement) => (
              <div
                key={settlement.id}
                className="flex items-center justify-between gap-3 rounded-xl border border-white/10 bg-white/5 p-3"
              >
                <div className="min-w-0">
                  <p className="truncate text-sm text-white">
                    {settlement.from_display_name} → {settlement.to_display_name}
                  </p>
                  <p className="text-xs text-slate-500">
                    {formatDate(settlement.settlement_date, locale)}
                    {settlement.notes ? ` · ${settlement.notes}` : ''}
                  </p>
                </div>
                <p className="shrink-0 text-sm font-medium text-mint-300">
                  {formatMoney(settlement.amount_minor, settlement.currency, locale)}
                </p>
              </div>
            ))}
          </div>
        </section>
      ) : null}
    </div>
  )
}
