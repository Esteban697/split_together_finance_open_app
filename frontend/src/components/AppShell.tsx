import { NavLink, Outlet } from 'react-router-dom'

import { useAuth } from '../auth/context'
import { cn } from '../lib/cn'
import { initials } from '../lib/format'
import {
  ActivityIcon,
  HomeIcon,
  LogoMark,
  ProfileIcon,
  UsersIcon,
} from './icons'

const NAV_ITEMS = [
  { to: '/', label: 'Home', icon: HomeIcon, end: true },
  { to: '/groups', label: 'Groups', icon: UsersIcon, end: false },
  { to: '/activity', label: 'Activity', icon: ActivityIcon, end: false },
  { to: '/profile', label: 'Profile', icon: ProfileIcon, end: false },
] as const

export function AppShell() {
  const { me } = useAuth()

  return (
    <div className="min-h-svh bg-night-950 text-slate-200">
      <header className="sticky top-0 z-20 border-b border-white/10 bg-night-950/85 backdrop-blur">
        <div className="mx-auto flex max-w-5xl items-center justify-between gap-4 px-4 py-3">
          <NavLink to="/" className="flex items-center gap-2 font-semibold text-white">
            <LogoMark />
            SplitTogether
          </NavLink>

          <nav className="hidden items-center gap-1 md:flex" aria-label="Main">
            {NAV_ITEMS.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  cn(
                    'rounded-lg px-3 py-2 text-sm transition',
                    isActive
                      ? 'bg-white/10 text-white'
                      : 'text-slate-400 hover:bg-white/5 hover:text-white',
                  )
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>

          <NavLink
            to="/profile"
            className="flex size-9 items-center justify-center rounded-full bg-mint-400/15 text-sm font-semibold text-mint-300"
            aria-label="Profile"
          >
            {initials(me?.display_name)}
          </NavLink>
        </div>
      </header>

      <main className="mx-auto max-w-5xl px-4 pb-28 pt-6 md:pb-12">
        <Outlet />
      </main>

      <nav
        className="fixed inset-x-0 bottom-0 z-20 border-t border-white/10 bg-night-950/95 backdrop-blur md:hidden"
        aria-label="Main"
      >
        <div className="mx-auto grid max-w-md grid-cols-4">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  cn(
                    'flex flex-col items-center gap-1 py-2.5 text-[11px] transition',
                    isActive ? 'text-mint-400' : 'text-slate-500',
                  )
                }
              >
                <Icon className="size-5" />
                {item.label}
              </NavLink>
            )
          })}
        </div>
      </nav>
    </div>
  )
}
