import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import { useAuth } from '../auth/context'
import { errorMessage } from '../lib/api'
import { cn } from '../lib/cn'
import { formatMoney } from '../lib/format'
import { currencyTotals, useGroupsWithBalances } from '../lib/useGroups'
import {
  AddExpenseDialog,
  CreateGroupDialog,
  GroupsGrid,
} from '../components/groups'
import {
  Alert,
  Button,
  Card,
  EmptyState,
  PageSpinner,
} from '../components/ui'
import { PlusIcon } from '../components/icons'

export function HomePage() {
  const { me } = useAuth()
  const navigate = useNavigate()
  const { data, loading, error, reload } = useGroupsWithBalances(false)
  const entries = data ?? []
  const totals = [...currencyTotals(entries, me?.id).entries()].filter(
    ([, amount]) => amount !== 0,
  )

  const [createOpen, setCreateOpen] = useState(false)
  const [addOpen, setAddOpen] = useState(false)

  return (
    <div className="space-y-8">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="text-sm text-slate-400">
            Welcome back, {me?.display_name ?? 'there'}
          </p>
          <h1 className="mt-1 text-3xl font-semibold tracking-tight text-white">
            Your shared expenses
          </h1>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" onClick={() => setCreateOpen(true)}>
            <PlusIcon className="size-4" />
            New group
          </Button>
          <Button onClick={() => setAddOpen(true)}>
            <PlusIcon className="size-4" />
            Add expense
          </Button>
        </div>
      </div>

      <Card className="bg-gradient-to-br from-night-900 via-night-900 to-night-800 p-5">
        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-slate-400">
          Overall balance
        </p>
        {loading ? (
          <p className="mt-2 text-sm text-slate-400">Calculating balances…</p>
        ) : totals.length === 0 ? (
          <p className="mt-2 text-2xl font-semibold text-white">
            You&apos;re all settled up.
          </p>
        ) : (
          <div className="mt-3 flex flex-wrap gap-3">
            {totals.map(([currency, amount]) => (
              <div key={currency} className="rounded-xl bg-white/5 px-4 py-3">
                <p className="text-xs text-slate-400">
                  {amount > 0 ? 'You are owed' : 'You owe'}
                </p>
                <p
                  className={cn(
                    'mt-0.5 text-xl font-semibold',
                    amount > 0 ? 'text-mint-300' : 'text-rose-300',
                  )}
                >
                  {formatMoney(Math.abs(amount), currency)}
                </p>
              </div>
            ))}
          </div>
        )}
      </Card>

      <section>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-lg font-semibold text-white">Groups</h2>
          <Link to="/groups" className="text-sm text-mint-300 hover:text-mint-200">
            View all
          </Link>
        </div>

        {error ? (
          <Alert>{errorMessage(error)}</Alert>
        ) : loading ? (
          <PageSpinner />
        ) : entries.length === 0 ? (
          <EmptyState
            title="No groups yet"
            action={
              <Button onClick={() => setCreateOpen(true)}>
                Create your first group
              </Button>
            }
          >
            Create a trip, household or shared budget and invite the people in it.
          </EmptyState>
        ) : (
          <GroupsGrid entries={entries} userId={me?.id ?? null} />
        )}
      </section>

      <CreateGroupDialog
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        onCreated={(group) => {
          setCreateOpen(false)
          reload()
          navigate(`/groups/${group.id}`)
        }}
      />
      <AddExpenseDialog
        open={addOpen}
        onClose={() => setAddOpen(false)}
        entries={entries}
      />
    </div>
  )
}
