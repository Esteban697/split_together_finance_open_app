import { useEffect, useState, type FormEvent } from 'react'

import { useAuth } from '../auth/context'
import { api, errorMessage } from '../lib/api'
import { CURRENCIES } from '../lib/format'
import {
  Alert,
  Button,
  Card,
  Field,
  Input,
  Select,
  Spinner,
} from '../components/ui'
import { LogOutIcon } from '../components/icons'

export function ProfilePage() {
  const {
    me,
    token,
    mode,
    emailVerified,
    refreshMe,
    sendVerificationEmail,
    signOut,
  } = useAuth()
  const [displayName, setDisplayName] = useState(me?.display_name ?? '')
  const [currency, setCurrency] = useState(me?.default_currency ?? 'EUR')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [sendingVerification, setSendingVerification] = useState(false)
  const [verificationError, setVerificationError] = useState<string | null>(null)
  const [verificationNotice, setVerificationNotice] = useState<string | null>(null)

  useEffect(() => {
    setDisplayName(me?.display_name ?? '')
    setCurrency(me?.default_currency ?? 'EUR')
  }, [me])

  async function saveProfile(event: FormEvent) {
    event.preventDefault()
    if (!token) {
      return
    }
    setSaving(true)
    setError(null)
    setNotice(null)
    try {
      await api.updateMe(token, {
        display_name: displayName.trim(),
        default_currency: currency,
      })
      await refreshMe()
      setNotice('Profile updated.')
    } catch (saveError) {
      setError(errorMessage(saveError))
    } finally {
      setSaving(false)
    }
  }

  async function resendVerification() {
    setSendingVerification(true)
    setVerificationError(null)
    setVerificationNotice(null)
    try {
      await sendVerificationEmail()
      setVerificationNotice('Verification email sent.')
    } catch (verificationFailure) {
      setVerificationError(errorMessage(verificationFailure))
    } finally {
      setSendingVerification(false)
    }
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-white">Profile</h1>
        <p className="mt-1 text-sm text-slate-400">
          Your account and preferences.
        </p>
      </div>

      <Card>
        <form className="space-y-4" onSubmit={saveProfile}>
          <div className="flex items-center gap-3">
            <span className="flex size-12 items-center justify-center rounded-full bg-mint-400/15 text-lg font-semibold text-mint-300">
              {(me?.display_name ?? '?').slice(0, 1).toUpperCase()}
            </span>
            <div>
              <p className="font-medium text-white">{me?.display_name}</p>
              <p className="text-sm text-slate-400">{me?.email ?? 'No email'}</p>
            </div>
          </div>

          <Field label="Display name">
            <Input
              value={displayName}
              onChange={(event) => setDisplayName(event.target.value)}
              required
              maxLength={100}
            />
          </Field>

          <Field label="Default currency" hint="Used for new groups and expenses.">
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

          <Button type="submit" disabled={saving}>
            {saving ? <Spinner /> : null}
            Save profile
          </Button>
        </form>
      </Card>

      {mode === 'firebase' ? (
        <Card className="space-y-3">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-400">
            Email verification
          </h2>
          <p className="text-sm text-slate-400">
            {emailVerified
              ? 'Your email address is verified.'
              : 'Your email address is not verified yet. Verify it to secure password recovery.'}
          </p>
          {!emailVerified ? (
            <Button
              variant="secondary"
              onClick={() => {
                void resendVerification()
              }}
              disabled={sendingVerification}
            >
              {sendingVerification ? <Spinner /> : null}
              Resend verification email
            </Button>
          ) : null}
          {verificationError ? <Alert>{verificationError}</Alert> : null}
          {verificationNotice ? (
            <Alert tone="success">{verificationNotice}</Alert>
          ) : null}
        </Card>
      ) : null}

      <Card className="space-y-2">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-400">
          Telegram assistant
        </h2>
        <p className="text-sm text-slate-400">
          The Telegram assistant is a separate project. Account-linking endpoints are
          available; the assistant supplies the bot experience.
        </p>
      </Card>

      <Button
        variant="danger"
        onClick={() => {
          void signOut()
        }}
      >
        <LogOutIcon className="size-4" />
        Sign out
      </Button>
    </div>
  )
}
