import { cn } from '../lib/cn'
import { initials } from '../lib/format'

function isEmojiIcon(value: string | null | undefined): value is string {
  if (!value) {
    return false
  }
  return (
    Array.from(value).length <= 12 &&
    !/[A-Za-z0-9]/.test(value) &&
    value.trim().length > 0
  )
}

export function GroupEmoji({
  icon,
  name,
  size = 44,
  className,
}: {
  icon: string | null | undefined
  name: string
  size?: number
  className?: string
}) {
  const emoji = isEmojiIcon(icon) ? icon : null
  return (
    <span
      className={cn(
        'inline-flex shrink-0 items-center justify-center overflow-hidden rounded-2xl ring-1 ring-white/10',
        emoji
          ? 'bg-gradient-to-br from-mint-400/20 via-sky-400/10 to-violet-400/15'
          : 'bg-mint-400/10 text-mint-300',
        className,
      )}
      style={{
        width: size,
        height: size,
        fontSize: emoji
          ? Math.round(size * 0.54)
          : Math.max(10, Math.round(size * 0.32)),
      }}
      aria-hidden="true"
    >
      {emoji ?? (
        <span className="font-semibold tracking-tight">{initials(name)}</span>
      )}
    </span>
  )
}
