import { getApps, initializeApp } from '@firebase/app'
import { getAuth, type Auth } from '@firebase/auth'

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

const FIREBASE_ERROR_MESSAGES: Record<string, string> = {
  'auth/invalid-credential': 'Incorrect email or password.',
  'auth/invalid-login-credentials': 'Incorrect email or password.',
  'auth/user-not-found': 'Incorrect email or password.',
  'auth/wrong-password': 'Incorrect email or password.',
  'auth/email-already-in-use': 'An account with this email already exists.',
  'auth/weak-password': 'Choose a password with at least 6 characters.',
  'auth/invalid-email': 'Enter a valid email address.',
  'auth/too-many-requests': 'Too many attempts. Please try again later.',
  'auth/network-request-failed': 'Network error. Check your connection and try again.',
}

export function firebaseErrorMessage(error: unknown): string {
  if (typeof error === 'object' && error !== null && 'code' in error) {
    const code = String((error as { code: unknown }).code)
    const friendly = FIREBASE_ERROR_MESSAGES[code]
    if (friendly) {
      return friendly
    }
  }
  return error instanceof Error ? error.message : 'Authentication failed.'
}
