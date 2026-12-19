import type { TranslationKey } from '../i18n/translations'
import type { AvatarColor } from './types'

export interface AvatarColorOption {
  id: AvatarColor
  labelKey: TranslationKey
  swatch: string
  tile: string
  glyph: string
  ring: string
}

export const AVATAR_COLORS: AvatarColorOption[] = [
  {
    id: 'mint',
    labelKey: 'avatarColors.mint',
    swatch: 'bg-mint-400',
    tile: 'bg-mint-400/20',
    glyph: 'text-mint-200',
    ring: 'ring-mint-300/70',
  },
  {
    id: 'sky',
    labelKey: 'avatarColors.sky',
    swatch: 'bg-sky-400',
    tile: 'bg-sky-400/20',
    glyph: 'text-sky-200',
    ring: 'ring-sky-300/70',
  },
  {
    id: 'violet',
    labelKey: 'avatarColors.violet',
    swatch: 'bg-violet-400',
    tile: 'bg-violet-400/20',
    glyph: 'text-violet-200',
    ring: 'ring-violet-300/70',
  },
  {
    id: 'amber',
    labelKey: 'avatarColors.amber',
    swatch: 'bg-amber-400',
    tile: 'bg-amber-400/20',
    glyph: 'text-amber-200',
    ring: 'ring-amber-300/70',
  },
  {
    id: 'rose',
    labelKey: 'avatarColors.rose',
    swatch: 'bg-rose-400',
    tile: 'bg-rose-400/20',
    glyph: 'text-rose-200',
    ring: 'ring-rose-300/70',
  },
  {
    id: 'lime',
    labelKey: 'avatarColors.lime',
    swatch: 'bg-lime-400',
    tile: 'bg-lime-400/20',
    glyph: 'text-lime-200',
    ring: 'ring-lime-300/70',
  },
  {
    id: 'cyan',
    labelKey: 'avatarColors.cyan',
    swatch: 'bg-cyan-400',
    tile: 'bg-cyan-400/20',
    glyph: 'text-cyan-200',
    ring: 'ring-cyan-300/70',
  },
  {
    id: 'fuchsia',
    labelKey: 'avatarColors.fuchsia',
    swatch: 'bg-fuchsia-400',
    tile: 'bg-fuchsia-400/20',
    glyph: 'text-fuchsia-200',
    ring: 'ring-fuchsia-300/70',
  },
  {
    id: 'orange',
    labelKey: 'avatarColors.orange',
    swatch: 'bg-orange-400',
    tile: 'bg-orange-400/20',
    glyph: 'text-orange-200',
    ring: 'ring-orange-300/70',
  },
  {
    id: 'emerald',
    labelKey: 'avatarColors.emerald',
    swatch: 'bg-emerald-400',
    tile: 'bg-emerald-400/20',
    glyph: 'text-emerald-200',
    ring: 'ring-emerald-300/70',
  },
]

const BY_ID = new Map(AVATAR_COLORS.map((option) => [option.id, option]))

export function avatarColorOption(
  color: AvatarColor | string | null | undefined,
  seed: string,
): AvatarColorOption {
  if (color && BY_ID.has(color as AvatarColor)) {
    return BY_ID.get(color as AvatarColor) as AvatarColorOption
  }
  let hash = 0
  for (const character of seed) {
    hash += character.codePointAt(0) ?? 0
  }
  return AVATAR_COLORS[hash % AVATAR_COLORS.length]
}

export function firstInitial(name: string | null | undefined): string {
  const first = Array.from((name ?? '').trim())[0]
  return first ? first.toUpperCase() : '?'
}
