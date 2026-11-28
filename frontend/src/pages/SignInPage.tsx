import { useState, type FormEvent } from 'react'

import { useAuth } from '../auth/context'
import { errorMessage } from '../lib/api'
import { firebaseConfigMissing } from '../lib/firebase'
import { Alert, Button, Card, Field, Input, Spinner, Textarea } from '../components/ui'
import { LogoMark } from '../components/icons'

export function SignInPage() {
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
          setNotice('Account created. Check your email to verify it.')
        }
      } else {
        await signInWithPassword(email, password)
      }
    } catch (submitError) {
      setError(errorMessage(submitError))
    } finally {
      setBusy(false)
    }
  }

  async function handleForgotPassword() {
    if (!email.trim()) {
      setError('Enter your email address first.')
      return
    }
    setBusy(true)
    setError(null)
    setNotice(null)
    try {
      await sendPasswordReset(email.trim())
      setNotice('Password reset email sent. Check your inbox.')
    } catch (resetError) {
      setError(errorMessage(resetError))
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
      setError(errorMessage(submitError))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="flex min-h-svh items-center justify-center bg-night-950 px-4 py-10 text-slate-200">
      <div className="w-full max-w-md space-y-6">
        <div className="text-center">
          <div className="flex items-center justify-center gap-2 text-xl font-semibold text-white">
            <LogoMark className="size-9" />
            SplitTogether
          </div>
          <p className="mt-2 text-sm text-slate-400">
            Shared expenses. Flexible splits. Clear balances.
          </p>
        </div>

        <Card className="space-y-4 p-5">
          {mode === 'firebase' ? (
            <form className="space-y-4" onSubmit={handleFirebaseSubmit}>
              <div>
                <h1 className="text-lg font-semibold text-white">
                  {isSignUp ? 'Create your account' : 'Sign in'}
                </h1>
                <p className="mt-1 text-sm text-slate-400">
                  {isSignUp
                    ? 'Register with email and password.'
                    : 'Welcome back to your groups.'}
                </p>
              </div>

              {isSignUp ? (
                <Field label="Display name">
                  <Input
                    value={displayName}
                    onChange={(event) => setDisplayName(event.target.value)}
                    autoComplete="name"
                    required
                    placeholder="Alex"
                  />
                </Field>
              ) : null}

              <Field label="Email">
                <Input
                  type="email"
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  autoComplete="email"
                  required
                  placeholder="you@example.com"
                />
              </Field>

              <Field label="Password">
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
                {isSignUp ? 'Create account' : 'Sign in'}
              </Button>

              {!isSignUp ? (
                <button
                  type="button"
                  className="w-full text-center text-sm text-slate-400 hover:text-mint-300"
                  onClick={handleForgotPassword}
                  disabled={busy}
                >
                  Forgot your password?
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
                {isSignUp
                  ? 'Already have an account? Sign in'
                  : 'Need an account? Register'}
              </button>
            </form>
          ) : firebaseConfigMissing ? (
            <Alert tone="error">
              Firebase Authentication is not configured for this production build. Set the
              <code> VITE_FIREBASE_* </code> environment variables and rebuild.
            </Alert>
          ) : (
            <form className="space-y-4" onSubmit={handleDevSubmit}>
              <div>
                <h1 className="text-lg font-semibold text-white">Development sign-in</h1>
                <p className="mt-1 text-sm text-slate-400">
                  Firebase is not configured, so paste a local development token.
                </p>
              </div>

              <div className="rounded-xl border border-white/10 bg-night-950/60 p-3 text-xs text-slate-400">
                <p className="mb-1 font-medium text-slate-300">Mint a token with:</p>
                <code className="block break-all text-mint-300">
                  docker compose exec api python -m scripts.mint_dev_token --name
                  &quot;Alex&quot; --email alex@example.com
                </code>
              </div>

              <Field label="Development token">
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
                Sign in
              </Button>
            </form>
          )}
        </Card>

        <p className="text-center text-xs text-slate-500">
          Self-hosted, no payment processing. Settlement records describe transfers made
          elsewhere.
        </p>
      </div>
    </div>
  )
}
