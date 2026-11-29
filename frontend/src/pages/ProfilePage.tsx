import { useCallback, useEffect, useState, type FormEvent } from 'react'

import { useAuth } from '../auth/context'
import { api, errorMessage } from '../lib/api'
import { CURRENCIES } from '../lib/format'
import type { TelegramLinkStart, TelegramLinkStatus } from '../lib/types'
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
  const [telegram, setTelegram] = useState<TelegramLinkStatus | null>(null)
  const [telegramLoading, setTelegramLoading] = useState(true)
  const [telegramBusy, setTelegramBusy] = useState(false)
  const [telegramError, setTelegramError] = useState<string | null>(null)
  const [telegramNotice, setTelegramNotice] = useState<string | null>(null)
  const [linkCode, setLinkCode] = useState<TelegramLinkStart | null>(null)
  const [codeCopied, setCodeCopied] = useState(false)

  const loadTelegramStatus = useCallback(async () => {
    if (!token) {
      setTelegramLoading(false)
      return
    }
    setTelegramLoading(true)
    try {
      const status = await api.getTelegramLinkStatus(token)
      setTelegram(status)
      setTelegramError(null)
      if (status.linked) {
        setLinkCode(null)
        setCodeCopied(false)
      }
    } catch (statusError) {
      setTelegramError(errorMessage(statusError))
    } finally {
      setTelegramLoading(false)
    }
  }, [token])

  useEffect(() => {
    void loadTelegramStatus()
  }, [loadTelegramStatus])

  useEffect(() => {
    if (!token || !linkCode) {
      return
    }
    let cancelled = false
    const expiresAt = Date.parse(linkCode.expires_at)
    const interval = window.setInterval(() => {
      if (Date.now() >= expiresAt) {
        setLinkCode(null)
        setTelegramError('That linking code expired. Generate a new one.')
        return
      }
      api
        .getTelegramLinkStatus(token)
        .then((status) => {
          if (cancelled || !status.linked) {
            return
          }
          setTelegram(status)
          setTelegramError(null)
          setTelegramNotice('Telegram connected.')
          setLinkCode(null)
          setCodeCopied(false)
        })
        .catch(() => {
          // Keep waiting; a transient status failure should not discard the code.
        })
    }, 4000)
    return () => {
      cancelled = true
      window.clearInterval(interval)
    }
  }, [token, linkCode])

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

  async function startTelegramLink() {
    if (!token) {
      return
    }
    setTelegramBusy(true)
    setTelegramError(null)
    setTelegramNotice(null)
    setCodeCopied(false)
    try {
      setLinkCode(await api.startTelegramLink(token))
    } catch (linkError) {
      try {
        const status = await api.getTelegramLinkStatus(token)
        if (status.linked) {
          setTelegram(status)
          setTelegramNotice('Telegram is already connected.')
        } else {
          setTelegramError(errorMessage(linkError))
        }
      } catch {
        setTelegramError(errorMessage(linkError))
      }
    } finally {
      setTelegramBusy(false)
    }
  }

  async function copyLinkCode() {
    if (!linkCode) {
      return
    }
    try {
      if (!navigator.clipboard) {
        throw new Error('Clipboard unavailable')
      }
      await navigator.clipboard.writeText(linkCode.token)
      setCodeCopied(true)
    } catch {
      setTelegramError('Copy failed; select the code and copy it manually.')
    }
  }

  async function disconnectTelegram() {
    if (!token) {
      return
    }
    const confirmed = window.confirm(
      'Disconnect Telegram? The assistant will stop acting for your account.',
    )
    if (!confirmed) {
      return
    }
    setTelegramBusy(true)
    setTelegramError(null)
    setTelegramNotice(null)
    try {
      setTelegram(await api.unlinkTelegram(token))
      setLinkCode(null)
      setCodeCopied(false)
      setTelegramNotice('Telegram disconnected.')
    } catch (unlinkError) {
      setTelegramError(errorMessage(unlinkError))
    } finally {
      setTelegramBusy(false)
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

      <Card className="space-y-3">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-400">
          Telegram assistant
        </h2>
        <p className="text-sm text-slate-400">
          Connect your Telegram account so the assistant can record expenses for you.
          Linking uses a one-time code; your password is never shared.
        </p>

        {telegramLoading && !telegram ? (
          <p className="text-sm text-slate-400">Checking connection…</p>
        ) : null}

        {telegramError && !telegram ? (
          <>
            <Alert>{telegramError}</Alert>
            <Button
              variant="secondary"
              onClick={() => {
                void loadTelegramStatus()
              }}
              disabled={telegramLoading}
            >
              {telegramLoading ? <Spinner /> : null}
              Retry
            </Button>
          </>
        ) : null}

        {telegram?.linked ? (
          <>
            <p className="text-sm text-mint-300">
              Connected
              {telegram.linked_at
                ? ` since ${new Date(telegram.linked_at).toLocaleDateString()}`
                : ''}
              .
            </p>
            <Button
              variant="secondary"
              onClick={() => {
                void disconnectTelegram()
              }}
              disabled={telegramBusy}
            >
              {telegramBusy ? <Spinner /> : null}
              Disconnect Telegram
            </Button>
          </>
        ) : null}

        {telegram && !telegram.linked && !linkCode ? (
          <Button
            onClick={() => {
              void startTelegramLink()
            }}
            disabled={telegramBusy}
          >
            {telegramBusy ? <Spinner /> : null}
            Connect Telegram
          </Button>
        ) : null}

        {linkCode ? (
          <div className="space-y-3 rounded-xl border border-white/10 bg-night-950/60 p-3">
            <p className="text-sm text-slate-300">
              Send this one-time code to the Telegram assistant when it asks for your
              linking code:
            </p>
            <code className="block select-all break-all rounded-lg bg-night-950 px-3 py-2 font-mono text-sm text-mint-300">
              {linkCode.token}
            </code>
            <p className="text-xs text-slate-500">
              Expires at{' '}
              {new Date(linkCode.expires_at).toLocaleTimeString([], {
                hour: '2-digit',
                minute: '2-digit',
              })}
              . Waiting for the assistant to confirm…
            </p>
            <div className="flex flex-wrap gap-2">
              <Button
                variant="secondary"
                onClick={() => {
                  void copyLinkCode()
                }}
              >
                {codeCopied ? 'Copied' : 'Copy code'}
              </Button>
              <Button
                variant="ghost"
                onClick={() => {
                  setLinkCode(null)
                  setCodeCopied(false)
                }}
              >
                Cancel
              </Button>
            </div>
          </div>
        ) : null}

        {telegramError && telegram ? <Alert>{telegramError}</Alert> : null}
        {telegramNotice ? <Alert tone="success">{telegramNotice}</Alert> : null}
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
