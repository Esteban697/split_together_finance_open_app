import { useEffect, useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import { useAuth } from '../auth/context'
import { useI18n } from '../i18n'
import { api, errorMessage } from '../lib/api'
import { cn } from '../lib/cn'
import { CURRENCIES, formatMoney } from '../lib/format'
import type { Group } from '../lib/types'
import { myNet, type GroupWithBalance } from '../lib/useGroups'
import {
  Alert,
  Badge,
  Button,
  Dialog,
  Field,
  Input,
  Select,
  Spinner,
} from './ui'
import { GroupEmoji } from './GroupEmoji'
import { PlusIcon, UsersIcon } from './icons'

export function GroupCard({
  entry,
  userId,
}: {
  entry: GroupWithBalance
  userId: string | null
}) {
  const { locale, t } = useI18n()
  const net = myNet(entry.balance, userId)
  const group = entry.group

  return (
    <Link
      to={`/groups/${group.id}`}
      className="block rounded-2xl border border-white/10 bg-white/5 p-4 transition hover:border-mint-400/40 hover:bg-white/[0.07]"
    >
      <div className="flex items-start gap-3">
        <GroupEmoji icon={group.icon} name={group.name} size={40} />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="truncate font-medium text-white">{group.name}</h3>
            {group.archived_at ? <Badge>{t('common.archived')}</Badge> : null}
            {group.my_role === 'admin' ? (
              <Badge tone="mint">{t('common.admin')}</Badge>
            ) : null}
          </div>
          <p className="mt-1 flex items-center gap-1.5 text-xs text-slate-500">
            <UsersIcon className="size-3.5" />
            {t(
              group.member_count === 1
                ? 'groups.memberCount.one'
                : 'groups.memberCount.other',
              { count: group.member_count },
            )}{' '}
            · {group.currency}
          </p>
          {group.description ? (
            <p className="mt-2 line-clamp-2 text-sm text-slate-400">
              {group.description}
            </p>
          ) : null}
        </div>
      </div>

      <div className="mt-3 border-t border-white/5 pt-3">
        {net === null ? (
          <p className="text-xs text-slate-500">{t('groups.balanceUnavailable')}</p>
        ) : (
          <p
            className={cn(
              'text-sm font-medium',
              net > 0 ? 'text-mint-300' : net < 0 ? 'text-rose-300' : 'text-slate-400',
            )}
          >
            {net === 0
              ? t('groups.netSettled')
              : net > 0
                ? t('groups.netOwed', {
                    amount: formatMoney(net, group.currency, locale),
                  })
                : t('groups.netOwe', {
                    amount: formatMoney(-net, group.currency, locale),
                  })}
          </p>
        )}
      </div>
    </Link>
  )
}

export function CreateGroupDialog({
  open,
  onClose,
  onCreated,
}: {
  open: boolean
  onClose: () => void
  onCreated: (group: Group) => void
}) {
  const { token, me } = useAuth()
  const { t } = useI18n()
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [currency, setCurrency] = useState(me?.default_currency ?? 'EUR')
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (open) {
      setName('')
      setDescription('')
      setCurrency(me?.default_currency ?? 'EUR')
      setError(null)
    }
  }, [open, me?.default_currency])

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    if (!token) {
      return
    }
    setSaving(true)
    setError(null)
    try {
      const group = await api.createGroup(token, {
        name: name.trim(),
        description: description.trim() || null,
        currency,
      })
      onCreated(group)
      onClose()
    } catch (submitError) {
      setError(errorMessage(submitError, t))
    } finally {
      setSaving(false)
    }
  }

  return (
    <Dialog open={open} onClose={onClose} title={t('groups.newDialogTitle')}>
      <form className="space-y-4" onSubmit={handleSubmit}>
        <Field label={t('groups.nameLabel')}>
          <Input
            value={name}
            onChange={(event) => setName(event.target.value)}
            placeholder={t('groups.namePlaceholder')}
            required
            maxLength={100}
            autoFocus
          />
        </Field>
        <Field label={t('groups.descriptionLabel')} hint={t('common.optional')}>
          <Input
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            placeholder={t('groups.descriptionPlaceholder')}
            maxLength={500}
          />
        </Field>
        <Field label={t('groups.currencyLabel')} hint={t('groups.currencyHint')}>
          <Select value={currency} onChange={(event) => setCurrency(event.target.value)}>
            {CURRENCIES.map((code) => (
              <option key={code} value={code}>
                {code}
              </option>
            ))}
          </Select>
        </Field>

        {error ? <Alert>{error}</Alert> : null}

        <div className="flex justify-end gap-2">
          <Button variant="ghost" onClick={onClose}>
            {t('common.cancel')}
          </Button>
          <Button type="submit" disabled={saving}>
            {saving ? <Spinner /> : <PlusIcon className="size-4" />}
            {t('groups.create')}
          </Button>
        </div>
      </form>
    </Dialog>
  )
}

export function AddExpenseDialog({
  open,
  onClose,
  entries,
}: {
  open: boolean
  onClose: () => void
  entries: GroupWithBalance[]
}) {
  const { t } = useI18n()
  const navigate = useNavigate()
  const active = entries.filter((entry) => entry.group.archived_at === null)

  return (
    <Dialog open={open} onClose={onClose} title={t('groups.addExpenseTitle')}>
      {active.length === 0 ? (
        <p className="text-sm text-slate-400">{t('groups.createFirst')}</p>
      ) : (
        <div className="space-y-2">
          <p className="text-sm text-slate-400">{t('groups.chooseGroup')}</p>
          {active.map((entry) => (
            <button
              key={entry.group.id}
              type="button"
              className="flex w-full items-center justify-between rounded-xl border border-white/10 bg-white/5 px-3 py-3 text-left transition hover:border-mint-400/40 hover:bg-white/10"
              onClick={() => {
                onClose()
                navigate(`/groups/${entry.group.id}/expenses/new`)
              }}
            >
              <span className="flex min-w-0 items-center gap-2">
                <GroupEmoji
                  icon={entry.group.icon}
                  name={entry.group.name}
                  size={32}
                />
                <span className="truncate text-sm font-medium text-white">
                  {entry.group.name}
                </span>
              </span>
              <span className="text-xs text-slate-400">{entry.group.currency}</span>
            </button>
          ))}
        </div>
      )}
    </Dialog>
  )
}

export function GroupsGrid({
  entries,
  userId,
}: {
  entries: GroupWithBalance[]
  userId: string | null
}) {
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      {entries.map((entry) => (
        <GroupCard key={entry.group.id} entry={entry} userId={userId} />
      ))}
    </div>
  )
}
