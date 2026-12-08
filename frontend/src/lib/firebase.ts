import { getApps, initializeApp } from '@firebase/app'
import { getAuth, type Auth } from '@firebase/auth'

import type { Translate, TranslationKey } from '../i18n/translations'

const apiKey = import.meta.env.VITE_FIREBASE_API_KEY as string | undefined
const authDomain = import.meta.env.VITE_FIREBASE_AUTH_DOMAIN as string | undefined
const projectId = import.meta.env.VITE_FIREBASE_PROJECT_ID as string | undefined
const appId = import.meta.env.VITE_FIREBASE_APP_ID as string | undefined

const firebaseConfig =
  apiKey && authDomain && projectId && appId
    ? { apiKey, authDomain, projectId, appId }
    : null

export const firebaseAuth: Auth | null = firebaseConfig
  ? getAuth(getApps()[0] ?? initializeApp(firebaseConfig))
  : null

export const authMode: 'firebase' | 'dev' = firebaseAuth ? 'firebase' : 'dev'

const allowDevAuth = import.meta.env.VITE_ALLOW_DEV_AUTH === 'true'

/** A production build must never silently expose the development-token form. */
export const firebaseConfigMissing =
  firebaseConfig === null && import.meta.env.PROD && !allowDevAuth

const FIREBASE_ERROR_MESSAGES: Record<string, TranslationKey> = {
  'auth/invalid-credential': 'auth.invalidCredential',
  'auth/invalid-login-credentials': 'auth.invalidCredential',
  'auth/user-not-found': 'auth.invalidCredential',
  'auth/wrong-password': 'auth.invalidCredential',
  'auth/email-already-in-use': 'auth.emailInUse',
  'auth/weak-password': 'auth.weakPassword',
  'auth/invalid-email': 'auth.invalidEmail',
  'auth/too-many-requests': 'auth.tooManyRequests',
  'auth/network-request-failed': 'auth.network',
}

export function firebaseErrorMessage(error: unknown, t: Translate): string {
  if (typeof error === 'object' && error !== null && 'code' in error) {
    const code = String((error as { code: unknown }).code)
    const key = FIREBASE_ERROR_MESSAGES[code]
    if (key) {
      return t(key)
    }
  }
  return t('auth.failed')
}
