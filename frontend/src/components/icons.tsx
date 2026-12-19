import type { ReactNode } from 'react'

import { cn } from '../lib/cn'

export interface IconProps {
  className?: string
}

function base(className?: string): string {
  return cn('size-5', className)
}

function Svg({
  className,
  children,
}: {
  className?: string
  children: ReactNode
}) {
  return (
    <svg
      className={base(className)}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {children}
    </svg>
  )
}

export function LogoMark({ className }: IconProps) {
  return (
    <span
      className={cn('relative inline-flex size-7 items-center justify-center', className)}
      aria-hidden="true"
    >
      <span className="absolute -translate-x-1 size-3.5 rounded-full bg-mint-400" />
      <span className="absolute translate-x-1 size-3.5 rounded-full border-2 border-sky-400" />
    </span>
  )
}

export function FlagGB({ className }: IconProps) {
  return (
    <svg
      viewBox="0 0 24 16"
      className={cn('h-4 w-6 rounded-[3px] ring-1 ring-white/20', className)}
      aria-hidden="true"
    >
      <clipPath id="flag-gb-clip">
        <rect width="24" height="16" rx="2" />
      </clipPath>
      <g clipPath="url(#flag-gb-clip)">
        <rect width="24" height="16" fill="#012169" />
        <path d="M0 0L24 16M24 0L0 16" stroke="#ffffff" strokeWidth="3.2" />
        <path d="M0 0L24 16M24 0L0 16" stroke="#C8102E" strokeWidth="1.4" />
        <path d="M12 0V16M0 8H24" stroke="#ffffff" strokeWidth="5" />
        <path d="M12 0V16M0 8H24" stroke="#C8102E" strokeWidth="3" />
      </g>
    </svg>
  )
}

export function FlagES({ className }: IconProps) {
  return (
    <svg
      viewBox="0 0 24 16"
      className={cn('h-4 w-6 rounded-[3px] ring-1 ring-white/20', className)}
      aria-hidden="true"
    >
      <clipPath id="flag-es-clip">
        <rect width="24" height="16" rx="2" />
      </clipPath>
      <g clipPath="url(#flag-es-clip)">
        <rect width="24" height="16" fill="#AA151B" />
        <rect y="4" width="24" height="8" fill="#F1BF00" />
      </g>
    </svg>
  )
}

export function HomeIcon({ className }: IconProps) {
  return (
    <Svg className={className}>
      <path d="M4 10.5 12 4l8 6.5" />
      <path d="M6 9.5V20h12V9.5" />
      <path d="M10 20v-6h4v6" />
    </Svg>
  )
}

export function UsersIcon({ className }: IconProps) {
  return (
    <Svg className={className}>
      <circle cx="9" cy="8" r="3" />
      <path d="M3.5 19c.6-3 2.8-5 5.5-5s4.9 2 5.5 5" />
      <path d="M16 5.5a3 3 0 0 1 0 5.5" />
      <path d="M17 14c2 .5 3.3 2.2 3.7 4.5" />
    </Svg>
  )
}

export function ActivityIcon({ className }: IconProps) {
  return (
    <Svg className={className}>
      <path d="M3 12h4l2.5-7 4 14L16 12h5" />
    </Svg>
  )
}

export function ProfileIcon({ className }: IconProps) {
  return (
    <Svg className={className}>
      <circle cx="12" cy="8" r="3.5" />
      <path d="M5 20c.7-3.7 3.4-6 7-6s6.3 2.3 7 6" />
    </Svg>
  )
}

export function SparklesIcon({ className }: IconProps) {
  return (
    <Svg className={className}>
      <path d="m12 3 1.2 4.3L17.5 9l-4.3 1.7L12 15l-1.2-4.3L6.5 9l4.3-1.7L12 3Z" />
      <path d="m19 14 .7 2.3L22 17l-2.3.7L19 20l-.7-2.3L16 17l2.3-.7L19 14Z" />
      <path d="m5 14 .7 2.3L8 17l-2.3.7L5 20l-.7-2.3L2 17l2.3-.7L5 14Z" />
    </Svg>
  )
}

export function ChevronDownIcon({ className }: IconProps) {
  return (
    <Svg className={className}>
      <path d="m6 9 6 6 6-6" />
    </Svg>
  )
}

export function PlusIcon({ className }: IconProps) {
  return (
    <Svg className={className}>
      <path d="M12 5v14M5 12h14" />
    </Svg>
  )
}

export function ArrowLeftIcon({ className }: IconProps) {
  return (
    <Svg className={className}>
      <path d="M19 12H5" />
      <path d="m11 6-6 6 6 6" />
    </Svg>
  )
}

export function ReceiptIcon({ className }: IconProps) {
  return (
    <Svg className={className}>
      <path d="M6 3h12v18l-3-2-3 2-3-2-3 2V3Z" />
      <path d="M9 8h6M9 12h6" />
    </Svg>
  )
}

export function ScaleIcon({ className }: IconProps) {
  return (
    <Svg className={className}>
      <path d="M12 4v16M7 20h10" />
      <path d="M5 7h14" />
      <path d="m5 7-2.5 6a3 3 0 0 0 5 0L5 7Z" />
      <path d="m19 7-2.5 6a3 3 0 0 0 5 0L19 7Z" />
    </Svg>
  )
}

export function SettingsIcon({ className }: IconProps) {
  return (
    <Svg className={className}>
      <circle cx="12" cy="12" r="3" />
      <path d="M12 3v2M12 19v2M4.2 4.2l1.4 1.4M18.4 18.4l1.4 1.4M3 12h2M19 12h2M4.2 19.8l1.4-1.4M18.4 5.6l1.4-1.4" />
    </Svg>
  )
}

export function CopyIcon({ className }: IconProps) {
  return (
    <Svg className={className}>
      <rect x="9" y="9" width="11" height="11" rx="2" />
      <path d="M5 15V5a2 2 0 0 1 2-2h8" />
    </Svg>
  )
}

export function TrashIcon({ className }: IconProps) {
  return (
    <Svg className={className}>
      <path d="M4 7h16M9 7V5h6v2M6 7l1 13h10l1-13" />
      <path d="M10 11v5M14 11v5" />
    </Svg>
  )
}

export function PencilIcon({ className }: IconProps) {
  return (
    <Svg className={className}>
      <path d="m4 20 4-1 11-11a2.1 2.1 0 0 0-3-3L5 16l-1 4Z" />
      <path d="m14 6 3 3" />
    </Svg>
  )
}

export function CheckIcon({ className }: IconProps) {
  return (
    <Svg className={className}>
      <path d="m5 12.5 4.5 4.5L19 7" />
    </Svg>
  )
}

export function XIcon({ className }: IconProps) {
  return (
    <Svg className={className}>
      <path d="m6 6 12 12M18 6 6 18" />
    </Svg>
  )
}

export function LogOutIcon({ className }: IconProps) {
  return (
    <Svg className={className}>
      <path d="M9 4H5v16h4" />
      <path d="M14 8l4 4-4 4M9 12h9" />
    </Svg>
  )
}
