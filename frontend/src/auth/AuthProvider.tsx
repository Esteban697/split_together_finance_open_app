import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'

import { api } from '../lib/api'
import { authMode, supabase } from '../lib/supabase'
import type { Me } from '../lib/types'
import { AuthContext, type AuthContextValue, type AuthStatus } from './context'

const DEV_TOKEN_STORAGE_KEY = 'splittogether.devToken'

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<AuthStatus>('loading')
  const [token, setToken] = useState<string | null>(null)
  const [me, setMe] = useState<Me | null>(null)

  useEffect(() => {
    if (supabase) {
      let active = true
      void supabase.auth.getSession().then(({ data }) => {
        if (!active) {
          return
        }
        setToken(data.session?.access_token ?? null)
        if (!data.session) {
          setStatus('signed-out')
        }
      })
      const { data: listener } = supabase.auth.onAuthStateChange((_event, session) => {
        setToken(session?.access_token ?? null)
        if (!session) {
          setMe(null)
          setStatus('signed-out')
        }
      })
      return () => {
        active = false
        listener.subscription.unsubscribe()
      }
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
        if (!supabase) {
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
    if (!supabase) {
      throw new Error('Supabase is not configured.')
    }
    const { error } = await supabase.auth.signInWithPassword({ email, password })
    if (error) {
      throw new Error(error.message)
    }
  }, [])

  const signUpWithPassword = useCallback(
    async (email: string, password: string, displayName: string) => {
      if (!supabase) {
        throw new Error('Supabase is not configured.')
      }
      const { data, error } = await supabase.auth.signUp({
        email,
        password,
        options: { data: { full_name: displayName.trim() } },
      })
      if (error) {
        throw new Error(error.message)
      }
      return { needsConfirmation: data.session === null }
    },
    [],
  )

  const signInWithDevToken = useCallback(async (value: string) => {
    const trimmed = value.trim()
    if (!trimmed) {
      throw new Error('Paste a development token first.')
    }
    const profile = await api.getMe(trimmed)
    window.localStorage.setItem(DEV_TOKEN_STORAGE_KEY, trimmed)
    setToken(trimmed)
    setMe(profile)
    setStatus('signed-in')
  }, [])

  const signOut = useCallback(async () => {
    if (supabase) {
      await supabase.auth.signOut()
    } else {
      window.localStorage.removeItem(DEV_TOKEN_STORAGE_KEY)
    }
    setToken(null)
    setMe(null)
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
      signInWithPassword,
      signUpWithPassword,
      signInWithDevToken,
      signOut,
      refreshMe,
    }),
    [
      status,
      me,
      token,
      signInWithPassword,
      signUpWithPassword,
      signInWithDevToken,
      signOut,
      refreshMe,
    ],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
