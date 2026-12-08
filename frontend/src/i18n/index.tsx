import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react'

import {
  en,
  es,
  type Translate,
  type TranslationKey,
  type TranslationParams,
} from './translations'

export type Language = 'en' | 'es'

interface LanguageContextValue {
  language: Language
  locale: string
  setLanguage: (language: Language) => void
  toggleLanguage: () => void
  t: Translate
}

const STORAGE_KEY = 'splittogether.language'
const LanguageContext = createContext<LanguageContextValue | null>(null)

function storedLanguage(): Language | null {
  try {
    const value = window.localStorage.getItem(STORAGE_KEY)
    return value === 'en' || value === 'es' ? value : null
  } catch {
    return null
  }
}

function initialLanguage(): Language {
  const stored = storedLanguage()
  if (stored) {
    return stored
  }
  return window.navigator.language.toLowerCase().startsWith('es') ? 'es' : 'en'
}

function interpolate(template: string, params?: TranslationParams): string {
  if (!params) {
    return template
  }
  return template.replace(/\{(\w+)\}/g, (match, name: string) => {
    const value = params[name]
    return value === undefined ? match : String(value)
  })
}

export function LanguageProvider({ children }: { children: ReactNode }) {
  const [language, setLanguageState] = useState<Language>(initialLanguage)

  const setLanguage = useCallback((next: Language) => {
    setLanguageState(next)
  }, [])

  const toggleLanguage = useCallback(() => {
    setLanguageState((current) => (current === 'en' ? 'es' : 'en'))
  }, [])

  const t = useCallback<Translate>(
    (key, params) => interpolate((language === 'es' ? es : en)[key], params),
    [language],
  )

  useEffect(() => {
    document.documentElement.lang = language
    document.title = t('app.title')
    try {
      window.localStorage.setItem(STORAGE_KEY, language)
    } catch {
      // Language still works for this page when storage is unavailable.
    }
  }, [language, t])

  const value = useMemo<LanguageContextValue>(
    () => ({
      language,
      locale: language === 'es' ? 'es-419' : 'en-US',
      setLanguage,
      toggleLanguage,
      t,
    }),
    [language, setLanguage, toggleLanguage, t],
  )

  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>
}

export function useI18n(): LanguageContextValue {
  const value = useContext(LanguageContext)
  if (!value) {
    throw new Error('useI18n must be used inside LanguageProvider')
  }
  return value
}

export function translateApiError(t: Translate, code: string): string | null {
  const key = `apiErrors.${code}` as TranslationKey
  const translated = t(key)
  return translated === key ? null : translated
}
