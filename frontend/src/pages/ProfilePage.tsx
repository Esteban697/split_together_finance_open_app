import { useCallback, useEffect, useState, type FormEvent } from 'react'

import { useAuth } from '../auth/context'
import { useI18n } from '../i18n'
import { api, errorMessage } from '../lib/api'
import { AVATAR_COLORS, avatarColorOption } from '../lib/avatar'
import { cn } from '../lib/cn'
import { CURRENCIES } from '../lib/format'
import type {
  AvatarColor,
  TelegramLinkStart,
  TelegramLinkStatus,
} from '../lib/types'
import {
  Alert,
  Button,
  Card,
  Field,
  Input,
  Select,
  Spinner,
} from '../components/ui'
import { LetterAvatar } from '../components/LetterAvatar'
import { LogOutIcon } from '../components/icons'

export function ProfilePage() {
  const { locale, t } = useI18n()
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
  const [avatarColor, setAvatarColor] = useState<AvatarColor>(
    me?.avatar_color ??
      avatarColorOption(null, me?.display_name ?? '').id,
  )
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
      setTelegramError(errorMessage(statusError, t))
    } finally {
      setTelegramLoading(false)
    }
  }, [token, t])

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
        setTelegramError(t('profile.telegramExpired'))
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
          setTelegramNotice(t('profile.telegramConnectedNotice'))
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
  }, [token, linkCode, t])

  useEffect(() => {
    setDisplayName(me?.display_name ?? '')
    setAvatarColor(
      me?.avatar_color ??
        avatarColorOption(null, me?.display_name ?? '').id,
    )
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
        avatar_color: avatarColor,
      })
      await refreshMe()
      setNotice(t('profile.saved'))
    } catch (saveError) {
      setError(errorMessage(saveError, t))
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
      setVerificationNotice(t('profile.verificationSent'))
    } catch (verificationFailure) {
      setVerificationError(errorMessage(verificationFailure, t))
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
          setTelegramNotice(t('profile.telegramAlready'))
        } else {
          setTelegramError(errorMessage(linkError, t))
        }
      } catch {
        setTelegramError(errorMessage(linkError, t))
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
      setTelegramError(t('profile.telegramCopyFailed'))
    }
  }

  async function disconnectTelegram() {
    if (!token) {
      return
    }
    const confirmed = window.confirm(t('profile.telegramConfirmDisconnect'))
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
      setTelegramNotice(t('profile.telegramDisconnectedNotice'))
    } catch (unlinkError) {
      setTelegramError(errorMessage(unlinkError, t))
    } finally {
      setTelegramBusy(false)
    }
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-white">
          {t('profile.title')}
        </h1>
        <p className="mt-1 text-sm text-slate-400">{t('profile.subtitle')}</p>
      </div>

      <Card>
        <form className="space-y-4" onSubmit={saveProfile}>
          <div className="flex items-center gap-3">
            <LetterAvatar
              name={displayName || me?.display_name}
              color={avatarColor}
              size={56}
              label={me?.display_name}
            />
            <div>
              <p className="font-medium text-white">{me?.display_name}</p>
              <p className="text-sm text-slate-400">
                {me?.email ?? t('profile.noEmail')}
              </p>
            </div>
          </div>

          <Field
            label={t('profile.avatarColor')}
            hint={t('profile.avatarColorHint')}
          >
            <div className="flex flex-wrap gap-2">
              {AVATAR_COLORS.map((option) => (
                <button
                  key={option.id}
                  type="button"
                  aria-label={t(option.labelKey)}
                  aria-pressed={avatarColor === option.id}
                  onClick={() => setAvatarColor(option.id)}
                  className={cn(
                    'size-8 rounded-full ring-2 ring-offset-2 ring-offset-night-900 transition hover:scale-105',
                    option.swatch,
                    avatarColor === option.id
                      ? 'ring-white'
                      : 'ring-transparent',
                  )}
                />
              ))}
            </div>
          </Field>

          <Field label={t('profile.displayName')}>
            <Input
              value={displayName}
              onChange={(event) => setDisplayName(event.target.value)}
              required
              maxLength={100}
            />
          </Field>

          <Field
            label={t('profile.defaultCurrency')}
            hint={t('profile.defaultCurrencyHint')}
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

          <Button type="submit" disabled={saving}>
            {saving ? <Spinner /> : null}
            {t('profile.save')}
          </Button>
        </form>
      </Card>

      {mode === 'firebase' ? (
        <Card className="space-y-3">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-400">
            {t('profile.emailVerification')}
          </h2>
          <p className="text-sm text-slate-400">
            {emailVerified ? t('profile.verified') : t('profile.unverified')}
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
              {t('profile.resend')}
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
          {t('profile.telegramTitle')}
        </h2>
        <p className="text-sm text-slate-400">{t('profile.telegramBody')}</p>

        {telegramLoading && !telegram ? (
          <p className="text-sm text-slate-400">{t('profile.telegramChecking')}</p>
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
              {t('profile.telegramRetry')}
            </Button>
          </>
        ) : null}

        {telegram?.linked ? (
          <>
            <p className="text-sm text-mint-300">
              {telegram.linked_at
                ? t('profile.telegramConnectedSince', {
                    date: new Date(telegram.linked_at).toLocaleDateString(locale),
                  })
                : t('profile.telegramConnected')}
            </p>
            <Button
              variant="secondary"
              onClick={() => {
                void disconnectTelegram()
              }}
              disabled={telegramBusy}
            >
              {telegramBusy ? <Spinner /> : null}
              {t('profile.telegramDisconnect')}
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
            {t('profile.telegramConnect')}
          </Button>
        ) : null}

        {linkCode ? (
          <div className="space-y-3 rounded-xl border border-white/10 bg-night-950/60 p-3">
            <p className="text-sm text-slate-300">
              {t('profile.telegramCodeInstructions')}
            </p>
            <code className="block select-all break-all rounded-lg bg-night-950 px-3 py-2 font-mono text-sm text-mint-300">
              {linkCode.token}
            </code>
            <p className="text-xs text-slate-500">
              {t('profile.telegramCodeExpires', {
                time: new Date(linkCode.expires_at).toLocaleTimeString(locale, {
                  hour: '2-digit',
                  minute: '2-digit',
                }),
              })}
            </p>
            <div className="flex flex-wrap gap-2">
              <Button
                variant="secondary"
                onClick={() => {
                  void copyLinkCode()
                }}
              >
                {codeCopied
                  ? t('profile.telegramCopied')
                  : t('profile.telegramCopyCode')}
              </Button>
              <Button
                variant="ghost"
                onClick={() => {
                  setLinkCode(null)
                  setCodeCopied(false)
                }}
              >
                {t('profile.telegramCancel')}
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
        {t('profile.signOut')}
      </Button>
    </div>
  )
}
