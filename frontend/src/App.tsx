import { Link, Outlet, Route, Routes } from 'react-router-dom'

import { useAuth } from './auth/context'
import { useI18n } from './i18n'
import { AppShell } from './components/AppShell'
import { Spinner } from './components/ui'
import { SignInPage } from './pages/SignInPage'
import { HomePage } from './pages/HomePage'
import { GroupsPage } from './pages/GroupsPage'
import { GroupPage } from './pages/GroupPage'
import { ExpenseFormPage } from './pages/ExpenseFormPage'
import { ExpenseDetailPage } from './pages/ExpenseDetailPage'
import { JoinPage } from './pages/JoinPage'
import { ActivityPage } from './pages/ActivityPage'
import { ProfilePage } from './pages/ProfilePage'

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
          <Route path="invite/:token" element={<JoinPage />} />
          <Route path="*" element={<NotFound />} />
        </Route>
      </Route>
    </Routes>
  )
}
