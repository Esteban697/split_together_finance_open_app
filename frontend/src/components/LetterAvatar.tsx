import { cn } from '../lib/cn'
import { avatarColorOption, firstInitial } from '../lib/avatar'
import type { AvatarColor } from '../lib/types'

const MOTIONS = ['bob', 'sway', 'pulse', 'peek', 'hop'] as const

export function LetterAvatar({
  name,
  color,
  size = 40,
  className,
  label,
}: {
  name: string | null | undefined
  color?: AvatarColor | string | null
  size?: number
  className?: string
  label?: string
}) {
  const initial = firstInitial(name)
  const option = avatarColorOption(color, name ?? '')
  const motion = MOTIONS[(initial.codePointAt(0) ?? 0) % MOTIONS.length]
  const seed = initial.codePointAt(0) ?? 0
  const eyeSize = Math.max(2, Math.round(size * 0.065))
  const eyeGap = Math.max(3, Math.round(size * 0.14))
  const glyphSize = Math.round(size * 0.36)

  return (
    <span
      className={cn(
        'letter-avatar relative inline-flex shrink-0 items-center justify-center overflow-hidden rounded-[32%] ring-1 ring-white/10',
        option.tile,
        option.glyph,
        className,
      )}
      style={{ width: size, height: size }}
      role={label ? 'img' : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : true}
    >
      <span
        className={cn('letter-avatar__content', `motion-${motion}`)}
        style={{
          animationDelay: `${((seed % 7) * 0.37).toFixed(2)}s`,
        }}
      >
        <span
          className="letter-avatar__eyes"
          style={{
            top: Math.round(size * 0.16),
            gap: eyeGap,
          }}
          aria-hidden="true"
        >
          <span
            className="letter-avatar__eye"
            style={{
              width: eyeSize,
              height: eyeSize * 1.35,
              animationDelay: `${((seed % 5) * 0.29).toFixed(2)}s`,
            }}
          />
          <span
            className="letter-avatar__eye"
            style={{
              width: eyeSize,
              height: eyeSize * 1.35,
              animationDelay: `${((seed % 5) * 0.29 + 0.11).toFixed(2)}s`,
            }}
          />
        </span>
        <span
          className="letter-avatar__mouth"
          style={{
            top: Math.round(size * 0.33),
            width: Math.round(size * 0.24),
            height: Math.round(size * 0.09),
          }}
          aria-hidden="true"
        />
        <span
          className="letter-avatar__glyph"
          style={{
            fontSize: glyphSize,
            bottom: Math.round(size * 0.12),
          }}
        >
          {initial}
        </span>
      </span>
    </span>
  )
}
