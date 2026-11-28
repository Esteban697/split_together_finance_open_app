import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'

import {
  createUserWithEmailAndPassword,
  onIdTokenChanged,
  sendEmailVerification,
  sendPasswordResetEmail,
  signInWithEmailAndPassword,
  signOut as firebaseSignOut,
  updateProfile,
} from '@firebase/auth'

import { api } from '../lib/api'
import {
  authMode,
  firebaseAuth,
  firebaseErrorMessage,
} from '../lib/firebase'
import type { Me } from '../lib/types'
import { AuthContext, type AuthContextValue, type AuthStatus } from './context'

const DEV_TOKEN_STORAGE_KEY = 'splittogether.devToken'

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<AuthStatus>('loading')
  const [token, setToken] = useState<string | null>(null)
  const [me, setMe] = useState<Me | null>(null)
  const [emailVerified, setEmailVerified] = useState(false)

  useEffect(() => {
    if (firebaseAuth) {
      const unsubscribe = onIdTokenChanged(firebaseAuth, (user) => {
        if (!user) {
          setToken(null)
          setEmailVerified(false)
          setMe(null)
          setStatus('signed-out')
          return
        }

        void user.getIdToken().then(
          (idToken) => {
            setToken(idToken)
            setEmailVerified(user.emailVerified)
          },
          () => {
            setToken(null)
            setMe(null)
            setStatus('signed-out')
          },
        )
      })
      return unsubscribe
    }

    const stored = window.localStorage.getItem(DEV_TOKEN_STORAGE_KEY)
    if (stored) {
      setToken(stored)
    } else {
      setStatus('signed-out')
    }
    return undefined
  }, [])

  useEffect(() => {
    if (!token) {
      setMe(null)
      setStatus('signed-out')
      return
    }

    let active = true
    setStatus('loading')
    api.getMe(token).then(
      (profile) => {
        if (active) {
          setMe(profile)
          setStatus('signed-in')
        }
      },
      () => {
        if (!active) {
          return
        }
        if (!firebaseAuth) {
          window.localStorage.removeItem(DEV_TOKEN_STORAGE_KEY)
        }
        setToken(null)
        setMe(null)
        setStatus('signed-out')
      },
    )
    return () => {
      active = false
    }
  }, [token])

  const signInWithPassword = useCallback(async (email: string, password: string) => {
    if (!firebaseAuth) {
      throw new Error('Firebase Authentication is not configured.')
    }
    try {
      const credential = await signInWithEmailAndPassword(firebaseAuth, email, password)
      setToken(await credential.user.getIdToken())
    } catch (error) {
      throw new Error(firebaseErrorMessage(error))
    }
  }, [])

  const signUpWithPassword = useCallback(
    async (email: string, password: string, displayName: string) => {
      if (!firebaseAuth) {
        throw new Error('Firebase Authentication is not configured.')
      }
      try {
        const credential = await createUserWithEmailAndPassword(
          firebaseAuth,
          email,
          password,
        )
        const trimmedName = displayName.trim()
        if (trimmedName) {
          await updateProfile(credential.user, { displayName: trimmedName })
        }

        let verificationSent = false
        try {
          await sendEmailVerification(credential.user)
          verificationSent = true
        } catch {
          // The account still works; the user can resend from Profile.
        }

        setToken(await credential.user.getIdToken(true))
        return { verificationSent }
      } catch (error) {
        throw new Error(firebaseErrorMessage(error))
      }
    },
    [],
  )

  const sendPasswordReset = useCallback(async (email: string) => {
    if (!firebaseAuth) {
      throw new Error('Firebase Authentication is not configured.')
    }
    try {
      await sendPasswordResetEmail(firebaseAuth, email)
    } catch (error) {
      throw new Error(firebaseErrorMessage(error))
    }
  }, [])

  const sendVerificationEmail = useCallback(async () => {
    if (!firebaseAuth?.currentUser) {
      throw new Error('Sign in again to verify your email.')
    }
    try {
      await sendEmailVerification(firebaseAuth.currentUser)
      await firebaseAuth.currentUser.reload()
      setEmailVerified(firebaseAuth.currentUser.emailVerified)
    } catch (error) {
      throw new Error(firebaseErrorMessage(error))
    }
  }, [])

  const signInWithDevToken = useCallback(async (value: string) => {
    const trimmed = value.trim()
    if (!trimmed) {
      throw new Error('Paste a development token first.')
    }
    const profile = await api.getMe(trimmed)
    window.localStorage.setItem(DEV_TOKEN_STORAGE_KEY, trimmed)
    setToken(trimmed)
    setMe(profile)
    setEmailVerified(true)
    setStatus('signed-in')
  }, [])

  const signOut = useCallback(async () => {
    if (firebaseAuth) {
      await firebaseSignOut(firebaseAuth)
    } else {
      window.localStorage.removeItem(DEV_TOKEN_STORAGE_KEY)
    }
    setToken(null)
    setMe(null)
    setEmailVerified(false)
    setStatus('signed-out')
  }, [])

  const refreshMe = useCallback(async () => {
    if (!token) {
      return
    }
    const profile = await api.getMe(token)
    setMe(profile)
    setStatus('signed-in')
  }, [token])

  const value = useMemo<AuthContextValue>(
    () => ({
      status,
      me,
      token,
      mode: authMode,
      emailVerified,
      signInWithPassword,
      signUpWithPassword,
      sendPasswordReset,
      sendVerificationEmail,
      signInWithDevToken,
      signOut,
      refreshMe,
    }),
    [
      status,
      me,
      token,
      emailVerified,
      signInWithPassword,
      signUpWithPassword,
      sendPasswordReset,
      sendVerificationEmail,
      signInWithDevToken,
      signOut,
      refreshMe,
    ],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
