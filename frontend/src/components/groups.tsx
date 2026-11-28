import { useEffect, useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import { useAuth } from '../auth/context'
import { api, errorMessage } from '../lib/api'
import { cn } from '../lib/cn'
import { CURRENCIES, initials, netPhrase } from '../lib/format'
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
import { PlusIcon, UsersIcon } from './icons'

export function GroupCard({
  entry,
  userId,
}: {
  entry: GroupWithBalance
  userId: string | null
}) {
  const net = myNet(entry.balance, userId)
  const group = entry.group

  return (
    <Link
      to={`/groups/${group.id}`}
      className="block rounded-2xl border border-white/10 bg-white/5 p-4 transition hover:border-mint-400/40 hover:bg-white/[0.07]"
    >
      <div className="flex items-start gap-3">
        <span className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-mint-400/10 text-sm font-semibold text-mint-300">
          {initials(group.name)}
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="truncate font-medium text-white">{group.name}</h3>
            {group.archived_at ? <Badge>Archived</Badge> : null}
            {group.my_role === 'admin' ? <Badge tone="mint">Admin</Badge> : null}
          </div>
          <p className="mt-1 flex items-center gap-1.5 text-xs text-slate-500">
            <UsersIcon className="size-3.5" />
            {group.member_count} member{group.member_count === 1 ? '' : 's'} ·{' '}
            {group.currency}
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
          <p className="text-xs text-slate-500">Balance unavailable</p>
        ) : (
          <p
            className={cn(
              'text-sm font-medium',
              net > 0 ? 'text-mint-300' : net < 0 ? 'text-rose-300' : 'text-slate-400',
            )}
          >
            {netPhrase(net, group.currency)}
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
      setError(errorMessage(submitError))
    } finally {
      setSaving(false)
    }
  }

  return (
    <Dialog open={open} onClose={onClose} title="New group">
      <form className="space-y-4" onSubmit={handleSubmit}>
        <Field label="Group name">
          <Input
            value={name}
            onChange={(event) => setName(event.target.value)}
            placeholder="Portugal Trip"
            required
            maxLength={100}
            autoFocus
          />
        </Field>
        <Field label="Description" hint="Optional">
          <Input
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            placeholder="Weekend trip with friends"
            maxLength={500}
          />
        </Field>
        <Field label="Currency" hint="Locked once expenses exist.">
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
            Cancel
          </Button>
          <Button type="submit" disabled={saving}>
            {saving ? <Spinner /> : <PlusIcon className="size-4" />}
            Create group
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
  const navigate = useNavigate()
  const active = entries.filter((entry) => entry.group.archived_at === null)

  return (
    <Dialog open={open} onClose={onClose} title="Add expense">
      {active.length === 0 ? (
        <p className="text-sm text-slate-400">
          Create a group first, then add expenses inside it.
        </p>
      ) : (
        <div className="space-y-2">
          <p className="text-sm text-slate-400">Choose a group:</p>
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
              <span className="text-sm font-medium text-white">{entry.group.name}</span>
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
