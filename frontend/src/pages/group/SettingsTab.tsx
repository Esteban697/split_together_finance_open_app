import { useEffect, useState, type FormEvent } from 'react'

import { useAuth } from '../../auth/context'
import { api, errorMessage } from '../../lib/api'
import { CURRENCIES } from '../../lib/format'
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

export function SettingsTab({
  group,
  onChanged,
}: {
  group: Group
  onChanged: () => void
}) {
  const { token } = useAuth()
  const isAdmin = group.my_role === 'admin'

  const [name, setName] = useState(group.name)
  const [description, setDescription] = useState(group.description ?? '')
  const [currency, setCurrency] = useState(group.currency)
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
  }, [group])

  async function saveSettings(event: FormEvent) {
    event.preventDefault()
    if (!token) {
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
      })
      setNotice('Group updated.')
      onChanged()
    } catch (saveError) {
      setError(errorMessage(saveError))
    } finally {
      setSaving(false)
    }
  }

  async function archiveGroup() {
    if (!token) {
      return
    }
    const confirmed = window.confirm(
      `Archive ${group.name}? Archived groups become read-only.`,
    )
    if (!confirmed) {
      return
    }
    setError(null)
    setNotice(null)
    try {
      await api.archiveGroup(token, group.id)
      setNotice('Group archived.')
      onChanged()
    } catch (archiveError) {
      setError(errorMessage(archiveError))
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
      setInviteError(errorMessage(inviteCreationError))
    } finally {
      setCreatingInvite(false)
    }
  }

  const inviteLink = invitation
    ? `${window.location.origin}/invite/${invitation.token}`
    : null

  async function copyInviteLink() {
    if (!inviteLink) {
      return
    }
    try {
      await navigator.clipboard.writeText(inviteLink)
      setCopied(true)
    } catch {
      setInviteError('Copy failed; select the link and copy it manually.')
    }
  }

  if (!isAdmin) {
    return (
      <Card className="space-y-2">
        <h2 className="text-lg font-semibold text-white">Group settings</h2>
        <p className="text-sm text-slate-400">
          Only group admins can change settings, archive the group or create invites.
        </p>
        <dl className="grid gap-1 text-sm text-slate-300">
          <div className="flex justify-between gap-4">
            <dt className="text-slate-500">Currency</dt>
            <dd>{group.currency}</dd>
          </div>
          <div className="flex justify-between gap-4">
            <dt className="text-slate-500">Members</dt>
            <dd>{group.member_count}</dd>
          </div>
          <div className="flex justify-between gap-4">
            <dt className="text-slate-500">Created</dt>
            <dd>{new Date(group.created_at).toLocaleDateString()}</dd>
          </div>
        </dl>
      </Card>
    )
  }

  return (
    <div className="space-y-4">
      <Card>
        <form className="space-y-4" onSubmit={saveSettings}>
          <h2 className="text-lg font-semibold text-white">Group settings</h2>

          <Field label="Group name">
            <Input
              value={name}
              onChange={(event) => setName(event.target.value)}
              required
              maxLength={100}
            />
          </Field>

          <Field label="Description" hint="Optional">
            <Textarea
              rows={3}
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              maxLength={500}
            />
          </Field>

          <Field
            label="Currency"
            hint="The currency locks once expenses exist; the API refuses changes after that."
          >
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

          {error ? <Alert>{error}</Alert> : null}
          {notice ? <Alert tone="success">{notice}</Alert> : null}

          <Button type="submit" disabled={saving || group.archived_at !== null}>
            {saving ? <Spinner /> : null}
            Save changes
          </Button>
          {group.archived_at ? (
            <p className="text-xs text-slate-500">
              This group is archived and read-only.
            </p>
          ) : null}
        </form>
      </Card>

      {!group.archived_at ? (
        <Card className="space-y-3">
          <div>
            <h2 className="text-lg font-semibold text-white">Invite people</h2>
            <p className="mt-1 text-xs text-slate-500">
              Invite links are single-use and expire after 7 days. The person must sign in
              before accepting.
            </p>
          </div>

          <Button variant="secondary" onClick={createInvitation} disabled={creatingInvite}>
            {creatingInvite ? <Spinner /> : null}
            Create invite link
          </Button>

          {inviteError ? <Alert>{inviteError}</Alert> : null}

          {inviteLink ? (
            <div className="space-y-2 rounded-xl border border-white/10 bg-night-900/70 p-3">
              <code className="block break-all text-xs text-mint-300">{inviteLink}</code>
              <Button variant="secondary" onClick={copyInviteLink}>
                <CopyIcon className="size-4" />
                {copied ? 'Copied' : 'Copy link'}
              </Button>
            </div>
          ) : null}
        </Card>
      ) : null}

      {!group.archived_at ? (
        <Card className="space-y-3 border-rose-400/20">
          <div>
            <h2 className="text-lg font-semibold text-white">Archive group</h2>
            <p className="mt-1 text-xs text-slate-500">
              Archiving keeps all expenses, balances and history, but makes the group
              read-only.
            </p>
          </div>
          <Button variant="danger" onClick={archiveGroup}>
            Archive group
          </Button>
        </Card>
      ) : null}
    </div>
  )
}
