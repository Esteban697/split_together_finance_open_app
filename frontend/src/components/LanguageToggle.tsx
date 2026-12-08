import { useI18n } from '../i18n'
import { cn } from '../lib/cn'
import { FlagES, FlagGB } from './icons'

export function LanguageToggle({ className }: { className?: string }) {
  const { language, toggleLanguage, t } = useI18n()
  const nextLanguage = language === 'en' ? 'es' : 'en'
  const label =
    language === 'en' ? t('language.switchToSpanish') : t('language.switchToEnglish')

  return (
    <button
      type="button"
      onClick={toggleLanguage}
      aria-label={label}
      title={label}
      className={cn(
        'inline-flex size-9 items-center justify-center rounded-full border border-white/10 bg-white/5 transition hover:bg-white/10',
        className,
      )}
    >
      {nextLanguage === 'es' ? (
        <FlagES className="h-4 w-6" />
      ) : (
        <FlagGB className="h-4 w-6" />
      )}
    </button>
  )
}
