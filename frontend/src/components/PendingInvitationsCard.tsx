import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'

import { useAuth } from '../auth/context'
import { useI18n } from '../i18n'
import { api, errorMessage } from '../lib/api'
import type { MyInvitation } from '../lib/types'
import { Alert, Button, Card, Spinner } from './ui'

export function PendingInvitationsCard({
  onAccepted,
}: {
  onAccepted?: () => void
}) {
  const { token } = useAuth()
  const { t } = useI18n()
  const navigate = useNavigate()
  const [invitations, setInvitations] = useState<MyInvitation[]>([])
  const [loading, setLoading] = useState(true)
  const [busyId, setBusyId] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  useEffect(() => {
    if (!token) {
      setInvitations([])
      setLoading(false)
      return
    }
    let active = true
    setLoading(true)
    api.listMyInvitations(token).then(
      (items) => {
        if (active) {
          setInvitations(items)
          setLoading(false)
        }
      },
      (loadError: unknown) => {
        if (active) {
          setError(errorMessage(loadError, t))
          setLoading(false)
        }
      },
    )
    return () => {
      active = false
    }
  }, [token, t])

  async function accept(invitation: MyInvitation) {
    if (!token) {
      return
    }
    setBusyId(invitation.id)
    setError(null)
    setNotice(null)
    try {
      await api.acceptMyInvitation(token, invitation.id)
      setInvitations((current) =>
        current.filter((item) => item.id !== invitation.id),
      )
      onAccepted?.()
      navigate(`/groups/${invitation.group_id}`)
    } catch (acceptError) {
      setError(errorMessage(acceptError, t))
    } finally {
      setBusyId(null)
    }
  }

  async function decline(invitation: MyInvitation) {
    if (!token) {
      return
    }
    setBusyId(invitation.id)
    setError(null)
    setNotice(null)
    try {
      await api.declineMyInvitation(token, invitation.id)
      setInvitations((current) =>
        current.filter((item) => item.id !== invitation.id),
      )
      setNotice(t('myInvitations.declined'))
    } catch (declineError) {
      setError(errorMessage(declineError, t))
    } finally {
      setBusyId(null)
    }
  }

  if (loading || (invitations.length === 0 && !notice && !error)) {
    return null
  }

  return (
    <Card className="space-y-3 border-mint-400/15 bg-mint-400/[0.03]" aria-live="polite">
      <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-400">
        {t('myInvitations.title')}
      </h2>
      {invitations.map((invitation) => (
        <div
          key={invitation.id}
          className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-white/10 bg-white/[0.03] p-3"
        >
          <div className="flex min-w-0 items-center gap-3">
            <span
              className="flex size-9 shrink-0 items-center justify-center rounded-xl bg-white/5 text-lg"
              aria-hidden="true"
            >
              {invitation.group_icon || '👥'}
            </span>
            <div className="min-w-0">
              <p className="truncate text-sm font-medium text-white">
                {invitation.group_name}
              </p>
              <p className="text-xs text-slate-400">
                {t('myInvitations.invitedBy', {
                  name: invitation.invited_by_display_name,
                  group: invitation.group_name,
                })}
              </p>
            </div>
          </div>
          <div className="flex gap-2">
            <Button
              className="px-3 py-1.5 text-xs"
              onClick={() => accept(invitation)}
              disabled={busyId === invitation.id}
            >
              {busyId === invitation.id ? <Spinner /> : null}
              {t('myInvitations.accept')}
            </Button>
            <Button
              variant="secondary"
              className="px-3 py-1.5 text-xs"
              onClick={() => decline(invitation)}
              disabled={busyId === invitation.id}
            >
              {t('myInvitations.decline')}
            </Button>
          </div>
        </div>
      ))}
      {notice ? <Alert tone="success">{notice}</Alert> : null}
      {error ? <Alert>{error}</Alert> : null}
    </Card>
  )
}
