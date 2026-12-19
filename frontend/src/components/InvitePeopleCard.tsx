import { useEffect, useState } from 'react'

import { useAuth } from '../auth/context'
import { useI18n } from '../i18n'
import { api, errorMessage } from '../lib/api'
import type { Group, GroupInvitation, InviteCandidate } from '../lib/types'
import { Alert, Button, Card, Field, Input, Spinner } from './ui'
import { LetterAvatar } from './LetterAvatar'

export function InvitePeopleCard({ group }: { group: Group }) {
  const { token } = useAuth()
  const { t } = useI18n()

  const [query, setQuery] = useState('')
  const [results, setResults] = useState<InviteCandidate[]>([])
  const [searching, setSearching] = useState(false)
  const [pending, setPending] = useState<GroupInvitation[]>([])
  const [pendingLoading, setPendingLoading] = useState(true)
  const [busyUserId, setBusyUserId] = useState<string | null>(null)
  const [revokingId, setRevokingId] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  useEffect(() => {
    if (!token) {
      setPending([])
      setPendingLoading(false)
      return
    }
    let active = true
    setPendingLoading(true)
    api.listPendingInvitees(token, group.id).then(
      (items) => {
        if (active) {
          setPending(items)
          setPendingLoading(false)
        }
      },
      (loadError: unknown) => {
        if (active) {
          setError(errorMessage(loadError, t))
          setPendingLoading(false)
        }
      },
    )
    return () => {
      active = false
    }
  }, [token, group.id, t])

  useEffect(() => {
    const trimmed = query.trim()
    if (!token || trimmed.length < 2) {
      setResults([])
      setSearching(false)
      return
    }
    let active = true
    setSearching(true)
    setError(null)
    const timer = window.setTimeout(() => {
      api.searchInviteCandidates(token, group.id, trimmed).then(
        (candidates) => {
          if (active) {
            setResults(candidates)
            setSearching(false)
          }
        },
        (searchError: unknown) => {
          if (active) {
            setResults([])
            setSearching(false)
            setError(errorMessage(searchError, t))
          }
        },
      )
    }, 300)
    return () => {
      active = false
      window.clearTimeout(timer)
    }
  }, [token, group.id, query, t])

  async function invite(candidate: InviteCandidate) {
    if (!token) {
      return
    }
    setBusyUserId(candidate.user_id)
    setError(null)
    setNotice(null)
    try {
      const created = await api.createInvitee(
        token,
        group.id,
        candidate.user_id,
      )
      setResults((current) =>
        current.filter((item) => item.user_id !== candidate.user_id),
      )
      setPending((current) => [created, ...current])
      setNotice(t('invitees.sent', { name: candidate.display_name }))
    } catch (inviteError) {
      setError(errorMessage(inviteError, t))
    } finally {
      setBusyUserId(null)
    }
  }

  async function revoke(invitation: GroupInvitation) {
    if (!token) {
      return
    }
    setRevokingId(invitation.id)
    setError(null)
    setNotice(null)
    try {
      await api.revokeInvitee(token, group.id, invitation.id)
      setPending((current) =>
        current.filter((item) => item.id !== invitation.id),
      )
      setNotice(t('invitees.revoked'))
    } catch (revokeError) {
      setError(errorMessage(revokeError, t))
    } finally {
      setRevokingId(null)
    }
  }

  const trimmedQuery = query.trim()

  return (
    <Card className="space-y-4">
      <div>
        <h2 className="text-lg font-semibold text-white">{t('invitees.title')}</h2>
        <p className="mt-1 text-xs text-slate-500">{t('invitees.hint')}</p>
      </div>

      <Field label={t('invitees.searchLabel')}>
        <Input
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder={t('invitees.searchPlaceholder')}
          autoComplete="off"
        />
      </Field>

      {trimmedQuery.length > 0 && trimmedQuery.length < 2 ? (
        <p className="text-xs text-slate-500">{t('invitees.minChars')}</p>
      ) : null}

      <div className="min-h-[3rem] space-y-2" aria-live="polite">
        {searching ? (
          <p className="flex items-center gap-2 text-sm text-slate-400">
            <Spinner className="size-4 text-mint-300" />
            {t('invitees.searching')}
          </p>
        ) : trimmedQuery.length >= 2 && results.length === 0 ? (
          <p className="text-sm text-slate-400">{t('invitees.noResults')}</p>
        ) : (
          results.map((candidate) => (
            <div
              key={candidate.user_id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-white/10 bg-white/[0.03] p-3"
            >
              <div className="flex min-w-0 items-center gap-2">
                <LetterAvatar
                  name={candidate.display_name}
                  color={candidate.avatar_color}
                  size={34}
                />
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium text-white">
                    {candidate.display_name}
                  </p>
                  {candidate.email_hint ? (
                    <p className="truncate text-xs text-slate-500">
                      {candidate.email_hint}
                    </p>
                  ) : null}
                </div>
              </div>
              <Button
                variant="secondary"
                className="px-3 py-1.5 text-xs"
                onClick={() => invite(candidate)}
                disabled={busyUserId === candidate.user_id}
              >
                {busyUserId === candidate.user_id ? <Spinner /> : null}
                {t('invitees.invite')}
              </Button>
            </div>
          ))
        )}
      </div>

      {error ? <Alert>{error}</Alert> : null}
      {notice ? <Alert tone="success">{notice}</Alert> : null}

      <div className="space-y-2 border-t border-white/10 pt-4">
        <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-400">
          {t('invitees.pending')}
        </h3>
        {pendingLoading ? (
          <p className="flex items-center gap-2 text-sm text-slate-400">
            <Spinner className="size-4 text-mint-300" />
            {t('invitees.loading')}
          </p>
        ) : pending.length === 0 ? (
          <p className="text-sm text-slate-400">{t('invitees.pendingEmpty')}</p>
        ) : (
          pending.map((invitation) => (
            <div
              key={invitation.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-white/10 bg-white/[0.03] p-3"
            >
              <div className="flex min-w-0 items-center gap-2">
                <LetterAvatar
                  name={invitation.invited_display_name}
                  color={invitation.avatar_color}
                  size={34}
                />
                <div className="min-w-0">
                  <p className="truncate text-sm text-white">
                    {invitation.invited_display_name}
                  </p>
                  {invitation.email_hint ? (
                    <p className="truncate text-xs text-slate-500">
                      {invitation.email_hint}
                    </p>
                  ) : null}
                </div>
              </div>
              <Button
                variant="danger"
                className="px-3 py-1.5 text-xs"
                onClick={() => revoke(invitation)}
                disabled={revokingId === invitation.id}
              >
                {revokingId === invitation.id ? <Spinner /> : null}
                {t('invitees.revoke')}
              </Button>
            </div>
          ))
        )}
      </div>
    </Card>
  )
}
