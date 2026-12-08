import { lazy, Suspense } from 'react'
import { Link, Outlet, Route, Routes } from 'react-router-dom'

import { useAuth } from './auth/context'
import { useI18n } from './i18n'
import { AppShell } from './components/AppShell'
import { Spinner } from './components/ui'

const SignInPage = lazy(() =>
  import('./pages/SignInPage').then((module) => ({ default: module.SignInPage })),
)
const HomePage = lazy(() =>
  import('./pages/HomePage').then((module) => ({ default: module.HomePage })),
)
const GroupsPage = lazy(() =>
  import('./pages/GroupsPage').then((module) => ({ default: module.GroupsPage })),
)
const GroupPage = lazy(() =>
  import('./pages/GroupPage').then((module) => ({ default: module.GroupPage })),
)
const ExpenseFormPage = lazy(() =>
  import('./pages/ExpenseFormPage').then((module) => ({
    default: module.ExpenseFormPage,
  })),
)
const ExpenseDetailPage = lazy(() =>
  import('./pages/ExpenseDetailPage').then((module) => ({
    default: module.ExpenseDetailPage,
  })),
)
const JoinPage = lazy(() =>
  import('./pages/JoinPage').then((module) => ({ default: module.JoinPage })),
)
const ActivityPage = lazy(() =>
  import('./pages/ActivityPage').then((module) => ({
    default: module.ActivityPage,
  })),
)
const ProfilePage = lazy(() =>
  import('./pages/ProfilePage').then((module) => ({ default: module.ProfilePage })),
)

function RequireAuth() {
  const { status } = useAuth()

  if (status === 'loading') {
    return (
      <div className="flex min-h-svh items-center justify-center bg-night-950 text-mint-300">
        <Spinner className="size-6" />
      </div>
    )
  }

  if (status === 'signed-out') {
    return <SignInPage />
  }

  return <Outlet />
}

function NotFound() {
  const { t } = useI18n()

  return (
    <div className="space-y-3 py-12 text-center">
      <h1 className="text-2xl font-semibold text-white">{t('app.notFoundTitle')}</h1>
      <p className="text-sm text-slate-400">{t('app.notFoundBody')}</p>
      <Link to="/" className="text-sm text-mint-300 hover:text-mint-200">
        {t('app.backHome')}
      </Link>
    </div>
  )
}

export default function App() {
  return (
    <Suspense
      fallback={
        <div className="flex min-h-svh items-center justify-center bg-night-950 text-mint-300">
          <Spinner className="size-6" />
        </div>
      }
    >
      <Routes>
        <Route element={<RequireAuth />}>
          <Route element={<AppShell />}>
            <Route index element={<HomePage />} />
            <Route path="groups" element={<GroupsPage />} />
            <Route path="groups/:groupId" element={<GroupPage />} />
            <Route
              path="groups/:groupId/expenses/new"
              element={<ExpenseFormPage />}
            />
            <Route
              path="groups/:groupId/expenses/:expenseId"
              element={<ExpenseDetailPage />}
            />
            <Route
              path="groups/:groupId/expenses/:expenseId/edit"
              element={<ExpenseFormPage />}
            />
            <Route path="activity" element={<ActivityPage />} />
            <Route path="profile" element={<ProfilePage />} />
            <Route path="invite" element={<JoinPage />} />
            <Route path="invite/:token" element={<JoinPage />} />
            <Route path="*" element={<NotFound />} />
          </Route>
        </Route>
      </Routes>
    </Suspense>
  )
}
