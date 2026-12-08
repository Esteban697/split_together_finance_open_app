import type {
  Translate,
  TranslationKey,
} from '../i18n/translations'

export const CURRENCIES = [
  'EUR',
  'USD',
  'GBP',
  'CHF',
  'JPY',
  'CAD',
  'AUD',
  'SEK',
  'NOK',
  'DKK',
  'PLN',
  'MXN',
  'BRL',
  'INR',
] as const

export const EXPENSE_CATEGORIES = [
  'food_drink',
  'groceries',
  'housing',
  'transportation',
  'travel',
  'shopping',
  'entertainment',
  'health',
  'utilities',
  'other',
] as const

const CATEGORY_KEYS: Record<string, TranslationKey> = {
  food_drink: 'categories.food_drink',
  groceries: 'categories.groceries',
  housing: 'categories.housing',
  transportation: 'categories.transportation',
  travel: 'categories.travel',
  shopping: 'categories.shopping',
  entertainment: 'categories.entertainment',
  health: 'categories.health',
  utilities: 'categories.utilities',
  other: 'categories.other',
}

export function categoryLabel(category: string, t: Translate): string {
  const key = CATEGORY_KEYS[category]
  return key ? t(key) : category
}

export function currencyFractionDigits(currency: string): number {
  try {
    const options = new Intl.NumberFormat('en', {
      style: 'currency',
      currency,
    }).resolvedOptions()
    return options.maximumFractionDigits ?? 2
  } catch {
    return 2
  }
}

export function formatMoney(
  amountMinor: number,
  currency: string,
  locale?: string,
): string {
  const digits = currencyFractionDigits(currency)
  try {
    return new Intl.NumberFormat(locale, {
      style: 'currency',
      currency,
    }).format(amountMinor / 10 ** digits)
  } catch {
    return `${(amountMinor / 10 ** digits).toFixed(digits)} ${currency}`
  }
}

export function minorToInput(amountMinor: number, currency: string): string {
  const digits = currencyFractionDigits(currency)
  if (digits === 0) {
    return String(amountMinor)
  }
  const factor = 10 ** digits
  const whole = Math.trunc(amountMinor / factor)
  const fraction = Math.abs(amountMinor % factor)
  return `${whole}.${String(fraction).padStart(digits, '0')}`
}

export function parseMoneyToMinor(value: string, currency: string): number | null {
  const digits = currencyFractionDigits(currency)
  const cleaned = value.trim().replace(/\s/g, '').replace(',', '.')
  const pattern = new RegExp(`^\\d+(?:\\.\\d{0,${digits}})?$`)
  if (!pattern.test(cleaned)) {
    return null
  }
  const [whole, fraction = ''] = cleaned.split('.')
  const minor =
    Number(whole) * 10 ** digits + Number(fraction.padEnd(digits, '0') || '0')
  return Number.isSafeInteger(minor) ? minor : null
}

export function formatDate(value: string, locale?: string): string {
  const date = new Date(`${value}T00:00:00`)
  if (Number.isNaN(date.getTime())) {
    return value
  }
  return date.toLocaleDateString(locale, {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  })
}

export function todayISO(): string {
  return new Date().toISOString().slice(0, 10)
}

export function initials(name: string | null | undefined): string {
  const trimmed = (name ?? '').trim()
  if (!trimmed) {
    return '?'
  }
  const parts = trimmed.split(/\s+/)
  return parts
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? '')
    .join('')
}
