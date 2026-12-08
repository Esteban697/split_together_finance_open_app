import { useState, type FormEvent } from 'react'

import { useAuth } from '../auth/context'
import { useI18n } from '../i18n'
import { errorMessage } from '../lib/api'
import { firebaseConfigMissing } from '../lib/firebase'
import { Alert, Button, Card, Field, Input, Spinner, Textarea } from '../components/ui'
import { LanguageToggle } from '../components/LanguageToggle'
import { LogoMark } from '../components/icons'

export function SignInPage() {
  const { t } = useI18n()
  const {
    mode,
    signInWithPassword,
    signUpWithPassword,
    signInWithDevToken,
    sendPasswordReset,
  } = useAuth()

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [displayName, setDisplayName] = useState('')
  const [isSignUp, setIsSignUp] = useState(false)
  const [devToken, setDevToken] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  async function handleFirebaseSubmit(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    setNotice(null)
    try {
      if (isSignUp) {
        const result = await signUpWithPassword(email, password, displayName)
        if (result.verificationSent) {
          setNotice(t('auth.accountCreated'))
        }
      } else {
        await signInWithPassword(email, password)
      }
    } catch (submitError) {
      setError(errorMessage(submitError, t))
    } finally {
      setBusy(false)
    }
  }

  async function handleForgotPassword() {
    if (!email.trim()) {
      setError(t('auth.enterEmailFirst'))
      return
    }
    setBusy(true)
    setError(null)
    setNotice(null)
    try {
      await sendPasswordReset(email.trim())
      setNotice(t('auth.resetSent'))
    } catch (resetError) {
      setError(errorMessage(resetError, t))
    } finally {
      setBusy(false)
    }
  }

  async function handleDevSubmit(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await signInWithDevToken(devToken)
    } catch (submitError) {
      setError(errorMessage(submitError, t))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="relative flex min-h-svh items-center justify-center bg-night-950 px-4 py-10 text-slate-200">
      <div className="absolute right-4 top-4">
        <LanguageToggle />
      </div>
      <div className="w-full max-w-md space-y-6">
        <div className="text-center">
          <div className="flex items-center justify-center gap-2 text-xl font-semibold text-white">
            <LogoMark className="size-9" />
            SplitTogether
          </div>
          <p className="mt-2 text-sm text-slate-400">{t('app.tagline')}</p>
        </div>

        <Card className="space-y-4 p-5">
          {mode === 'firebase' ? (
            <form className="space-y-4" onSubmit={handleFirebaseSubmit}>
              <div>
                <h1 className="text-lg font-semibold text-white">
                  {isSignUp ? t('auth.createYourAccount') : t('auth.signIn')}
                </h1>
                <p className="mt-1 text-sm text-slate-400">
                  {isSignUp ? t('auth.signUpSubtitle') : t('auth.signInSubtitle')}
                </p>
              </div>

              {isSignUp ? (
                <Field label={t('common.displayName')}>
                  <Input
                    value={displayName}
                    onChange={(event) => setDisplayName(event.target.value)}
                    autoComplete="name"
                    required
                    placeholder="Alex"
                  />
                </Field>
              ) : null}

              <Field label={t('common.email')}>
                <Input
                  type="email"
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  autoComplete="email"
                  required
                  placeholder="you@example.com"
                />
              </Field>

              <Field label={t('common.password')}>
                <Input
                  type="password"
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  autoComplete={isSignUp ? 'new-password' : 'current-password'}
                  required
                  minLength={6}
                  placeholder="••••••••"
                />
              </Field>

              {error ? <Alert>{error}</Alert> : null}
              {notice ? <Alert tone="success">{notice}</Alert> : null}

              <Button type="submit" className="w-full" disabled={busy}>
                {busy ? <Spinner /> : null}
                {isSignUp ? t('auth.createAccount') : t('auth.signIn')}
              </Button>

              {!isSignUp ? (
                <button
                  type="button"
                  className="w-full text-center text-sm text-slate-400 hover:text-mint-300"
                  onClick={handleForgotPassword}
                  disabled={busy}
                >
                  {t('auth.forgotPassword')}
                </button>
              ) : null}

              <button
                type="button"
                className="w-full text-center text-sm text-slate-400 hover:text-mint-300"
                onClick={() => {
                  setIsSignUp((value) => !value)
                  setError(null)
                  setNotice(null)
                }}
              >
                {isSignUp ? t('auth.alreadyAccount') : t('auth.needAccount')}
              </button>
            </form>
          ) : firebaseConfigMissing ? (
            <Alert tone="error">{t('auth.firebaseNotConfigured')}</Alert>
          ) : (
            <form className="space-y-4" onSubmit={handleDevSubmit}>
              <div>
                <h1 className="text-lg font-semibold text-white">
                  {t('auth.devTitle')}
                </h1>
                <p className="mt-1 text-sm text-slate-400">
                  {t('auth.devSubtitle')}
                </p>
              </div>

              <div className="rounded-xl border border-white/10 bg-night-950/60 p-3 text-xs text-slate-400">
                <p className="mb-1 font-medium text-slate-300">{t('auth.devMint')}</p>
                <code className="block break-all text-mint-300">
                  docker compose exec api python -m scripts.mint_dev_token --name
                  &quot;Alex&quot; --email alex@example.com
                </code>
              </div>

              <Field label={t('auth.devToken')}>
                <Textarea
                  rows={4}
                  value={devToken}
                  onChange={(event) => setDevToken(event.target.value)}
                  placeholder="eyJhbGciOi..."
                  spellCheck={false}
                  required
                />
              </Field>

              {error ? <Alert>{error}</Alert> : null}

              <Button type="submit" className="w-full" disabled={busy}>
                {busy ? <Spinner /> : null}
                {t('auth.signIn')}
              </Button>
            </form>
          )}
        </Card>

        <p className="text-center text-xs text-slate-500">{t('auth.footer')}</p>
      </div>
    </div>
  )
}
