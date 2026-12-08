import { useEffect, useState, type FormEvent } from 'react'

import { useAuth } from '../../auth/context'
import { useI18n } from '../../i18n'
import { api, errorMessage } from '../../lib/api'
import {
  CURRENCIES,
  formatMoney,
  minorToInput,
  parseMoneyToMinor,
} from '../../lib/format'
import type { Group, InvitationCreated } from '../../lib/types'
import {
  Alert,
  Button,
  Card,
  Field,
  Input,
  Select,
  Spinner,
  Textarea,
} from '../../components/ui'
import { CopyIcon } from '../../components/icons'
import { SplitPresetsCard } from '../../components/SplitPresetsCard'

export function SettingsTab({
  group,
  onChanged,
}: {
  group: Group
  onChanged: () => void
}) {
  const { token } = useAuth()
  const { locale, t } = useI18n()
  const isAdmin = group.my_role === 'admin'

  const [name, setName] = useState(group.name)
  const [description, setDescription] = useState(group.description ?? '')
  const [currency, setCurrency] = useState(group.currency)
  const [budget, setBudget] = useState(
    group.budget_minor !== null
      ? minorToInput(group.budget_minor, group.currency)
      : '',
  )
  const [startDate, setStartDate] = useState(group.start_date ?? '')
  const [endDate, setEndDate] = useState(group.end_date ?? '')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  const [invitation, setInvitation] = useState<InvitationCreated | null>(null)
  const [inviteError, setInviteError] = useState<string | null>(null)
  const [creatingInvite, setCreatingInvite] = useState(false)
  const [copied, setCopied] = useState(false)

  useEffect(() => {
    setName(group.name)
    setDescription(group.description ?? '')
    setCurrency(group.currency)
    setBudget(
      group.budget_minor !== null
        ? minorToInput(group.budget_minor, group.currency)
        : '',
    )
    setStartDate(group.start_date ?? '')
    setEndDate(group.end_date ?? '')
  }, [group])

  async function saveSettings(event: FormEvent) {
    event.preventDefault()
    if (!token) {
      return
    }
    const budgetMinor = budget.trim()
      ? parseMoneyToMinor(budget, currency)
      : null
    if (budget.trim() && (budgetMinor === null || budgetMinor <= 0)) {
      setError(t('settings.invalidBudget'))
      return
    }
    if (startDate && endDate && startDate > endDate) {
      setError(t('settings.invalidDates'))
      return
    }

    setSaving(true)
    setError(null)
    setNotice(null)
    try {
      await api.updateGroup(token, group.id, {
        name: name.trim(),
        description: description.trim() || null,
        currency,
        budget_minor: budgetMinor,
        start_date: startDate || null,
        end_date: endDate || null,
      })
      setNotice(t('settings.updated'))
      onChanged()
    } catch (saveError) {
      setError(errorMessage(saveError, t))
    } finally {
      setSaving(false)
    }
  }

  async function archiveGroup() {
    if (!token) {
      return
    }
    const confirmed = window.confirm(
      t('settings.archiveConfirm', { group: group.name }),
    )
    if (!confirmed) {
      return
    }
    setError(null)
    setNotice(null)
    try {
      await api.archiveGroup(token, group.id)
      setNotice(t('settings.archivedNotice'))
      onChanged()
    } catch (archiveError) {
      setError(errorMessage(archiveError, t))
    }
  }

  async function createInvitation() {
    if (!token) {
      return
    }
    setCreatingInvite(true)
    setInviteError(null)
    setCopied(false)
    try {
      setInvitation(await api.createInvitation(token, group.id))
    } catch (inviteCreationError) {
      setInviteError(errorMessage(inviteCreationError, t))
    } finally {
      setCreatingInvite(false)
    }
  }

  const inviteLink = invitation
    ? `${window.location.origin}/invite#${invitation.token}`
    : null

  async function copyInviteLink() {
    if (!inviteLink) {
      return
    }
    try {
      await navigator.clipboard.writeText(inviteLink)
      setCopied(true)
    } catch {
      setInviteError(t('settings.copyFailed'))
    }
  }

  if (!isAdmin) {
    return (
      <div className="space-y-4">
        <Card className="space-y-2">
          <h2 className="text-lg font-semibold text-white">{t('settings.title')}</h2>
          <p className="text-sm text-slate-400">{t('settings.adminOnly')}</p>
          <dl className="grid gap-1 text-sm text-slate-300">
            <div className="flex justify-between gap-4">
              <dt className="text-slate-500">{t('settings.currency')}</dt>
              <dd>{group.currency}</dd>
            </div>
            <div className="flex justify-between gap-4">
              <dt className="text-slate-500">{t('settings.members')}</dt>
              <dd>{group.member_count}</dd>
            </div>
            <div className="flex justify-between gap-4">
              <dt className="text-slate-500">{t('settings.created')}</dt>
              <dd>{new Date(group.created_at).toLocaleDateString(locale)}</dd>
            </div>
            {group.budget_minor !== null ? (
              <div className="flex justify-between gap-4">
                <dt className="text-slate-500">{t('settings.budgetLabel')}</dt>
                <dd>{formatMoney(group.budget_minor, group.currency, locale)}</dd>
              </div>
            ) : null}
          </dl>
        </Card>
        <SplitPresetsCard group={group} />
      </div>
    )
  }

  return (
    <div className="space-y-4">
      <Card>
        <form className="space-y-4" onSubmit={saveSettings}>
          <h2 className="text-lg font-semibold text-white">{t('settings.title')}</h2>

          <Field label={t('settings.groupName')}>
            <Input
              value={name}
              onChange={(event) => setName(event.target.value)}
              required
              maxLength={100}
            />
          </Field>

          <Field label={t('settings.description')} hint={t('common.optional')}>
            <Textarea
              rows={3}
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              maxLength={500}
            />
          </Field>

          <Field label={t('settings.currency')} hint={t('settings.currencyHint')}>
            <Select
              value={currency}
              onChange={(event) => setCurrency(event.target.value)}
            >
              {CURRENCIES.map((code) => (
                <option key={code} value={code}>
                  {code}
                </option>
              ))}
            </Select>
          </Field>

          <Field
            label={t('settings.budgetLabel')}
            hint={t('settings.budgetHint', { currency })}
          >
            <Input
              inputMode="decimal"
              value={budget}
              onChange={(event) => setBudget(event.target.value)}
              placeholder={`0.00 ${currency}`}
            />
          </Field>

          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t('settings.startDate')}>
              <Input
                type="date"
                value={startDate}
                onChange={(event) => setStartDate(event.target.value)}
              />
            </Field>
            <Field label={t('settings.endDate')}>
              <Input
                type="date"
                value={endDate}
                onChange={(event) => setEndDate(event.target.value)}
              />
            </Field>
          </div>
          <p className="text-xs text-slate-500">{t('settings.timeframeHint')}</p>

          {error ? <Alert>{error}</Alert> : null}
          {notice ? <Alert tone="success">{notice}</Alert> : null}

          <Button type="submit" disabled={saving || group.archived_at !== null}>
            {saving ? <Spinner /> : null}
            {t('settings.save')}
          </Button>
          {group.archived_at ? (
            <p className="text-xs text-slate-500">{t('settings.archivedReadOnly')}</p>
          ) : null}
        </form>
      </Card>

      <SplitPresetsCard group={group} />

      {!group.archived_at ? (
        <Card className="space-y-3">
          <div>
            <h2 className="text-lg font-semibold text-white">
              {t('settings.inviteTitle')}
            </h2>
            <p className="mt-1 text-xs text-slate-500">{t('settings.inviteHint')}</p>
          </div>

          <Button variant="secondary" onClick={createInvitation} disabled={creatingInvite}>
            {creatingInvite ? <Spinner /> : null}
            {t('settings.createInvite')}
          </Button>

          {inviteError ? <Alert>{inviteError}</Alert> : null}

          {inviteLink ? (
            <div className="space-y-2 rounded-xl border border-white/10 bg-night-900/70 p-3">
              <code className="block break-all text-xs text-mint-300">{inviteLink}</code>
              <Button variant="secondary" onClick={copyInviteLink}>
                <CopyIcon className="size-4" />
                {copied ? t('settings.copied') : t('settings.copyLink')}
              </Button>
            </div>
          ) : null}
        </Card>
      ) : null}

      {!group.archived_at ? (
        <Card className="space-y-3 border-rose-400/20">
          <div>
            <h2 className="text-lg font-semibold text-white">
              {t('settings.archiveTitle')}
            </h2>
            <p className="mt-1 text-xs text-slate-500">{t('settings.archiveHint')}</p>
          </div>
          <Button variant="danger" onClick={archiveGroup}>
            {t('settings.archiveButton')}
          </Button>
        </Card>
      ) : null}
    </div>
  )
}
