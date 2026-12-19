import type { ReactNode } from 'react'

import { cn } from '../lib/cn'

const CATEGORY_STYLES: Record<string, string> = {
  food_drink: 'bg-emerald-400/15 text-emerald-300',
  groceries: 'bg-lime-400/15 text-lime-300',
  housing: 'bg-sky-400/15 text-sky-300',
  transportation: 'bg-amber-400/15 text-amber-300',
  travel: 'bg-cyan-400/15 text-cyan-300',
  shopping: 'bg-fuchsia-400/15 text-fuchsia-300',
  entertainment: 'bg-violet-400/15 text-violet-300',
  health: 'bg-rose-400/15 text-rose-300',
  utilities: 'bg-orange-400/15 text-orange-300',
  other: 'bg-slate-400/15 text-slate-300',
}

const GLYPHS: Record<string, ReactNode> = {
  food_drink: (
    <>
      <path d="M7 3v8M4.5 3v5a2.5 2.5 0 0 0 5 0V3M7 13v8" />
      <path d="M17 3c-1.7 1.8-2.5 4-2.5 6.5 0 1.7 1 2.8 2.5 3v8.5" />
      <path d="M17 3v17.5" />
    </>
  ),
  groceries: (
    <>
      <path d="M3 4h2l2.2 11h10.6L20 7H6" />
      <circle cx="9" cy="19" r="1.3" />
      <circle cx="17" cy="19" r="1.3" />
    </>
  ),
  housing: (
    <>
      <path d="M4 10.5 12 4l8 6.5" />
      <path d="M6 9.5V20h12V9.5" />
      <path d="M10 20v-6h4v6" />
    </>
  ),
  transportation: (
    <>
      <path d="M5 16v-5l2-5h10l2 5v5" />
      <path d="M4 13h16M4 16h16" />
      <circle cx="7.5" cy="18" r="1.3" />
      <circle cx="16.5" cy="18" r="1.3" />
    </>
  ),
  travel: (
    <>
      <path d="m3 13 18-7-4 14-5-5-4 2 1-4-6 0Z" />
      <path d="m8 13 9-7" />
    </>
  ),
  shopping: (
    <>
      <path d="M5 8h14l-1 12H6L5 8Z" />
      <path d="M9 8V6a3 3 0 0 1 6 0v2" />
    </>
  ),
  entertainment: (
    <>
      <path d="M4 7h16v10H4z" />
      <path d="M8 11h.01M8 14h.01M16 11h.01M16 14h.01" />
      <path d="M11 12.5h2" />
    </>
  ),
  health: (
    <>
      <path d="M12 20s-7-4.3-7-9a4 4 0 0 1 7-2.3A4 4 0 0 1 19 11c0 4.7-7 9-7 9Z" />
      <path d="M12 9v6M9 12h6" />
    </>
  ),
  utilities: (
    <>
      <path d="m13 2-7 11h5l-1 9 7-11h-5l1-9Z" />
    </>
  ),
  other: (
    <>
      <path d="M6 3h12v18l-3-2-3 2-3-2-3 2V3Z" />
      <path d="M9 8h6M9 12h6" />
    </>
  ),
}

export function CategoryIcon({
  category,
  className,
}: {
  category: string
  className?: string
}) {
  const style = CATEGORY_STYLES[category] ?? CATEGORY_STYLES.other
  return (
    <span
      className={cn(
        'inline-flex shrink-0 items-center justify-center rounded-2xl',
        style,
        className ?? 'size-11',
      )}
      aria-hidden="true"
    >
      <svg
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.7"
        strokeLinecap="round"
        strokeLinejoin="round"
        className="h-[55%] w-[55%]"
      >
        {GLYPHS[category] ?? GLYPHS.other}
      </svg>
    </span>
  )
}
