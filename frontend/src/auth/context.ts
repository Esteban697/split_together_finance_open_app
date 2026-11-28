import { createContext, useContext } from 'react'

import type { Me } from '../lib/types'

export type AuthMode = 'supabase' | 'dev'
export type AuthStatus = 'loading' | 'signed-out' | 'signed-in'

export interface AuthContextValue {
  status: AuthStatus
  me: Me | null
  token: string | null
  mode: AuthMode
  signInWithPassword: (email: string, password: string) => Promise<void>
  signUpWithPassword: (
    email: string,
    password: string,
    displayName: string,
  ) => Promise<{ needsConfirmation: boolean }>
  signInWithDevToken: (token: string) => Promise<void>
  signOut: () => Promise<void>
  refreshMe: () => Promise<void>
}

export const AuthContext = createContext<AuthContextValue | null>(null)

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext)
  if (value === null) {
    throw new Error('useAuth must be used inside AuthProvider.')
  }
  return value
}
