import { useState } from 'react'

import { useAuth } from '../../auth/context'
import { api, errorMessage } from '../../lib/api'
import { formatDate } from '../../lib/format'
import type { Group, Member } from '../../lib/types'
import { Alert, Badge, Button, Spinner } from '../../components/ui'
import { TrashIcon } from '../../components/icons'

export function MembersTab({
  group,
  members,
  onChanged,
}: {
  group: Group
  members: Member[]
  onChanged: () => void
}) {
  const { token, me } = useAuth()
  const [error, setError] = useState<string | null>(null)
  const [removingId, setRemovingId] = useState<string | null>(null)

  async function removeMember(member: Member) {
    if (!token) {
      return
    }
    const confirmed = window.confirm(
      `Remove ${member.display_name} from ${group.name}? Their history and balances are kept.`,
    )
    if (!confirmed) {
      return
    }
    setRemovingId(member.user_id)
    setError(null)
    try {
      await api.removeMember(token, group.id, member.user_id)
      onChanged()
    } catch (removeError) {
      setError(errorMessage(removeError))
    } finally {
      setRemovingId(null)
    }
  }

  return (
    <div className="space-y-3">
      {error ? <Alert>{error}</Alert> : null}

      <div className="space-y-2">
        {members.map((member) => (
          <div
            key={member.user_id}
            className="flex items-center gap-3 rounded-xl border border-white/10 bg-white/5 p-3"
          >
            <span className="flex size-9 items-center justify-center rounded-full bg-white/5 text-xs font-semibold text-slate-300">
              {member.display_name.slice(0, 1).toUpperCase()}
            </span>

            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2">
                <p className="truncate text-sm font-medium text-white">
                  {member.display_name}
                  {member.user_id === me?.id ? (
                    <span className="text-slate-500"> (you)</span>
                  ) : null}
                </p>
                {member.role === 'admin' ? <Badge tone="mint">Admin</Badge> : null}
                {member.status === 'invited' ? <Badge tone="amber">Invited</Badge> : null}
              </div>
              <p className="text-xs text-slate-500">
                Joined {formatDate(member.joined_at.slice(0, 10))}
              </p>
            </div>

            {group.my_role === 'admin' &&
            member.status === 'active' &&
            member.user_id !== me?.id ? (
              <Button
                variant="ghost"
                className="px-2"
                onClick={() => removeMember(member)}
                disabled={removingId === member.user_id}
                aria-label={`Remove ${member.display_name}`}
              >
                {removingId === member.user_id ? (
                  <Spinner />
                ) : (
                  <TrashIcon className="size-4" />
                )}
              </Button>
            ) : null}
          </div>
        ))}
      </div>

      <p className="text-xs text-slate-500">
        Removed members keep their historical expenses and balances. Use Settings to create an
        invite link for someone new.
      </p>
    </div>
  )
}
